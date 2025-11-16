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
from google.adk.agents import Agent
from google.adk.sessions import InMemorySessionService
from google.adk.runners import InMemoryRunner
from google.adk.events import Event, EventActions
from google.genai.types import Content, Part

from apps.api.agent_models_v2 import (
    ConversationDecision,
    MODEL_TO_BRAND_MAP,
    infer_brand_from_model
)
from apps.api.brand_matcher import match_brand

logger = logging.getLogger(__name__)

# Global session service (in-memory for local testing)
_session_service = None
_decision_agent = None

def get_session_service():
    """Get or create the global InMemorySessionService."""
    global _session_service
    if _session_service is None:
        _session_service = InMemorySessionService()
        logger.info("InMemorySessionService created")
    return _session_service


def get_decision_agent():
    """
    Get or create the decision agent for structured outputs.

    This agent uses Gemini's native structured JSON mode to make
    predictable decisions about conversation flow.
    """
    global _decision_agent

    if _decision_agent is None:
        from google import genai

        api_key = os.getenv('GEMINI_API_KEY') or os.getenv('GOOGLE_API_KEY')
        if not api_key:
            raise ValueError("Missing GEMINI_API_KEY or GOOGLE_API_KEY environment variable")

        _decision_agent = genai.Client(api_key=api_key)
        logger.info("Decision agent (Gemini structured output) created")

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

    # Build model map for prompt
    model_map_str = "\n".join([
        f"- '{model}' → {brand}, {body}"
        for model, (brand, body) in sorted(MODEL_TO_BRAND_MAP.items())[:20]
    ])

    # Build system prompt with current session state
    system_prompt = f"""You are an expert car search assistant for the Omani market.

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

DECISION LOGIC:
1. If User Role in state is "buyer" or "seller" → has_user_role = True, user_role = that value
2. If current message mentions buyer/seller intent → extract it, set has_user_role = True
3. If user_role is still unknown → has_user_role = False, ask "Are you looking to buy or sell?"
4. If has_user_role = True AND brand present → ready_to_query = True
5. If has_user_role = True BUT no brand → ask "What car brand are you interested in?"

SMART INFERENCE (use model name to infer brand):
{model_map_str}

YOUR TASK:
1. Check if User Role in state OR message indicates buyer/seller
2. Extract/infer brand from message if mentioned
3. Return structured decision"""

    # Call Gemini with structured output (wrap sync call in sync_to_async)
    try:
        # Wrap the synchronous Gemini API call for use in async context
        @sync_to_async
        def call_gemini():
            return decision_client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[{"role": "user", "parts": [{"text": system_prompt}]}],
                config={
                    "response_mime_type": "application/json",
                    "response_json_schema": ConversationDecision.model_json_schema()
                }
            )

        response = await call_gemini()

        # Parse response into Pydantic model
        decision = ConversationDecision.model_validate_json(response.text)

        logger.info(f"Decision: ready_to_query={decision.ready_to_query}, "
                   f"has_user_role={decision.has_user_role}, "
                   f"user_role={decision.user_role}")

    except Exception as e:
        logger.error(f"Failed to process message: {e}", exc_info=True)

        # Fallback decision
        decision = ConversationDecision(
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
        matched_brand = match_brand(user_brand)
        if matched_brand and matched_brand != user_brand:
            logger.info(f"BM25 matched '{user_brand}' → '{matched_brand}'")
            merged_extracted["brand"] = matched_brand

    if merged_extracted != current_extracted:
        state_updates["extracted_fields"] = merged_extracted

    # Merge inferred fields (preserve old + add new)
    current_inferred = session.state.get("inferred_fields", {})
    merged_inferred = {**current_inferred, **decision.inferred_fields}

    # BM25 fuzzy brand matching for inferred fields too
    if "brand" in merged_inferred:
        user_brand = merged_inferred["brand"]
        matched_brand = match_brand(user_brand)
        if matched_brand and matched_brand != user_brand:
            logger.info(f"BM25 matched inferred '{user_brand}' → '{matched_brand}'")
            merged_inferred["brand"] = matched_brand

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
