# Implementation Plan: Intelligent BoomDeal Agent

## Status: Ready to Implement

## What's Done
✅ Added `instructor` to requirements.txt
✅ Created Pydantic models (`agent_models.py`) for structured extraction
✅ Created JSON prompt (`agent_prompt.json`) with full BoomDeal persona and Oman context
✅ Documented complete specification (`AGENT_SPEC.md`)

## What Remains

### 1. Update LLM Client (apps/api/llm_client.py)
- Import instructor
- Wrap Gemini client with instructor
- Add method for structured extraction: `extract_intent(message, conversation_history) -> AgentDecision`
- Keep existing `generate()` for natural language responses

### 2. Rewrite Chat Agent (apps/api/chat_agent.py)
- Load JSON prompt on initialization
- Use Instructor to extract `AgentDecision` from user message
- Build conversation context from history
- Use agent's decision to determine action:
  - `should_search=True` → Query database
  - `should_search=False` → Generate conversational response
- Update conversation memory with extracted context
- Generate natural language response using prompt + decision

### 3. Update Agent Logic Flow
```
User Message
    ↓
Extract Intent (Instructor + Pydantic)
    ↓
AgentDecision {intent, search_params, user_context, should_search, reasoning}
    ↓
If should_search:
    - Build CarQuery from search_params
    - Query database
    - Generate response with results
Else:
    - Generate conversational response
    - Ask clarifying question OR build rapport
    ↓
Return natural language response + results (if any)
```

### 4. Remove All Hardcoding
- No string matching for phrases
- No if/else for specific user inputs
- Agent decides everything through reasoning
- Prompt teaches principles, agent applies judgment

### 5. Testing Scenarios (for Masih)
- Exploratory user: "I need a car"
- Direct user: "Toyota Camry 2020"
- Context building: "I have 3 kids and go to beach"
- Impatient user: "Just show me something"
- Pedantic user: Multiple specific requirements
- Casual chat: "How's the weather?"
- Location-aware: "I'm in Muscat, need good AC"

## Key Files to Modify
1. `apps/api/llm_client.py` - Add Instructor integration
2. `apps/api/chat_agent.py` - Complete rewrite with new logic
3. `apps/api/agent_models.py` - Already created ✅
4. `apps/api/agent_prompt.json` - Already created ✅

## Implementation Notes
- Zero hardcoding - agent reasons from principles
- Conversation memory via conversation_id
- Adaptive to user style
- Oman context awareness
- Natural language output only
- Structured extraction internal only

## Next Steps
1. Install instructor: `uv pip install instructor`
2. Implement LLM client changes
3. Rewrite agent with new architecture
4. Test locally
5. Deploy when Masih approves
