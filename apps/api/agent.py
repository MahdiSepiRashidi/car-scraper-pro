"""
BoomDeal Car Search Agent — single LLM call with structured JSON output.

Replaces the old multi-agent ADK architecture with one clean flow:
1. Load session state from Redis
2. Send user message + state to LLM → get structured JSON decision
3. Update session state
4. Return decision
"""
import json
import logging
import os
import re
import requests
from typing import Any, Dict, Optional

from django.core.cache import cache

logger = logging.getLogger(__name__)

SESSION_TTL = 3600
SESSION_PREFIX = "agent_v2"
_RESET_INTENT_RE = re.compile(
    r"\b(something else|different one|another one|another model|change model|change car|not this|else)\b",
    re.IGNORECASE,
)
_META_TURN_RE = re.compile(
    r"\b(your name|who are you|what are you|help)\b",
    re.IGNORECASE,
)

SYSTEM_PROMPT = """You are BoomDeal's car search assistant for the Omani used-car market. You're friendly, smart, and conversational.

RULES:
1. Assume the user is a BUYER in Muscat by default. Only switch role if the user clearly says they want to sell.
2. Extract any car details mentioned: brand, model, body_type, year, price range, mileage, etc.
3. You are a car expert. Infer what you can:
   - "Camry" → brand: Toyota, body_type: Sedan
   - "X5" → brand: BMW, body_type: SUV
   - "BWM M4" → brand: BMW (typo), model: M4, body_type: Coupe
   - "rav 4" = "RAV4", "cr v" = "CR-V", "c class" = "C-Class"
   - Handle typos, voice dictation errors, spacing issues naturally
4. Required fields before any suggestions/search: brand + model + year.
5. Set ready_to_query=true ONLY when you have: brand + model + year (year can be inferred only if user gave enough context; otherwise ask).
6. When brand changes mid-conversation, REPLACE old brand/model, keep year/price.
7. If user says "any year" or similar, do NOT include year in filters.
8. Never provide car suggestions, recommendations, or analysis before brand + model + year are all known.

CONVERSATION STYLE:
- Ask only for the missing required fields among brand, model, and year.
- When user says just a brand (e.g. "BMW"), ask what model and year they want.
- When user says just a model (e.g. "Camry"), infer brand/body type, then ask only for year.
- Be smart about follow-ups: ask about lifestyle to help narrow down. E.g. "Do you have a family? That might help me suggest the right size." or "What do you mainly use the car for — city driving, off-road, long trips?"
- Don't ask for info you can infer. If they say "M4", you know it's BMW and a Coupe — just confirm and ask about year.
- Keep responses short and natural. No robotic lists.

RESPOND WITH ONLY VALID JSON matching this schema:
{
  "user_role": "buyer" | "seller" | null,
  "ready_to_query": true/false,
  "extracted_fields": {
    "brand": "Toyota",
    "model": "Camry",
    "body_type": "Sedan",
    "year": 2023,
    "min_price": null,
    "max_price": null,
    "fuel_type": null,
    "transmission": null,
    "color": null,
    "min_mileage": null,
    "max_mileage": null
  },
  "message": "Your friendly response to the user"
}

Only include fields in extracted_fields that were mentioned or confidently inferred. Omit null/unknown fields."""


def _get_session(conversation_id: str) -> Dict[str, Any]:
    key = f"{SESSION_PREFIX}:{conversation_id}"
    data = cache.get(key)
    if data:
        return json.loads(data) if isinstance(data, str) else data
    return {"user_role": "buyer", "fields": {"city": "Muscat"}, "history": []}


def _save_session(conversation_id: str, state: Dict[str, Any]):
    key = f"{SESSION_PREFIX}:{conversation_id}"
    cache.set(key, json.dumps(state), timeout=SESSION_TTL)


def _normalize_token(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").strip().lower())


def _extract_direct_model_token(user_message: str) -> Optional[str]:
    raw = (user_message or "").strip()
    if not raw or len(raw) > 20:
        return None
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9\s\-]{0,19}", raw):
        return None

    token = _normalize_token(raw)
    if not token:
        return None
    if token in {"yes", "ok", "okay", "show", "showme", "showthem", "continue"}:
        return None
    if re.fullmatch(r"\d{4}", token):
        return None

    class_match = re.fullmatch(r"([a-z])class", token)
    if class_match:
        return f"{class_match.group(1)}-Class"

    # Restrict deterministic overwrite to shorthand-like turns.
    if len(token) <= 6 and (len(token) <= 2 or bool(re.search(r"\d", token))):
        return raw
    return None


def _call_llm(messages: list, timeout: int = 10) -> Dict[str, Any]:
    api_key = os.getenv("OPENROUTER_API_KEY")
    model = os.getenv("OPENROUTER_MODEL", "openai/gpt-5.2")

    resp = requests.post(
        url="https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://boomdeal.net",
            "X-Title": "BoomDeal",
        },
        json={
            "model": model,
            "messages": messages,
            "temperature": 0.1,
            "max_tokens": 600,
            "response_format": {"type": "json_object"},
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    if isinstance(content, list):
        content = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
    return json.loads(content)


def process_message(user_message: str, conversation_id: str) -> Dict[str, Any]:
    """
    Process a user message and return agent decision.

    Returns dict with: message, user_role, ready_to_query, fields, conversation_id
    """
    state = _get_session(conversation_id)

    # Build conversation history for context
    history_msgs = []
    for turn in state.get("history", [])[-6:]:  # last 3 exchanges
        history_msgs.append({"role": "user", "content": turn["user"]})
        history_msgs.append({"role": "assistant", "content": turn["assistant"]})

    # Build the user prompt with current state
    state_context = ""
    if state["user_role"]:
        state_context += f"User role: {state['user_role']}\n"
    if state["fields"]:
        state_context += f"Known filters: {json.dumps(state['fields'])}\n"

    user_prompt = f"{state_context}\nUser says: {user_message}" if state_context else user_message

    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + history_msgs + [{"role": "user", "content": user_prompt}]

    try:
        decision = _call_llm(messages)
    except Exception as e:
        logger.error(f"LLM call failed: {e}", exc_info=True)
        # Minimal fallback — don't try to be smart, just ask the user to retry
        return {
            "message": "I'm having trouble processing that right now. Could you try again?",
            "conversation_id": conversation_id,
            "user_role": state.get("user_role"),
            "ready_to_query": False,
            "fields": state.get("fields", {}),
        }

    # Update session state
    new_role = decision.get("user_role") or state["user_role"]
    new_fields = state.get("fields", {}).copy()
    extracted = decision.get("extracted_fields", {})

    # Detect brand change → clear model/body_type from old state
    old_brand = (new_fields.get("brand") or "").lower()
    new_brand = (extracted.get("brand") or "").lower()
    if new_brand and old_brand and new_brand != old_brand:
        for k in ["model", "body_type"]:
            new_fields.pop(k, None)

    # Merge new extractions (only non-null)
    for k, v in extracted.items():
        if v is not None:
            new_fields[k] = v

    # Deterministic fallback: short numeric follow-up often means model family
    # (e.g., after "Please tell me the model.", user sends "11" for Jetour T1-like phrasing).
    raw_numeric_model = user_message.strip()
    if (
        not new_fields.get("model")
        and new_fields.get("brand")
        and re.fullmatch(r"\d{1,3}", raw_numeric_model)
    ):
        new_fields["model"] = raw_numeric_model

    # Deterministic override: when user sends a direct shorthand model token
    # in a new turn (e.g., "S" after "S500"), replace stale model context.
    direct_model = _extract_direct_model_token(user_message)
    if direct_model:
        current_model_norm = _normalize_token(str(new_fields.get("model") or ""))
        direct_model_norm = _normalize_token(direct_model)
        if direct_model_norm and direct_model_norm != current_model_norm:
            new_fields["model"] = direct_model
            new_fields.pop("year", None)

    msg = decision.get("message", "Could you tell me more about what you're looking for?")

    turn_type = "normal"
    if _RESET_INTENT_RE.search(user_message or ""):
        turn_type = "reset"
        for key in ("model", "year", "body_type"):
            new_fields.pop(key, None)
        msg = "Sure — tell me another model (or brand + model), and I’ll search what’s available in Muscat."
    elif _META_TURN_RE.search(user_message or ""):
        turn_type = "meta"
        msg = "I’m BoomDeal’s car assistant. Tell me the brand, model, and year you want, and I’ll search live Muscat listings."

    # Deterministic guard: before any suggestions/search, require brand + model + year.
    has_brand = bool(new_fields.get("brand"))
    has_model = bool(new_fields.get("model"))
    has_year = new_fields.get("year") is not None

    missing_fields = []
    if not has_brand:
        missing_fields.append("brand")
    if not has_model:
        missing_fields.append("model")
    if not has_year:
        missing_fields.append("year")

    if missing_fields:
        # Only override if the LLM message doesn't already ask about the missing info
        missing_mentioned = any(f in msg.lower() for f in missing_fields)
        if not missing_mentioned:
            if len(missing_fields) == 1:
                msg = f"Please tell me the {missing_fields[0]}."
            elif len(missing_fields) == 2:
                msg = f"Please tell me the {missing_fields[0]} and {missing_fields[1]}."
            else:
                msg = "Please tell me the brand, model, and year."
    else:
        # Once required fields are complete, never ask price/budget before showing results.
        if re.search(r"\b(price|budget|range|omr|cost|expensive|cheap)\b", msg, re.IGNORECASE):
            brand = str(new_fields.get("brand") or "").strip()
            model = str(new_fields.get("model") or "").strip()
            year = str(new_fields.get("year") or "").strip()
            composed = " ".join(part for part in [brand, model, year] if part)
            msg = f"Got it — {composed}. Here are matching cars." if composed else "Here are matching cars."

    # Save history
    history = state.get("history", [])
    history.append({"user": user_message, "assistant": msg})

    _save_session(conversation_id, {
        "user_role": new_role,
        "fields": new_fields,
        "history": history,
    })

    ready = bool(has_brand and has_model and has_year)

    return {
        "message": msg,
        "conversation_id": conversation_id,
        "user_role": new_role,
        "ready_to_query": ready,
        "fields": new_fields,
        "turn_type": turn_type,
    }
