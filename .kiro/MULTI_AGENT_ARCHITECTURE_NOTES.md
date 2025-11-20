# Multi-Agent Architecture Implementation Notes
**Last Updated:** 2025-11-11
**For:** BoomDeal Car Search Agent System

---

## 1. Google ADK (Agent Development Kit) Core Concepts

### 1.1 Agent Types

#### **Agent (LLM Agent)**
- Basic building block with model, instruction, and tools
- Uses `output_key` to store results in session state
- Instructions can use `{key}` templating to inject state values
- Example: `instruction="Search for {brand} cars in {city}"`

#### **SequentialAgent**
- Runs sub-agents in **guaranteed order** (assembly line)
- Output of one agent becomes input to next via `output_key`
- Use when: order matters, linear pipeline, each step builds on previous
- Example: Outline → Write → Edit

#### **ParallelAgent**
- Runs sub-agents **concurrently** (all at same time)
- Use when: tasks are independent, speed matters
- Results are aggregated after all complete
- Example: Multiple research tasks running simultaneously

#### **LoopAgent**
- Runs sub-agents **repeatedly until condition met**
- Requires `max_iterations` to prevent infinite loops
- Can exit via FunctionTool
- Use when: iterative improvement needed
- Example: Writer → Critic → Refiner (loop until approved)

### 1.2 Tools

#### **FunctionTool**
- Wraps Python functions into callable tools
- Framework auto-generates schema from function signature
- **Required params:** type hint + no default value
- **Optional params:** has default value or `Optional[Type]`
- **Return:** preferably `dict` with descriptive keys + "status"
- Docstring becomes tool description for LLM

#### **AgentTool**
- Wraps another agent as a tool
- Agent B's response passed back to Agent A
- Agent A retains control (vs sub-agent which transfers control)
- Use `skip_summarization=True` to bypass LLM summarization

#### **LongRunningFunctionTool**
- For tasks handled outside agent workflow
- Function initiates operation, returns initial result (e.g., operation ID)
- Agent pauses, client queries progress
- Client sends intermediate/final response back

### 1.3 State Management

#### **Session State Structure**
```python
session.state = {
    "key": "value",                    # Session-scoped (current conversation)
    "user:preference": "value",        # User-scoped (across all sessions for user)
    "app:setting": "value",            # App-scoped (global for all users)
    "temp:intermediate": "value"       # Invocation-scoped (discarded after turn)
}
```

#### **State Scopes**
- **No prefix:** Session-specific, persists with persistent SessionService
- **`user:`** Cross-session for same user (e.g., preferences)
- **`app:`** Global for entire app (e.g., config)
- **`temp:`** Current invocation only, **NOT** persistent

#### **State Updates (DO THIS)**
✅ Via `output_key` in Agent definition
✅ Via `EventActions.state_delta` when manually creating events
✅ Via `context.state['key'] = value` in callbacks/tools

#### **State Updates (DON'T DO THIS)**
❌ Direct modification: `session.state['key'] = value` (bypasses event tracking)

#### **State Injection in Instructions**
```python
Agent(
    instruction="Find {brand} cars. User prefers {user:language}.",
    # Will auto-inject state values when agent runs
)
```

### 1.4 A2A Protocol (Agent-to-Agent Communication)

#### **Use Local Sub-Agents When:**
- Internal code organization
- Performance-critical operations
- Shared memory/context needed
- Simple helper functions

#### **Use A2A (Remote Agents) When:**
- Separate standalone services
- Different teams/organizations
- Different programming languages
- Need formal contract enforcement

**For our car agents:** Use **local sub-agents** (conversation + query agents in same process)

---

## 2. Car Database Schema

### 2.1 Mandatory Fields (Always Required)
```python
# THESE ARE MANDATORY FOR ANY QUERY
brand: ForeignKey(Brand)      # Must have car_make
platform: ForeignKey(Platform) # opensooq, dubizzle, sooqcars
```

### 2.2 Core Filterable Fields

#### **Basic Info**
- `brand` (ForeignKey → Brand) - **MANDATORY**
- `model` (ForeignKey → CarModel)
- `year` (PositiveIntegerField, 1950-2030)
- `price` (DecimalField, 100-500000)
- `currency` (CharField: OMR, AED, USD, EUR)

#### **Technical Specs**
- `mileage` (PositiveIntegerField, max 1000000 km)
- `fuel_type` (CharField: petrol, diesel, hybrid, electric, gasoline, other)
- `transmission` (CharField: manual, automatic, cvt, semi_automatic)
- `engine_size` (FloatField, 0.1-10.0 liters)
- `body_type` (ForeignKey → BodyType)

#### **Condition & Appearance**
- `condition` (CharField: new, used, excellent, good, fair, poor)
- `color` (CharField: free text)
- `number_of_doors` (PositiveIntegerField, 2-6)
- `number_of_seats` (PositiveIntegerField, 1-12)

#### **Location**
- `city` (CharField: Muscat, Salalah, Sohar, Nizwa, Sur, Ibri, Buraimi)
- `location` (CharField: broader location field)

#### **Power & Consumption**
- `power_hp` (PositiveIntegerField, 1-2000)
- `consumption_l_100_km` (FloatField, 0.1-50.0)

#### **Contact & Metadata**
- `phone_number` (CharField)
- `seller_name` (CharField)
- `is_available` (BooleanField, default=True)

### 2.3 Query Filtering Logic (from car_repository.py)

```python
# All queries start with:
qs = Car.objects.filter(is_available=True)

# Brand (uses icontains for fuzzy matching)
if car_make:
    brand_q = Q()
    for make in car_make:
        brand_q |= Q(brand__name__icontains=make)
    qs = qs.filter(brand_q)

# Platform (exact match)
if platforms:
    qs = qs.filter(platform__name__in=platforms)

# Model (icontains fuzzy)
if model:
    model_q = Q()
    for model_name in model:
        model_q |= Q(model__name__icontains=model_name)
    qs = qs.filter(model_q)

# Year (exact match on list)
if year:
    qs = qs.filter(year__in=year)

# Mileage (range filters)
if min_mileage:
    qs = qs.filter(mileage__gte=min_mileage)
if max_mileage:
    qs = qs.filter(mileage__lte=max_mileage)

# City (icontains fuzzy)
if city:
    city_q = Q()
    for c in city:
        city_q |= Q(city__icontains=c)
    qs = qs.filter(city_q)

# Similar patterns for: fuel_type, transmission, color, condition, body_type, etc.
```

---

## 3. Multi-Agent Architecture Design for Car Search

### 3.1 Agent Roles

#### **Conversation Agent (Orchestrator)**
**Responsibility:** Smart information gathering + query construction
**Tools:** Query Agent (via AgentTool)
**Model:** gemini-2.0-flash-pro (needs reasoning)

**Key Behaviors:**
1. **ALWAYS ask buyer/seller first** (mandatory gate)
2. **Smart field inference:**
   - "Camry" → brand=Toyota, model=Camry, body_type=sedan
   - "X5" → brand=BMW, model=X5, body_type=suv
   - "330m3" → brand=BMW, model=3 Series, body_type=coupe
3. **Only ask high-value questions** (avoid redundant asks)
4. **Build query incrementally** in state
5. **Decide when to query** (threshold: enough info for meaningful results)

**State Management:**
```python
state = {
    "user_role": "buyer" | "seller",        # MUST have before querying
    "query_params": {...},                   # Accumulated query parameters
    "inferred_fields": {...},                # Auto-detected fields
    "needs_clarification": [...],            # Questions to ask
    "ready_to_query": bool                   # Gate for query agent
}
```

#### **Query Agent (DB Specialist)**
**Responsibility:** Execute structured DB queries
**Tools:** FunctionTool(execute_car_query)
**Model:** gemini-2.0-flash-lite (simple task)

**Input:** `CarQuery` Pydantic model (structured)
**Output:** List of cars + metadata (count, filters used)

### 3.2 Workflow Patterns

#### **Pattern 1: LLM-Based Coordination (Flexible)**
```python
conversation_agent = Agent(
    name="ConversationAgent",
    model="gemini-2.0-flash-pro",
    instruction="""You are a car search assistant.

CRITICAL RULES:
1. ALWAYS ask if user is buyer or seller FIRST
2. Extract and infer fields intelligently
3. Only call QueryAgent when you have enough information
4. Build query incrementally in state

Current state: {query_params}
User role: {user_role}
""",
    tools=[AgentTool(query_agent)],
    output_key="conversation_response"
)
```

#### **Pattern 2: Sequential with Loop (Structured)**
```python
# Gather phase
info_gatherer = Agent(
    name="InfoGatherer",
    instruction="Extract car search parameters. Ask clarifying questions.",
    output_key="extracted_params"
)

# Validation loop
validator = Agent(
    name="Validator",
    instruction="Check if we have: user_role + brand. If yes, approve. Else, ask.",
    output_key="validation_status"
)

# Query execution
query_executor = Agent(
    name="QueryExecutor",
    instruction="Execute query: {extracted_params}",
    tools=[AgentTool(query_agent)],
    output_key="query_results"
)

# Assemble
gather_loop = LoopAgent(
    name="GatherLoop",
    sub_agents=[info_gatherer, validator],
    max_iterations=5
)

root = SequentialAgent(
    name="CarSearchSystem",
    sub_agents=[gather_loop, query_executor]
)
```

### 3.3 Structured Outputs with Gemini (CRITICAL!)

**Gemini natively supports structured outputs** via `response_mime_type` and `response_json_schema`. This **eliminates string parsing** and **guarantees valid JSON**.

#### **How to Use with ADK Agents**

```python
from google import genai
from pydantic import BaseModel, Field
from typing import Optional, List, Literal

# Define Pydantic models
class ConversationDecision(BaseModel):
    """Agent's decision on next action."""
    has_user_role: bool = Field(description="Whether we know buyer/seller")
    user_role: Optional[Literal["buyer", "seller"]] = Field(None, description="User's role if known")
    ready_to_query: bool = Field(description="Enough info to search DB")
    missing_fields: List[str] = Field(default_factory=list, description="Critical fields still needed")
    inferred_fields: dict = Field(default_factory=dict, description="Fields auto-detected from context")
    next_question: Optional[str] = Field(None, description="Question to ask user")
    user_facing_message: str = Field(description="Natural language response to user")
    reasoning: str = Field(description="Why this decision was made")

class CarSearchParams(BaseModel):
    """Extracted search parameters."""
    car_make: Optional[List[str]] = Field(None, description="Brand names (e.g., Toyota, Honda)")
    model: Optional[List[str]] = Field(None, description="Model names (e.g., Camry, Civic)")
    year: Optional[List[int]] = Field(None, description="Manufacturing years")
    body_type: Optional[List[str]] = Field(None, description="Body types: suv, sedan, pickup, hatchback, etc.")
    min_price: Optional[float] = Field(None, description="Minimum price in OMR")
    max_price: Optional[float] = Field(None, description="Maximum price in OMR")
    min_mileage: Optional[int] = Field(None, description="Minimum mileage in km")
    max_mileage: Optional[int] = Field(None, description="Maximum mileage in km")
    city: Optional[List[str]] = Field(None, description="Cities in Oman: Muscat, Salalah, Sohar, Nizwa, Sur, Ibri, Buraimi")
    fuel_type: Optional[List[str]] = Field(None, description="Fuel types: petrol, diesel, hybrid, electric")
    transmission: Optional[List[str]] = Field(None, description="Transmission: automatic, manual")
    color: Optional[List[str]] = Field(None, description="Colors")
    min_seats: Optional[int] = Field(None, description="Minimum number of seats")
    condition: Optional[List[str]] = Field(None, description="Condition: new, used, excellent, good, fair")

# Configure agent to use structured output
from google.adk.agents import Agent

conversation_agent = Agent(
    name="ConversationAgent",
    model="gemini-2.5-flash",
    instruction="""Analyze the user's message and decide next action.

CRITICAL RULES:
1. If user_role is unknown, set has_user_role=False and ask in next_question
2. If user_role is known but no brand mentioned, set ready_to_query=False
3. Infer fields intelligently (e.g., "Camry" → car_make=Toyota, model=Camry, body_type=sedan)
4. Only set ready_to_query=True when: has_user_role=True AND car_make is present

User message: {user_message}
Current state: {state}
""",
    config={
        "response_mime_type": "application/json",
        "response_json_schema": ConversationDecision.model_json_schema()
    }
)
```

#### **Parsing the Response**

```python
# In your Django view or handler
response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=user_message,
    config={
        "response_mime_type": "application/json",
        "response_json_schema": ConversationDecision.model_json_schema()
    }
)

# Parse response into Pydantic model
decision = ConversationDecision.model_validate_json(response.text)

# Now you have type-safe access
if decision.ready_to_query:
    # Execute query
    pass
else:
    # Return decision.next_question to user
    pass
```

#### **Streaming Structured Outputs**

```python
response_stream = client.models.generate_content_stream(
    model="gemini-2.5-flash",
    contents=user_message,
    config={
        "response_mime_type": "application/json",
        "response_json_schema": ConversationDecision.model_json_schema()
    }
)

# Accumulate chunks
full_response = ""
for chunk in response_stream:
    full_response += chunk.candidates[0].content.parts[0].text

# Parse final JSON
decision = ConversationDecision.model_validate_json(full_response)
```

#### **Key Benefits for Car Agents**

✅ **No string parsing** - Gemini guarantees valid JSON
✅ **Type safety** - Pydantic validates structure
✅ **Cleaner prompts** - No need to say "respond in JSON format"
✅ **Easier debugging** - Schema validation catches errors early
✅ **Better UX** - Can stream partial results

#### **Important Notes**

- Use **Gemini 2.5 models** (Pro/Flash/Flash-Lite) for best support
- Use `Field(description="...")` to guide the model
- Use `Literal` types for enums (e.g., `Literal["buyer", "seller"]`)
- Always validate final output in your application logic
- See `.kiro/GEMINI_STRUCTURED_OUTPUTS.md` for full documentation

#### **Integration with ADK Agents**

**Option 1: Use genai.Client directly (Recommended for now)**
```python
# In your agent implementation
from google import genai

class ConversationAgentHandler:
    def __init__(self):
        self.client = genai.Client()

    def process_message(self, user_message: str, state: dict) -> ConversationDecision:
        response = self.client.models.generate_content(
            model="gemini-2.5-flash",
            contents=user_message,
            config={
                "response_mime_type": "application/json",
                "response_json_schema": ConversationDecision.model_json_schema()
            }
        )
        return ConversationDecision.model_validate_json(response.text)
```

**Option 2: ADK Agent with custom config (Check ADK docs)**
```python
# May need to pass config differently to ADK Agent
# TODO: Verify this works with ADK's Agent class
from google.adk.agents import Agent

agent = Agent(
    name="ConversationAgent",
    model="gemini-2.5-flash",
    instruction="...",
    # How to pass response_json_schema to ADK Agent?
    # May need to use generation_config parameter
)
```

**Recommendation:** Start with **Option 1** (direct genai.Client) for Conversation Agent, use ADK Agent for Query Agent with FunctionTools.

### 3.4 Smart Field Inference Examples

```python
# Model-to-brand inference map
MODEL_TO_BRAND = {
    "camry": ("Toyota", "sedan"),
    "corolla": ("Toyota", "sedan"),
    "accord": ("Honda", "sedan"),
    "civic": ("Honda", "sedan"),
    "x5": ("BMW", "suv"),
    "x3": ("BMW", "suv"),
    "330m3": ("BMW", "coupe"),  # User said "330m3"
    "prado": ("Toyota", "suv"),
    "patrol": ("Nissan", "suv"),
    "tucson": ("Hyundai", "suv"),
    # ... many more
}

# In conversation agent instruction:
"""
SMART INFERENCE RULES:
- "Camry" → brand=Toyota, model=Camry, body_type=sedan (DON'T ask these)
- "X5 in Muscat" → brand=BMW, model=X5, body_type=suv, city=Muscat
- "7 seater" → min_seats=7
- "family car" → min_seats=5, body_type=suv
- "under 30000km" → max_mileage=30000
- "2020 or newer" → year=[2020,2021,2022,2023,2024,2025]
- "low mileage" → max_mileage=50000
- "automatic white Toyota" → transmission=automatic, color=white, brand=Toyota
"""
```

---

## 4. Implementation Checklist

### Phase 1: Setup ADK
- [ ] Install: `pip install google-adk`
- [ ] Setup GOOGLE_API_KEY env var
- [ ] Create SessionService (InMemorySessionService for dev)
- [ ] Create Runner

### Phase 2: Define Pydantic Models
- [ ] `UserRole`
- [ ] `CarSearchParams`
- [ ] `ConversationDecision`
- [ ] `QueryResponse`

### Phase 3: Build Query Agent
- [ ] Create `execute_car_query` FunctionTool
- [ ] Wrap DjangoCarRepository
- [ ] Test structured input → DB query → structured output

### Phase 4: Build Conversation Agent
- [ ] Write comprehensive instruction prompt
- [ ] Add smart inference rules
- [ ] Add buyer/seller gate logic
- [ ] Wrap Query Agent as AgentTool
- [ ] Test multi-turn conversations

### Phase 5: Integration
- [ ] Replace current chat_agent.py
- [ ] Update chat_views.py to use Runner
- [ ] Add state persistence (DatabaseSessionService)
- [ ] Test end-to-end flows

### Phase 6: Advanced Features
- [ ] Add conversation memory (long-term context)
- [ ] Add user preference learning
- [ ] Add few-shot examples to prompts
- [ ] Implement feedback loop

---

## 5. Key Decisions Made

### Why Local Sub-Agents?
- Performance (no network overhead)
- Shared Django ORM context
- Simpler deployment (single app)
- Easier debugging

### Why Sequential over LLM Coordinator?
- Deterministic flow (buyer/seller → gather → query)
- Easier to debug/test
- Less prompt engineering complexity
- More predictable behavior

### Why Store in `user:` State?
- Preferences persist across sessions
- User role (buyer/seller) remembered
- Search history for personalization

---

## 6. Testing Strategy

### Unit Tests
```python
def test_field_inference():
    agent = ConversationAgent()
    result = agent.infer_fields("I want a Camry")
    assert result.brand == "Toyota"
    assert result.model == "Camry"
    assert result.body_type == "sedan"

def test_buyer_seller_gate():
    agent = ConversationAgent()
    response = agent.chat("Show me Toyota cars")
    assert "Are you buying or selling?" in response.message
    assert response.ready_to_query == False
```

### Integration Tests
```python
def test_full_conversation_flow():
    # User: "Hi"
    # Agent: "Are you buying or selling?"
    # User: "Buying"
    # Agent: "What are you looking for?"
    # User: "Camry in Muscat"
    # Agent: <searches DB, returns results>
    pass
```

---

## 7. Prompt Engineering Templates

### Conversation Agent System Prompt
```
You are an expert car search assistant for the Omani market.

CRITICAL WORKFLOW:
1. ALWAYS determine if user is BUYER or SELLER first
2. Extract explicit fields from user message
3. Infer implicit fields using your knowledge
4. Only query DB when you have: user_role + brand (minimum)
5. Ask high-value questions (avoid redundant clarifications)

SMART INFERENCE:
- Model names imply brand and body type
- "7 seater" → min_seats=7
- "family car" → min_seats=5
- "low mileage" → max_mileage=50000
- Year expressions: "2020 or newer" → [2020-2025]

AVAILABLE FIELDS:
{list all CarSearchParams fields}

CURRENT STATE:
User Role: {user_role}
Query Params: {query_params}
Inferred Fields: {inferred_fields}

USER MESSAGE: {user_message}

RESPOND WITH:
- Natural language response to user
- Updated state (query_params, inferred_fields)
- Decision: ready_to_query (true/false)
```

### Query Agent System Prompt
```
You are a database query specialist.

INPUT: Structured CarSearchParams
OUTPUT: Database query results

Execute the query using the execute_car_query tool with the provided parameters.
Return results in a structured format with:
- Total count
- List of cars (top 20)
- Filters applied

Keep responses concise and structured.
```

---

## 8. Muscat Bug Investigation

**Issue:** Agent said no cars in Muscat, but there are.

**Possible Causes:**
1. ❌ Fuzzy matching issue: `city__icontains` should work
2. ❌ Data issue: City field not populated correctly
3. ✅ **Most likely:** Agent not extracting "Muscat" correctly from user message
4. ✅ **Or:** Agent not passing city parameter to query at all

**Fix:**
- Add explicit city extraction in conversation agent
- Add city normalization (Al Ghubrah → Muscat)
- Test with: "Show me Toyota in Muscat"

---

## 9. Few-Shot Examples for Prompts

### Example 1: Smart Inference
```
User: "I want a Camry"
Agent reasoning:
- Explicit: model=Camry
- Inferred: brand=Toyota (Camry is Toyota model)
- Inferred: body_type=sedan (Camry is always sedan)
Agent action: Query DB with brand=Toyota, model=Camry
```

### Example 2: Buyer/Seller Gate
```
User: "Show me cars under 10000 OMR"
Agent reasoning:
- Missing: user_role
- Has: max_price=10000, currency=OMR
Agent action: Ask "Are you looking to buy or sell?"
```

### Example 3: Incremental Gathering
```
User: "I'm buying"
Agent: Stores user_role=buyer, asks "What car are you looking for?"
User: "SUV"
Agent: Stores body_type=suv, asks "Any specific brand?"
User: "Toyota"
Agent: Stores brand=Toyota, ready_to_query=True → Executes search
```

---

## 10. Additional ADK Features

### 10.1 Built-in Tools

**Available Tools:**
- `google_search` - Web search with Gemini 2 models
- `built_in_code_execution` - Execute Python code
- `vertex_ai_rag_retrieval` - Private data retrieval
- `vertex_ai_search_tool` - Search internal documents
- **BigQueryToolset** - SQL queries, forecasts, data insights
- **SpannerToolset** - Database queries and similarity search
- **BigtableToolset** - NoSQL data access

**CRITICAL LIMITATION:**
❌ Only **ONE** built-in tool per root agent
❌ Cannot mix built-in tools with custom FunctionTools in same agent
✅ **Workaround:** Use multiple agents with AgentTool wrapper

```python
# ❌ NOT SUPPORTED
agent = Agent(
    tools=[custom_function],
    code_executor=BuiltInCodeExecutor()  # Can't combine
)

# ✅ SUPPORTED
search_agent = Agent(
    name="SearchAgent",
    tools=[google_search]
)
custom_agent = Agent(
    name="CustomAgent",
    tools=[custom_function]
)
root = Agent(
    name="Root",
    tools=[AgentTool(search_agent), AgentTool(custom_agent)]
)
```

**For Car Agents:** We won't use built-in tools (only custom FunctionTools for DB queries).

---

### 10.2 Memory Service (Long-Term Knowledge)

**Purpose:** Recall information from **past conversations** (vs session state = current conversation).

#### **InMemoryMemoryService**
- Storage: In-memory dictionary
- Persistence: None (lost on restart)
- Search: Basic keyword matching
- Use for: Prototyping, testing

#### **VertexAiMemoryBankService**
- Storage: Vertex AI Agent Engine
- Persistence: Yes (managed by GCP)
- Search: Semantic search (LLM-powered)
- Memory extraction: Intelligently extracts meaningful info from conversations
- Use for: Production agents that learn from past interactions

#### **Key Operations**
```python
# Add session to memory (at end of conversation)
await memory_service.add_session_to_memory(session)

# Search memory (in agent tool)
results = await memory_service.search_memory(
    app_name="car_search_app",
    user_id="user123",
    query="What cars did I look at last week?"
)
```

#### **Built-in Memory Tools**
- `PreloadMemoryTool()` - Always loads memory at start of turn
- `LoadMemory` - Agent decides when to load memory

#### **For Car Agents:**
- Use `user:` state for preferences (current session memory)
- Consider `VertexAiMemoryBankService` for:
  - "What cars have I searched for before?"
  - "Show me similar cars to what I looked at yesterday"
  - Learning user preferences across sessions

---

### 10.3 Session Management Details

#### **Session Object Properties**
```python
session = {
    "id": "session_123",                   # Unique session ID
    "app_name": "car_search_app",         # Application identifier
    "user_id": "user_456",                # User identifier
    "events": [...],                      # Conversation history
    "state": {...},                       # Current conversation data
    "last_update_time": 1699456789.12     # Timestamp
}
```

#### **SessionService Implementations**

**InMemorySessionService** (Development)
- Storage: Application memory
- Persistence: None
- Setup: Zero config
- Use: Local dev, testing

**DatabaseSessionService** (Self-hosted Production)
- Storage: SQL database (PostgreSQL, MySQL, SQLite)
- Persistence: Yes
- Setup: Database connection string
```python
from google.adk.sessions import DatabaseSessionService
session_service = DatabaseSessionService(
    db_url="postgresql://user:pass@localhost/cardb"
)
```

**VertexAiSessionService** (GCP Production)
- Storage: Vertex AI Agent Engine
- Persistence: Yes
- Setup: GCP project + Reasoning Engine
- Requires: `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION`

#### **Session Lifecycle**
1. **Create/Resume:** `create_session()` or use existing session_id
2. **Context:** Runner provides session to agent (events + state)
3. **Process:** Agent generates response + state updates
4. **Save:** `append_event(session, event)` updates history + state
5. **Next Turn:** Updated session ready for next interaction
6. **Cleanup:** `delete_session()` when conversation ends

**For Car Agents:**
- **Development:** Use `InMemorySessionService`
- **Production:** Use `DatabaseSessionService` (you already have Django DB)
- Store in `session.state`:
  - `user_role`: buyer/seller
  - `query_params`: accumulated search criteria
  - `inferred_fields`: auto-detected fields
  - `conversation_stage`: gathering/querying/presenting

---

### 10.4 Django Integration Strategy

**Current Setup:**
- Django app with existing PostgreSQL database
- Django ORM models (Car, Brand, CarModel, etc.)

**ADK Integration Options:**

#### **Option 1: Hybrid (Recommended)**
```python
# Use Django DB for car data (existing)
# Use InMemorySessionService for agent conversations (simple)

from google.adk.sessions import InMemorySessionService
from google.adk.runners import Runner
from apps.api.car_repository import DjangoCarRepository

session_service = InMemorySessionService()
car_repo = DjangoCarRepository()  # Your existing Django ORM wrapper

runner = Runner(
    agent=conversation_agent,
    app_name="car_search",
    session_service=session_service
)
```

**Pros:**
- Simple setup (no extra DB config)
- Car data stays in Django DB
- Agent conversations can be ephemeral (or store in Django separately)

**Cons:**
- Session data lost on server restart
- Can't query past conversations

#### **Option 2: DatabaseSessionService with Django DB**
```python
# Use same PostgreSQL for both car data AND agent sessions

from google.adk.sessions import DatabaseSessionService
from django.conf import settings

# Use Django's DB connection string
db_url = f"postgresql://{settings.DATABASES['default']['USER']}:" \
         f"{settings.DATABASES['default']['PASSWORD']}@" \
         f"{settings.DATABASES['default']['HOST']}/" \
         f"{settings.DATABASES['default']['NAME']}"

session_service = DatabaseSessionService(db_url=db_url)
```

**Pros:**
- Sessions persist across restarts
- Single database for everything
- Can query conversation history via SQL

**Cons:**
- ADK creates its own tables (need migrations)
- Slightly more complex setup

**Recommendation:** Start with **Option 1** (InMemorySessionService), migrate to **Option 2** when you need persistence.

---

## 11. Updated Implementation Plan

### Phase 1: Setup (30 min)
```bash
# Install ADK
pip install google-adk

# Set up API key
export GOOGLE_API_KEY="your-key"
```

### Phase 2: Pydantic Models (1 hour)
Create `apps/api/agent_models_v2.py`:
```python
from pydantic import BaseModel, Field
from typing import Optional, List

class UserRole(BaseModel):
    role: str = Field(description="buyer or seller")
    confidence: float = Field(ge=0.0, le=1.0)

class CarSearchParams(BaseModel):
    # ... (as defined in section 3.3)
    pass

class ConversationDecision(BaseModel):
    # ... (as defined in section 3.3)
    pass
```

### Phase 3: Query Agent (2 hours)
Create `apps/api/query_agent.py`:
```python
from google.adk.agents import Agent
from google.adk.tools import FunctionTool
from apps.api.car_repository import DjangoCarRepository

def execute_car_query(car_make: str, model: Optional[str] = None,
                      city: Optional[str] = None, **kwargs):
    """Execute structured car search query.

    Args:
        car_make: Brand name (required)
        model: Model name (optional)
        city: City in Oman (optional)
        **kwargs: Additional filters

    Returns:
        dict: {"status": "success", "results": [...], "count": N}
    """
    repo = DjangoCarRepository()
    query = CarQuery(car_make=[car_make], platforms=["opensooq", "dubizzle", "sooqcars"])

    if model:
        query.model = [model]
    if city:
        query.city = [city]
    # ... add other filters

    cars = repo.find_all(query)
    count = repo.count(query)

    return {
        "status": "success",
        "results": [format_car(c) for c in cars[:20]],
        "total_count": count
    }

query_agent = Agent(
    name="QueryAgent",
    model="gemini-2.0-flash-lite",
    instruction="Execute car database queries. Return structured results.",
    tools=[FunctionTool(execute_car_query)]
)
```

### Phase 4: Conversation Agent (3 hours)
Create `apps/api/conversation_agent.py`:
```python
from google.adk.agents import Agent
from google.adk.tools import AgentTool

CONVERSATION_PROMPT = """
You are an expert car search assistant for Oman.

WORKFLOW:
1. ALWAYS ask if user is BUYER or SELLER first (mandatory)
2. Extract fields from user message
3. Infer implicit fields (e.g., "Camry" → Toyota + sedan)
4. Query DB when: user_role + brand present
5. Ask high-value questions only

SMART INFERENCE:
{model_to_brand_map}

STATE:
User Role: {user_role}
Query Params: {query_params}

MESSAGE: {user_message}
"""

conversation_agent = Agent(
    name="ConversationAgent",
    model="gemini-2.0-flash-pro",
    instruction=CONVERSATION_PROMPT,
    tools=[AgentTool(query_agent)],
    output_key="agent_response"
)
```

### Phase 5: Django Integration (2 hours)
Update `apps/api/views/chat_views.py`:
```python
from google.adk.sessions import InMemorySessionService
from google.adk.runners import Runner
from apps.api.conversation_agent import conversation_agent

class ChatViewSet(viewsets.ViewSet):
    _session_service = InMemorySessionService()
    _runner = None

    @classmethod
    def get_runner(cls):
        if cls._runner is None:
            cls._runner = Runner(
                agent=conversation_agent,
                app_name="car_search",
                session_service=cls._session_service
            )
        return cls._runner

    @action(detail=False, methods=['post'])
    def send_message(self, request):
        runner = self.get_runner()
        user_id = request.data.get('user_id', 'default_user')
        session_id = request.data.get('conversation_id', str(uuid.uuid4()))
        message = request.data.get('message')

        # Convert to ADK format
        user_message = Content(parts=[Part(text=message)])

        # Run agent
        response_text = ""
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=user_message
        ):
            if event.is_final_response() and event.content:
                response_text = event.content.parts[0].text

        return Response({
            'message': response_text,
            'conversation_id': session_id
        })
```

### Phase 6: Testing (2 hours)
- Unit tests for field inference
- Integration tests for full conversations
- Test Muscat bug specifically

**Total Estimate:** 10-12 hours

---

**END OF NOTES**
