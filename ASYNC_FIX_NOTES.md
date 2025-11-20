# Async Django + ADK Fixes & Important Notes

## Critical Environment Configuration

**Angular Environment Files:**
- `angular.json` has `"defaultConfiguration": "local"`
- This means `npm run build` uses `environment.local.ts` NOT `environment.prod.ts`
- **ALWAYS update `environment.local.ts` when changing API URLs**
- Current correct config:
  - `apiUrl: 'http://localhost/api/v1/'` (note the `/v1/` at the end!)
  - Backend routes are under `/api/v1/` via DRF router

**Files to update when changing API URL:**
1. `client/src/environments/environment.local.ts` (used by default build)
2. `client/src/environments/environment.ts` (dev)
3. `client/src/environments/environment.prod.ts` (production)

## Async Context Issues - CRITICAL

### The Problem
When calling Django ORM queries from async functions, you MUST wrap them with `sync_to_async`.

### Example Error
```
ERROR: You cannot call this from an async context - use a thread or sync_to_async.
```

### The Fix (conversation_agent_adk.py)

**WRONG:**
```python
async def process_message_adk(...):
    ...
    matched_brand = match_brand(user_brand)  # ❌ FAILS - ORM call in async context
```

**CORRECT:**
```python
async def process_message_adk(...):
    ...
    matched_brand = await sync_to_async(match_brand)(user_brand)  # ✅ WORKS
```

### Locations Fixed
- `apps/api/conversation_agent_adk.py:239` - BM25 brand matching for extracted fields
- `apps/api/conversation_agent_adk.py:254` - BM25 brand matching for inferred fields

### Rule of Thumb
- If function is `async def`, any Django ORM call must be wrapped:
  - `await sync_to_async(function_name)(args)`
- If function is `def` (sync), Django ORM calls work normally
- Views using gunicorn (WSGI) must be `def` not `async def`
- Wrap async calls in sync views with `async_to_sync()`

### IMPORTANT: Deployment After Python Code Changes
**After modifying Python files, you MUST REBUILD the container:**
```bash
docker-compose up -d --build web
```
**DO NOT use `docker-compose restart web` - it won't work!**

- Python code is **COPIED into the image** during build (via `COPY . .` in Dockerfile)
- Code is NOT volume-mounted, so restarts won't pick up changes
- You MUST rebuild to get updated code into the image
- Symptoms of old code: Errors show old line numbers, fixes don't apply, git diff shows changes but errors persist

## Multi-Agent Flow Changes

**Agent now:**
1. Collects ALL required fields: user_role, car_make, body_type, model, year
2. City hardcoded to "Muscat"
3. Returns full `AnalysisResponse` with stats + cars ONLY when all fields collected
4. Frontend displays inline analysis (scrollable) inside chatbox

**IMPORTANT - Required Fields:**
- Agent will NOT execute query until ALL fields present:
  - user_role (buyer/seller)
  - brand (car_make)
  - model (e.g., Camry, Civic)
  - body_type (e.g., SUV, Sedan)
  - year (e.g., 2020, 2021)
- Analysis page displays ONLY when ready_to_query=True

**UI Fix:**
- Analysis container now INSIDE `.scroll-box` for proper scrolling
- Max-height: 500px with overflow-y: auto
- Users can scroll through chat history + analysis

**Key files:**
- Backend: `apps/api/views/multi_agent_chat_views.py`
- Frontend: `client/src/app/components/hero-search/`
- Agent: `apps/api/conversation_agent_adk.py`
