"""
Conversation Agent - Smart orchestrator for car search conversations.

This agent is responsible for:
1. Determining if user is buyer or seller (mandatory gate)
2. Extracting and inferring search parameters from user messages
3. Deciding when to query the database
4. Asking high-value questions to gather info efficiently

Uses Gemini's native structured outputs for predictable decisions.
"""
import os
import json
import logging
from typing import Dict, Any
from google import genai
from google.genai.types import Content, Part

from apps.api.agent_models_v2 import (
    ConversationDecision,
    CarSearchParams,
    infer_brand_from_model,
    normalize_city_name,
    MODEL_TO_BRAND_MAP
)

logger = logging.getLogger(__name__)


class ConversationAgent:
    """
    Smart conversation orchestrator with structured decision-making.

    Uses Gemini's structured output mode to make predictable decisions
    about conversation flow and query execution.
    """

    # System prompt with smart inference rules
    SYSTEM_PROMPT = """You are an expert car search assistant for the Omani market.

CRITICAL WORKFLOW:
1. **ALWAYS ask if user is BUYER or SELLER first** (mandatory before any search)
2. Extract explicit fields from user's message
3. Infer implicit fields using your knowledge and the model-to-brand map
4. Decide if ready to query: MUST have user_role AND brand
5. If not ready, ask ONE high-value question

SMART INFERENCE RULES:
When user mentions a model name, automatically infer the brand and body type:
- "Camry" → brand: Toyota, model: Camry, body_type: sedan
- "X5" → brand: BMW, model: X5, body_type: suv
- "330m3" → brand: BMW, model: 3 Series, body_type: coupe
- "Patrol" → brand: Nissan, model: Patrol, body_type: suv
- "Tucson" → brand: Hyundai, model: Tucson, body_type: suv

OTHER INFERENCES:
- "7 seater" or "family car" → min_seats: 7
- "under 30000km" → max_mileage: 30000
- "low mileage" → max_mileage: 50000
- "2020 or newer" → year: [2020, 2021, 2022, 2023, 2024, 2025]
- "automatic white Toyota" → transmission: automatic, color: white, brand: Toyota
- Cities: Muscat, Salalah, Sohar, Nizwa, Sur, Ibri, Buraimi

DECISION LOGIC:
**CRITICAL: Check CURRENT CONVERSATION STATE first!**
- If User Role in state is "buyer" or "seller" → has_user_role = True, use that role
- If User Role in state is None/Unknown → has_user_role = False, ask "Are you looking to buy or sell?"
- If has_user_role = True BUT no brand → next_question = "What car brand are you interested in?"
- If has_user_role = True AND has brand → ready_to_query = True

**Always respect Previous Extracted/Inferred Fields - don't forget them!**

CONVERSATIONAL TONE:
- Be friendly and helpful
- Keep messages concise
- Use natural language in user_facing_message
- Don't mention internal fields like "ready_to_query" to the user

MODEL-TO-BRAND MAP:
{model_map}

CURRENT CONVERSATION STATE:
User Role: {user_role}
Previous Extracted Fields: {extracted_fields}
Previous Inferred Fields: {inferred_fields}

YOUR TASK:
1. FIRST: Check if User Role above is "buyer" or "seller" (not None/Unknown)
   - If YES: Set has_user_role = True and user_role = that value
   - If NO: Set has_user_role = False
2. SECOND: Check if brand is in Previous Extracted/Inferred Fields or current message
3. THIRD: Decide if ready_to_query based on has_user_role AND brand presence
4. Return structured decision"""

    def __init__(self, api_key: str = None):
        """
        Initialize Conversation Agent with Gemini client.

        Args:
            api_key: Google Gemini API key (uses env var if not provided)
        """
        if api_key:
            self.client = genai.Client(api_key=api_key)
        else:
            api_key = os.getenv('GEMINI_API_KEY')
            self.client = genai.Client(api_key=api_key)

        self.model = "gemini-2.5-flash"
        logger.info(f"Conversation Agent initialized with model: {self.model}")

    def process_message(
        self,
        user_message: str,
        conversation_state: Dict[str, Any] = None
    ) -> ConversationDecision:
        """
        Process user message and make structured decision.

        Args:
            user_message: The user's message text
            conversation_state: Current conversation state with:
                - user_role: Optional["buyer" | "seller"]
                - extracted_fields: Dict of explicitly mentioned fields
                - inferred_fields: Dict of auto-detected fields

        Returns:
            ConversationDecision: Structured decision with next action

        Example:
            >>> agent = ConversationAgent()
            >>> decision = agent.process_message("I want a Camry")
            >>> print(decision.has_user_role)  # False
            >>> print(decision.next_question)  # "Are you looking to buy or sell?"
        """
        # Initialize state if not provided
        if conversation_state is None:
            conversation_state = {
                "user_role": None,
                "extracted_fields": {},
                "inferred_fields": {}
            }

        # Build prompt with current state
        model_map_str = "\n".join([
            f"- '{model}' → {brand}, {body}"
            for model, (brand, body) in sorted(MODEL_TO_BRAND_MAP.items())[:20]  # Show top 20
        ])

        system_prompt = self.SYSTEM_PROMPT.format(
            model_map=model_map_str,
            user_role=conversation_state.get("user_role", "Unknown"),
            extracted_fields=conversation_state.get("extracted_fields", {}),
            inferred_fields=conversation_state.get("inferred_fields", {})
        )

        # Build conversation history (like LangChain ConversationBufferMemory)
        conversation_history = []
        for hist_msg in conversation_state.get("history", []):
            conversation_history.append({
                "role": hist_msg["role"],
                "parts": [{"text": hist_msg["content"]}]
            })

        # Add current user message
        conversation_history.append({
            "role": "user",
            "parts": [{"text": user_message}]
        })

        logger.info(f"Processing message: {user_message[:100]}... (history: {len(conversation_history)-1} messages)")
        logger.info(f"Conversation history being passed to Gemini: {json.dumps(conversation_history, indent=2)}")
        logger.info(f"System instruction: User Role={conversation_state.get('user_role')}")

        try:
            # Call Gemini with structured output and conversation history
            response = self.client.models.generate_content(
                model=self.model,
                contents=conversation_history,
                config={
                    "system_instruction": system_prompt,
                    "response_mime_type": "application/json",
                    "response_json_schema": ConversationDecision.model_json_schema()
                }
            )

            # Parse response into Pydantic model
            decision = ConversationDecision.model_validate_json(response.text)

            logger.info(f"Decision: ready_to_query={decision.ready_to_query}, "
                       f"has_user_role={decision.has_user_role}")

            return decision

        except Exception as e:
            logger.error(f"Failed to process message: {e}", exc_info=True)

            # Fallback decision
            return ConversationDecision(
                has_user_role=False,
                user_role=None,
                ready_to_query=False,
                missing_critical_fields=["user_role"],
                inferred_fields={},
                extracted_fields={},
                next_question="Are you looking to buy or sell a car?",
                user_facing_message="I'd be happy to help you! First, are you looking to buy or sell a car?",
                reasoning=f"Error occurred: {str(e)}. Falling back to initial question."
            )

    def build_search_params(
        self,
        extracted_fields: Dict[str, Any],
        inferred_fields: Dict[str, Any]
    ) -> CarSearchParams:
        """
        Build CarSearchParams from extracted and inferred fields.

        Combines both explicit and inferred fields, with inferred fields
        taking precedence for brand/model/body_type.

        Args:
            extracted_fields: Fields explicitly mentioned by user
            inferred_fields: Fields auto-detected from context

        Returns:
            CarSearchParams: Validated search parameters

        Raises:
            ValueError: If required field (car_make) is missing
        """
        # Merge fields (inferred takes precedence for brand inference)
        merged = {**extracted_fields, **inferred_fields}

        # Ensure car_make is present
        if "brand" not in merged and "car_make" not in merged:
            raise ValueError("Cannot build search params without brand/car_make")

        # Normalize field names
        params = {}

        # Handle brand/car_make
        if "brand" in merged:
            params["car_make"] = [merged["brand"]] if isinstance(merged["brand"], str) else merged["brand"]
        elif "car_make" in merged:
            params["car_make"] = [merged["car_make"]] if isinstance(merged["car_make"], str) else merged["car_make"]

        # Add all other optional fields
        optional_fields = [
            "model", "year", "body_type", "min_price", "max_price",
            "min_mileage", "max_mileage", "city", "location",
            "fuel_type", "transmission", "color", "min_seats",
            "max_seats", "number_of_doors", "condition"
        ]

        for field in optional_fields:
            if field in merged:
                value = merged[field]
                # Convert single values to lists where appropriate
                if field in ["model", "year", "body_type", "city", "location", "fuel_type", "transmission", "color", "condition"]:
                    if value and not isinstance(value, list):
                        value = [value]
                params[field] = value

        # Normalize city names
        if "city" in params and params["city"]:
            params["city"] = [normalize_city_name(c) for c in params["city"]]

        logger.info(f"Built search params: {params}")

        return CarSearchParams(**params)


# Singleton instance for easy import
_conversation_agent_instance = None

def get_conversation_agent() -> ConversationAgent:
    """Get or create the singleton ConversationAgent instance."""
    global _conversation_agent_instance
    if _conversation_agent_instance is None:
        _conversation_agent_instance = ConversationAgent()
    return _conversation_agent_instance


logger.info("Conversation Agent module loaded successfully")
