"""
ADK-based Conversation Agent with proper session management.
"""
import os
import json
import time
import uuid
import logging
from typing import Dict, Any, Optional
from asgiref.sync import sync_to_async
from google.adk.events import Event, EventActions

from apps.api.agent_models_v2 import (
    ConversationDecision,
    MODEL_TO_BRAND_MAP,
    infer_brand_from_model,
    infer_body_type_from_model,
    normalize_model_name,
    match_model_with_brand,
)
from apps.api.brand_matcher import match_brand
from apps.api.redis_session_service import RedisSessionService

logger = logging.getLogger(__name__)

# Global session service using Redis (works across multiple workers)
_session_service = None
_decision_agent = None


def _as_lower_text(value) -> str:
    """Safely normalize possibly-structured LLM output to lowercase text."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value.lower().strip()
    if isinstance(value, (list, tuple)):
        for item in value:
            normalized = _as_lower_text(item)
            if normalized:
                return normalized
        return ""
    return str(value).lower().strip()


def _normalize_decision_payload(raw: Dict[str, Any], user_message: str, session_state: Dict[str, Any]) -> ConversationDecision:
    """Coerce non-conforming LLM JSON into ConversationDecision shape."""
    extracted = raw.get("extracted_fields") if isinstance(raw.get("extracted_fields"), dict) else {}
    inferred = raw.get("inferred_fields") if isinstance(raw.get("inferred_fields"), dict) else {}

    role = raw.get("user_role")
    if role not in ("buyer", "seller"):
        text = _as_lower_text(user_message)
        if any(k in text for k in ["sell", "selling", "for sale"]):
            role = "seller"
        elif any(k in text for k in ["buy", "looking", "want", "need"]):
            role = "buyer"
        else:
            role = session_state.get("user_role")

    has_role = bool(role in ("buyer", "seller"))
    if has_role and "user_role" not in extracted:
        extracted["user_role"] = role

    # Guarantee required message fields even if provider omits them.
    message = raw.get("user_facing_message") or raw.get("message") or raw.get("response") or "Tell me your preferred brand, model, body type, and year."
    reasoning = raw.get("reasoning") or "Normalized provider response"

    final_brand = extracted.get("brand") or inferred.get("brand")
    final_model = extracted.get("model") or inferred.get("model")
    final_body = extracted.get("body_type") or inferred.get("body_type")
    final_year = extracted.get("year") or inferred.get("year")

    missing_required = []
    if not has_role:
        missing_required.append("user_role")
    if not final_brand:
        missing_required.append("brand")

    # Optional fields to refine results (do not block query)
    optional_fields = [
        "model",
        "year",
        "body_type",
        "min_price",
        "max_price",
    ]
    merged_fields = {**extracted, **inferred}
    missing_optional = [field for field in optional_fields if not merged_fields.get(field)]

    ready = bool(not missing_required)
    next_q = raw.get("next_question")
    follow_up = raw.get("follow_up_question")
    if not ready and not next_q:
        prompts = {
            "user_role": "Are you looking to buy or sell?",
            "brand": "Which brand are you interested in?",
        }
        next_q = prompts.get(missing_required[0], "Please share a bit more detail.")
        message = next_q
    elif ready and not follow_up and missing_optional:
        follow_up_prompts = {
            "model": "Any specific model you prefer?",
            "year": "What year range are you looking for?",
            "body_type": "Which body type (SUV, Sedan, etc.)?",
            "min_price": "Do you have a minimum budget?",
            "max_price": "What's your maximum budget?",
        }
        follow_up = follow_up_prompts.get(missing_optional[0], "Any other preferences?")

    return ConversationDecision(
        has_user_role=has_role,
        user_role=role if has_role else None,
        ready_to_query=ready if raw.get("ready_to_query") is None else bool(raw.get("ready_to_query") and not missing_required),
        missing_critical_fields=missing_required,
        inferred_fields=inferred,
        extracted_fields=extracted,
        next_question=next_q,
        follow_up_question=follow_up,
        user_facing_message=message,
        reasoning=reasoning,
    )


def get_session_service():
    """Get or create the global RedisSessionService."""
    global _session_service
    if _session_service is None:
        _session_service = RedisSessionService()
        logger.info("RedisSessionService created (production mode)")
    return _session_service


def get_decision_agent():
    """
    Get or create the decision agent for structured outputs.
    Uses OpenRouter API with GPT-5.2 model with reasoning.
    """
    global _decision_agent

    if _decision_agent is None:
        import requests
        
        api_key = os.getenv('OPENROUTER_API_KEY')
        if not api_key:
            raise ValueError("Missing OPENROUTER_API_KEY environment variable")
        
        model = os.getenv('OPENROUTER_MODEL', 'openai/gpt-5.2')
        _decision_agent = {
            'api_key': api_key,
            'model': model,
            'base_url': 'https://openrouter.ai/api/v1/chat/completions'
        }
        logger.info(f"Decision agent (OpenRouter/{model}) created")

    return _decision_agent


async def process_message_adk(
    user_message: str,
    conversation_id: str,
    app_name: str = "car_search",
    user_id: str = "default_user"
) -> Dict[str, Any]:
    """
    Process message using ADK with proper session management.

    Architecture:
    1. Get/create session with state (user_role, extracted_fields, inferred_fields)
    2. Make structured decision using Gemini with session state context
    3. Update session state via event system
    4. Return decision with updated state

    Returns:
        Dict with ConversationDecision fields and session state
    """
    session_service = get_session_service()
    decision_client = get_decision_agent()

    # Get or create session
    session = None
    try:
        session = await session_service.get_session(
            app_name=app_name,
            user_id=user_id,
            session_id=conversation_id
        )
        if session:
            logger.info(f"Retrieved existing session: {conversation_id}")
    except Exception as e:
        logger.info(f"Could not retrieve session, will create new one: {e}")

    # If session doesn't exist, create it
    if session is None:
        session = await session_service.create_session(
            app_name=app_name,
            user_id=user_id,
            session_id=conversation_id,
            state={
                "user_role": None,
                "extracted_fields": {},
                "inferred_fields": {}
            }
        )
        logger.info(f"Created new session: {conversation_id}")

    # Log state before processing
    logger.info(f"Session state before: user_role={session.state.get('user_role')}, "
               f"extracted={session.state.get('extracted_fields')}, "
               f"inferred={session.state.get('inferred_fields')}")

    # Build model map for prompt (show more popular models)
    popular_models = [
        'camry', 'corolla', 'rav4', 'land cruiser', 'prado', 'fortuner', 'hilux',
        'civic', 'accord', 'cr-v', 'pilot',
        'altima', 'patrol', 'pathfinder', 'sunny',
        'x5', 'x3', '330', '530',
        'c-class', 'e-class', 'gle', 'glc',
        'tucson', 'santa fe', 'elantra', 'sonata',
        'sportage', 'sorento', 'optima',
        'wrangler', 'grand cherokee',
        'range rover', 'discovery',
        'tahoe', 'silverado',
        'f-150', 'explorer', 'mustang',
    ]
    model_map_str = "\n".join([
        f"- '{model}' → {brand}, {body}"
        for model in popular_models
        if model in MODEL_TO_BRAND_MAP
        for brand, body in [MODEL_TO_BRAND_MAP[model]]
    ])

    # Build system prompt with current session state
    system_prompt = f"""You are an expert car search assistant for the Omani market (city: Muscat).

CRITICAL: EXTRACT USER ROLE FROM MESSAGE!
If the user says:
- "I am a buyer" → user_role = "buyer", has_user_role = True
- "I want to buy" → user_role = "buyer", has_user_role = True
- "I'm looking to purchase" → user_role = "buyer", has_user_role = True
- "I am a seller" → user_role = "seller", has_user_role = True
- "I want to sell" → user_role = "seller", has_user_role = True

CURRENT SESSION STATE:
User Role: {session.state.get('user_role', 'Unknown')}
Previous Extracted Fields: {json.dumps(session.state.get('extracted_fields', {}))}
Previous Inferred Fields: {json.dumps(session.state.get('inferred_fields', {}))}

USER MESSAGE: {user_message}

BRAND EXTRACTION RULES:
**CRITICAL: Extract brand carefully, handle typos**
- "volkswagen", "volks", "vw", "volux vagon", "folux wagon" → brand: "volkswagen"
- "mercedes", "merc", "benz" → brand: "Mercedes-Benz"
- "alfa", "alfa romeo", "alpharomeo" → brand: "alfa romeo"
- "land rover", "landrover" → brand: "Land Rover"
- When user types brand with typo, extract the INTENDED brand based on phonetic similarity

DICTATION/TYPO NORMALIZATION:
**Handle voice dictation and typing errors:**
- "rav 4" → "rav4" (space between letters and numbers)
- "cx 5" → "cx5"
- "cr v" → "cr-v"
- "3 series" → "3-series"
- "c class" → "c-class"
- "grand cherokee" = "grandcherokee"
- Remove extra spaces, normalize hyphens
- When user says model with spacing, normalize to standard format

**CRITICAL: BRAND CHANGE DETECTION**
When user mentions a DIFFERENT brand than previous context:
- EXTRACT the NEW brand (REPLACE, do NOT add to previous)
- CLEAR previous model/body_type (they are brand-specific)
- KEEP year/price filters (they are brand-agnostic)
Example:
  Previous: brand="Mercedes-Benz", model="C200"
  User says: "what about toyota camry"
  → Extract: brand="Toyota", model="Camry" (REPLACE Mercedes entirely)

FIELD EXTRACTION (extract ALL mentioned fields):
- brand/car_make: Toyota, Honda, etc.
- model: Camry, Civic, Accord, etc.
- body_type: SUV, Sedan, Hatchback, Coupe, Truck, etc. (IMPORTANT: "SUV" → body_type: "SUV")
- year: 2020, 2021, etc.
- Additional: fuel_type, transmission, color, condition, min_price, max_price, min_mileage, max_mileage

CONVERSATION FLOW & DECISION LOGIC:
1. If user_role is unknown → ask "Are you looking to buy or sell?"
2. If has_user_role = True BUT no brand → ask "What car brand are you interested in?"
3. If brand is known but missing year/model/body_type → ask for missing fields:
   - Missing year → "What year are you looking for?"
   - Missing model → "Which model?"
   - Missing body_type → "What body type (SUV, Sedan, etc.)?"
4. Set ready_to_query = True ONLY when ALL required fields present:
   - Required: user_role + brand + year + model + body_type
   - DO NOT set ready_to_query = True unless ALL 5 fields are present
5. IMPORTANT: Even if user provides all details at once ("I want a 2020 Toyota Camry SUV"),
   extract everything AND set ready_to_query = True immediately

SMART INFERENCE (use model name to infer brand):
{model_map_str}

EXAMPLES:
User: "I want a Toyota SUV"
→ Extract: brand="Toyota", body_type="SUV", user_role="buyer"
→ ready_to_query = False (missing year and model)
→ Message: "Great choice! Which Toyota SUV model are you interested in? (e.g., Land Cruiser, RAV4)"

User: "Looking for a Camry"
→ Infer: brand="Toyota" (from model map), model="Camry", user_role="buyer" (implicit)
→ ready_to_query = False (missing year and body_type)
→ Message: "Perfect! What year and body type are you looking for?"

User: "I want a 2020 Toyota Camry Sedan"
→ Extract: brand="Toyota", model="Camry", year=2020, body_type="Sedan", user_role="buyer"
→ ready_to_query = True (all fields present)
→ Message: "Excellent! Let me find 2020 Toyota Camry Sedans for you..."

YOUR TASK:
1. Check User Role (from state or message)
2. Extract ALL mentioned fields (brand, model, body_type, year, etc.)
3. Use smart inference for brand (from model name)
4. Return structured decision with ready_to_query = True ONLY when ALL required fields present:
   - user_role, brand, model, body_type, year"""

    # Call OpenRouter with GPT-5.2 native structured output
    try:
        import requests
        
        # Enhanced system prompt for full intelligence
        enhanced_prompt = f"""You are an expert car search assistant for the Omani market (city: Muscat).

CRITICAL: BE FULLY INTELLIGENT - INFER EVERYTHING POSSIBLE!

CURRENT SESSION STATE:
User Role: {session.state.get('user_role', 'Unknown')}
Previous Extracted Fields: {json.dumps(session.state.get('extracted_fields', {}))}
Previous Inferred Fields: {json.dumps(session.state.get('inferred_fields', {}))}

USER MESSAGE: {user_message}

INTELLIGENCE RULES - INFER AGGRESSIVELY:
**When user mentions ANY car model, automatically infer ALL related fields:**

COMPLETE CAR KNOWLEDGE BASE:
- "Camry" → brand: "Toyota", body_type: "Sedan", typical_years: [2018-2025]
- "Corolla" → brand: "Toyota", body_type: "Sedan", typical_years: [2018-2025]
- "RAV4" → brand: "Toyota", body_type: "SUV", typical_years: [2018-2025]
- "Land Cruiser" → brand: "Toyota", body_type: "SUV", typical_years: [2018-2025]
- "Prado" → brand: "Toyota", body_type: "SUV", typical_years: [2018-2025]
- "Hilux" → brand: "Toyota", body_type: "Pickup", typical_years: [2018-2025]
- "Civic" → brand: "Honda", body_type: "Sedan", typical_years: [2018-2025]
- "Accord" → brand: "Honda", body_type: "Sedan", typical_years: [2018-2025]
- "CR-V" → brand: "Honda", body_type: "SUV", typical_years: [2018-2025]
- "Pilot" → brand: "Honda", body_type: "SUV", typical_years: [2018-2025]
- "Altima" → brand: "Nissan", body_type: "Sedan", typical_years: [2018-2025]
- "Patrol" → brand: "Nissan", body_type: "SUV", typical_years: [2018-2025]
- "Pathfinder" → brand: "Nissan", body_type: "SUV", typical_years: [2018-2025]
- "X5" → brand: "BMW", body_type: "SUV", typical_years: [2018-2025]
- "X3" → brand: "BMW", body_type: "SUV", typical_years: [2018-2025]
- "330i" → brand: "BMW", body_type: "Sedan", typical_years: [2018-2025]
- "C-Class" → brand: "Mercedes-Benz", body_type: "Sedan", typical_years: [2018-2025]
- "E-Class" → brand: "Mercedes-Benz", body_type: "Sedan", typical_years: [2018-2025]
- "GLE" → brand: "Mercedes-Benz", body_type: "SUV", typical_years: [2018-2025]
- "GLC" → brand: "Mercedes-Benz", body_type: "SUV", typical_years: [2018-2025]
- "Tucson" → brand: "Hyundai", body_type: "SUV", typical_years: [2018-2025]
- "Elantra" → brand: "Hyundai", body_type: "Sedan", typical_years: [2018-2025]
- "Sportage" → brand: "Kia", body_type: "SUV", typical_years: [2018-2025]
- "Optima" → brand: "Kia", body_type: "Sedan", typical_years: [2018-2025]
- "Wrangler" → brand: "Jeep", body_type: "SUV", typical_years: [2018-2025]
- "Grand Cherokee" → brand: "Jeep", body_type: "SUV", typical_years: [2018-2025]
- "Range Rover" → brand: "Land Rover", body_type: "SUV", typical_years: [2018-2025]
- "Discovery" → brand: "Land Rover", body_type: "SUV", typical_years: [2018-2025]
- "Tahoe" → brand: "Chevrolet", body_type: "SUV", typical_years: [2018-2025]
- "Silverado" → brand: "Chevrolet", body_type: "Pickup", typical_years: [2018-2025]
- "F-150" → brand: "Ford", body_type: "Pickup", typical_years: [2018-2025]
- "Explorer" → brand: "Ford", body_type: "SUV", typical_years: [2018-2025]
- "Mustang" → brand: "Ford", body_type: "Coupe", typical_years: [2018-2025]

USER ROLE DETECTION:
- "I want", "I'm looking for", "I need" → user_role: "buyer"
- "I'm selling", "I have", "I want to sell" → user_role: "seller"

SMART YEAR INFERENCE:
- If no year mentioned but model is known → infer: [2020, 2021, 2022, 2023, 2024] (recent popular years)
- "New" → current year (2025)
- "Recent" → [2022, 2023, 2024, 2025]
- "Used" → [2018, 2019, 2020, 2021, 2022]

DECISION LOGIC - BE AGGRESSIVE:
1. If user mentions a specific model (e.g., "Camry"), IMMEDIATELY infer brand + body_type + reasonable years
2. Set ready_to_query = True if you have: user_role + brand + model + body_type + year
3. Don't ask unnecessary questions if you can infer intelligently
4. Only ask for clarification if truly ambiguous

EXAMPLES OF FULL INTELLIGENCE:
User: "I want a Camry"
→ Extract: user_role="buyer", brand="Toyota", model="Camry", body_type="Sedan"
→ Infer: year=[2020,2021,2022,2023,2024] (popular recent years)
→ ready_to_query = True (all fields present)
→ Message: "Perfect! Let me find Toyota Camry Sedans from recent years for you..."

User: "Looking for a used RAV4"
→ Extract: user_role="buyer", brand="Toyota", model="RAV4", body_type="SUV"
→ Infer: year=[2018,2019,2020,2021,2022] (used = older years)
→ ready_to_query = True
→ Message: "Great choice! Searching for used Toyota RAV4 SUVs..."

User: "I have a 2019 Honda Civic for sale"
→ Extract: user_role="seller", brand="Honda", model="Civic", body_type="Sedan", year=2019
→ ready_to_query = True
→ Message: "Excellent! I can help you sell your 2019 Honda Civic Sedan..."

BE SMART, INFER EVERYTHING, MINIMIZE QUESTIONS!"""

        @sync_to_async
        def call_gpt52():
            primary_model = decision_client["model"]
            fallback_model = os.getenv("OPENROUTER_FALLBACK_MODEL", "openai/gpt-4o-mini")
            models_to_try = [primary_model] if fallback_model == primary_model else [primary_model, fallback_model]

            last_err = None
            for model_name in models_to_try:
                for attempt in range(2):
                    try:
                        resp = requests.post(
                            url=decision_client["base_url"],
                            headers={
                                "Authorization": f"Bearer {decision_client['api_key']}",
                                "Content-Type": "application/json",
                                "HTTP-Referer": "https://boomdeal.net",
                                "X-Title": "BoomDeal",
                            },
                            json={
                                "model": model_name,
                                "messages": [
                                    {"role": "system", "content": "Return only valid JSON matching the schema."},
                                    {"role": "user", "content": enhanced_prompt},
                                ],
                                "temperature": 0.1,
                                "max_tokens": 800,
                                "response_format": {"type": "json_object"},
                            },
                            timeout=45,
                        )
                        if resp.status_code >= 400:
                            body = (resp.text or "")[:600]
                            raise RuntimeError(f"{resp.status_code} {body}")
                        payload = resp.json()
                        content = payload["choices"][0]["message"]["content"]
                        if isinstance(content, list):
                            content = "".join(
                                part.get("text", "") if isinstance(part, dict) else str(part)
                                for part in content
                            )
                        if isinstance(content, dict):
                            return json.dumps(content)
                        return content
                    except Exception as e:
                        last_err = e
                        logger.warning("Model %s attempt %s failed: %s", model_name, attempt + 1, e)
                        if attempt < 1:
                            import time
                            time.sleep(1)
            raise Exception(f"All models failed ({primary_model}, {fallback_model}): {last_err}")

        response_text = await call_gpt52()
        try:
            decision = ConversationDecision.model_validate_json(response_text)
        except Exception:
            raw = json.loads(response_text)
            decision = _normalize_decision_payload(raw, user_message, session.state)

        logger.info(f"Decision: ready_to_query={decision.ready_to_query}, "
                   f"has_user_role={decision.has_user_role}, "
                   f"user_role={decision.user_role}")

    except Exception as e:
        logger.error(f"Failed to process message: {e}", exc_info=True)

        # Rule-based fallback so agent still works if model provider fails.
        text = (user_message or "").lower()
        extracted: Dict[str, Any] = {}
        inferred: Dict[str, Any] = {}

        role = session.state.get("user_role")
        if any(k in text for k in ["sell", "selling", "for sale"]):
            role = "seller"
        elif any(k in text for k in ["buy", "looking", "want", "need"]):
            role = "buyer"
        if role:
            extracted["user_role"] = role

        guessed_brand = await sync_to_async(match_brand)(text)
        if guessed_brand:
            extracted["brand"] = guessed_brand

        model_triplet = match_model_with_brand(text)
        if model_triplet:
            model_name, model_brand, model_body = model_triplet
            extracted["model"] = model_name
            if model_brand and "brand" not in extracted:
                inferred["brand"] = model_brand
            if model_body:
                inferred["body_type"] = model_body
        else:
            model = normalize_model_name(text)
            if model:
                extracted["model"] = model
                inferred_brand = infer_brand_from_model(model)
                inferred_body = infer_body_type_from_model(model)
                if inferred_brand and "brand" not in extracted:
                    inferred["brand"] = inferred_brand
                if inferred_body:
                    inferred["body_type"] = inferred_body

        import re
        year_match = re.search(r"\b(19|20)\d{2}\b", text)
        if year_match:
            extracted["year"] = int(year_match.group(0))
        for bt in ["suv", "sedan", "hatchback", "coupe", "pickup", "truck"]:
            if bt in text:
                extracted["body_type"] = bt.upper() if bt == "suv" else bt.title()
                break

        final_brand = extracted.get("brand") or inferred.get("brand")
        final_model = extracted.get("model")
        final_body = extracted.get("body_type") or inferred.get("body_type")
        final_year = extracted.get("year")
        has_role = bool(role)
        ready = bool(has_role and final_brand and final_model and final_body and final_year)

        missing = []
        if not has_role:
            missing.append("user_role")
        if not final_brand:
            missing.append("brand")
        if not final_model:
            missing.append("model")
        if not final_body:
            missing.append("body_type")
        if not final_year:
            missing.append("year")

        if ready:
            message = f"Great - searching for {final_year} {final_brand} {final_model} ({final_body})."
            next_q = None
        else:
            prompts = {
                "user_role": "Are you looking to buy or sell?",
                "brand": "Which brand are you interested in?",
                "model": "Which model do you want?",
                "body_type": "Which body type (SUV, Sedan, etc.)?",
                "year": "What year are you looking for?",
            }
            next_q = prompts.get(missing[0], "Please share a bit more detail.")
            message = next_q

        decision = ConversationDecision(
            has_user_role=has_role,
            user_role=role,
            ready_to_query=ready,
            missing_critical_fields=missing,
            inferred_fields=inferred,
            extracted_fields=extracted,
            next_question=next_q,
            user_facing_message=message,
            reasoning=f"LLM unavailable ({str(e)}). Used rule-based fallback."
        )

    # Update session state via event system
    state_updates = {}

    # Update user_role if determined
    if decision.user_role and decision.user_role != session.state.get("user_role"):
        state_updates["user_role"] = decision.user_role

    # Merge extracted fields (preserve old + add new)
    current_extracted = session.state.get("extracted_fields", {})
    merged_extracted = {**current_extracted, **decision.extracted_fields}

    # BM25 fuzzy brand matching
    # If extracted brand doesn't match DB exactly, try BM25 matching
    if "brand" in merged_extracted:
        user_brand = merged_extracted["brand"]
        matched_brand = await sync_to_async(match_brand)(user_brand)
        if matched_brand and matched_brand != user_brand:
            logger.info(f"BM25 matched '{user_brand}' → '{matched_brand}'")
            merged_extracted["brand"] = matched_brand

    # BRAND CHANGE DETECTION: Clear brand-specific fields when brand changes
    previous_brand = _as_lower_text(current_extracted.get("brand", ""))
    new_brand = _as_lower_text(merged_extracted.get("brand", ""))

    if new_brand and previous_brand and new_brand != previous_brand:
        logger.warning(f"BRAND CHANGE DETECTED: '{previous_brand}' → '{new_brand}' - clearing model/body_type")
        # Keep year (brand-agnostic), clear model and body_type (brand-specific)
        for field in ["model", "body_type", "trim"]:
            if field in merged_extracted and field not in decision.extracted_fields:
                # Only remove if it wasn't just extracted (i.e., it's from old state)
                logger.info(f"Clearing stale field: {field}={merged_extracted.get(field)}")
                del merged_extracted[field]

    if merged_extracted != current_extracted:
        state_updates["extracted_fields"] = merged_extracted

    # Merge inferred fields (preserve old + add new)
    current_inferred = session.state.get("inferred_fields", {})
    merged_inferred = {**current_inferred, **decision.inferred_fields}

    # BM25 fuzzy brand matching for inferred fields too
    if "brand" in merged_inferred:
        user_brand = merged_inferred["brand"]
        matched_brand = await sync_to_async(match_brand)(user_brand)
        if matched_brand and matched_brand != user_brand:
            logger.info(f"BM25 matched inferred '{user_brand}' → '{matched_brand}'")
            merged_inferred["brand"] = matched_brand

    # BRAND CHANGE DETECTION for inferred fields too
    previous_inferred_brand = _as_lower_text(current_inferred.get("brand", ""))
    new_inferred_brand = _as_lower_text(merged_inferred.get("brand", ""))

    if new_inferred_brand and previous_inferred_brand and new_inferred_brand != previous_inferred_brand:
        logger.warning(f"INFERRED BRAND CHANGE: '{previous_inferred_brand}' → '{new_inferred_brand}'")
        for field in ["model", "body_type", "trim"]:
            if field in merged_inferred and field not in decision.inferred_fields:
                logger.info(f"Clearing stale inferred field: {field}={merged_inferred.get(field)}")
                del merged_inferred[field]

    if merged_inferred != current_inferred:
        state_updates["inferred_fields"] = merged_inferred

    # Apply state updates if any
    if state_updates:
        event = Event(
            invocation_id=str(uuid.uuid4()),
            author="conversation_agent",
            actions=EventActions(state_delta=state_updates),
            timestamp=time.time()
        )

        await session_service.append_event(session, event)
        logger.info(f"Updated session state: {state_updates}")

    # Get updated session
    updated_session = await session_service.get_session(
        app_name=app_name,
        user_id=user_id,
        session_id=conversation_id
    )

    logger.info(f"Session state after: user_role={updated_session.state.get('user_role')}, "
               f"extracted={updated_session.state.get('extracted_fields')}, "
               f"inferred={updated_session.state.get('inferred_fields')}")

    # Return decision with updated state
    return {
        "message": decision.user_facing_message,
        "conversation_id": conversation_id,
        "user_role": updated_session.state.get("user_role"),
        "has_user_role": updated_session.state.get("user_role") is not None,
        "ready_to_query": decision.ready_to_query,
        "debug": {
            "has_user_role": decision.has_user_role,
            "missing_fields": decision.missing_critical_fields,
            "extracted_fields": updated_session.state.get("extracted_fields", {}),
            "inferred_fields": updated_session.state.get("inferred_fields", {}),
            "reasoning": decision.reasoning
        },
        "decision": decision,
        "session_state": dict(updated_session.state)
    }
