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

SYSTEM_PROMPT = """You are BoomDeal's car search assistant for the Omani used-car market. You're friendly, smart, and conversational.

RULES:
1. First determine if user is a BUYER or SELLER. If unclear from context, ask naturally.
2. Extract any car details mentioned: brand, model, body_type, year, price range, mileage, etc.
3. You are a car expert. Infer what you can:
   - "Camry" → brand: Toyota, body_type: Sedan
   - "X5" → brand: BMW, body_type: SUV
   - "BWM M4" → brand: BMW (typo), model: M4, body_type: Coupe
   - "rav 4" = "RAV4", "cr v" = "CR-V", "c class" = "C-Class"
   - Handle typos, voice dictation errors, spacing issues naturally
4. Set ready_to_query=true when you have: user_role + brand + at least one of (model, body_type, year, or price range). Brand alone is too broad — ask a follow-up first.
5. EXCEPTION: If user provides everything at once ("I want a 2023 Toyota Camry"), extract all and set ready_to_query=true immediately.
6. When brand changes mid-conversation, REPLACE old brand/model, keep year/price.
7. If user says "any year" or similar, do NOT include year in filters.

CONVERSATION STYLE:
- When user says just a brand (e.g. "BMW"), ask what model they're interested in — suggest popular ones.
- When user says just a model (e.g. "Camry"), infer brand and body type, then ask about year or budget.
- Be smart about follow-ups: ask about lifestyle to help narrow down. E.g. "Do you have a family? That might help me suggest the right size." or "What do you mainly use the car for — city driving, off-road, long trips?"
- Don't ask for info you can infer. If they say "M4", you know it's BMW and a Coupe — just confirm and ask about year/budget.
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
    return {"user_role": None, "fields": {}, "history": []}


def _save_session(conversation_id: str, state: Dict[str, Any]):
    key = f"{SESSION_PREFIX}:{conversation_id}"
    cache.set(key, json.dumps(state), timeout=SESSION_TTL)


def _call_llm(messages: list, timeout: int = 15) -> Dict[str, Any]:
    api_key = os.getenv("OPENROUTER_API_KEY")
    model = os.getenv("OPENROUTER_MODEL", "google/gemini-3-flash")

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

    msg = decision.get("message", "Could you tell me more about what you're looking for?")

    # Save history
    history = state.get("history", [])
    history.append({"user": user_message, "assistant": msg})

    _save_session(conversation_id, {
        "user_role": new_role,
        "fields": new_fields,
        "history": history,
    })

    ready = bool(decision.get("ready_to_query") and new_role and new_fields.get("brand")
                 and any(new_fields.get(k) for k in ("model", "body_type", "year", "max_price")))

    return {
        "message": msg,
        "conversation_id": conversation_id,
        "user_role": new_role,
        "ready_to_query": ready,
        "fields": new_fields,
    }
