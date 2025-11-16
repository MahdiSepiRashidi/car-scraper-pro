# Django + ADK + Async/Await: Complete Guide

## The Problem We Had

**Error Message:**
```
django.core.exceptions.SynchronousOnlyOperation: You cannot call this from an async context - use a thread or sync_to_async.
```

This error appeared when trying to use Google ADK (Agent Development Kit) agents in Django REST Framework views.

---

## Why This Happened

### Understanding the Layers

```
┌─────────────────────────────────────────────────────────────┐
│  Django View (originally SYNC)                              │
│  ├── Calls ADK session management (ASYNC)                   │
│  │   └── InMemorySessionService.get_session() [async]      │
│  │   └── InMemorySessionService.create_session() [async]   │
│  │                                                           │
│  ├── Calls Gemini API (SYNC)                                │
│  │   └── decision_client.models.generate_content() [sync]  │
│  │                                                           │
│  └── Calls Django ORM (SYNC)                                │
│      └── execute_car_query() → DjangoCarRepository [sync]   │
└─────────────────────────────────────────────────────────────┘
```

**The conflict:**
1. ADK's `InMemorySessionService` is **async-only** (all methods return coroutines)
2. Gemini's Python SDK is **sync** (blocking calls)
3. Django ORM is **sync** (blocking database queries)
4. We needed to call all three from the same view

---

## The Wrong Approach (What We Tried First)

```python
# ❌ WRONG - This causes the error!
def send_message(self, request):  # Sync view
    import nest_asyncio
    nest_asyncio.apply()

    loop = asyncio.get_event_loop()
    result = loop.run_until_complete(  # ← This breaks Django!
        process_message_adk(...)
    )
```

**Why this fails:**
- Django has its own async context management
- `loop.run_until_complete()` creates a nested event loop
- Django's ORM detects it's being called from async context and raises `SynchronousOnlyOperation`
- `nest_asyncio` tries to patch this, but it doesn't work reliably with Django's ORM

---

## The Correct Approach (What Actually Works)

### Rule of Thumb:
1. If you're calling **async** code → make your function `async` and use `await`
2. If you need to call **sync** code from async context → wrap it with `sync_to_async`

### Pattern 1: Make Django View Async

```python
from asgiref.sync import sync_to_async

# ✅ CORRECT
@action(detail=False, methods=['post'])
async def send_message(self, request):  # Add 'async'
    # Now you can directly await async functions
    agent_result = await process_message_adk(...)  # Use 'await'

    # For sync code (like Django ORM), wrap it
    query_result = await sync_to_async(execute_car_query)(**params)

    return Response(data)
```

**Key points:**
- Django 4.2+ supports async views natively
- DRF works with async views
- Use `await` directly, no `run_until_complete()` needed

### Pattern 2: Wrap Sync API Calls Inside Async Functions

```python
# In conversation_agent_adk.py
from asgiref.sync import sync_to_async

async def process_message_adk(...):
    # ADK session calls are async - use await directly
    session = await session_service.get_session(...)

    # Gemini API is SYNC - wrap it!
    @sync_to_async
    def call_gemini():
        return decision_client.models.generate_content(...)

    response = await call_gemini()  # Now it's async-safe

    # Update session (async)
    await session_service.append_event(...)
```

**Why this works:**
- `@sync_to_async` runs the sync code in a thread pool
- Django's ORM is happy because it's not in the main async context
- No event loop conflicts

---

## The Three Specific Fixes We Applied

### Fix 1: Django View (apps/api/views/multi_agent_chat_views.py)

**Before:**
```python
from rest_framework import viewsets

@action(detail=False, methods=['post'])
def send_message(self, request):  # SYNC
    # ❌ This pattern caused errors:
    loop = asyncio.get_event_loop()
    result = loop.run_until_complete(process_message_adk(...))
```

**After:**
```python
from asgiref.sync import sync_to_async

@action(detail=False, methods=['post'])
async def send_message(self, request):  # ASYNC
    # ✅ Direct await
    agent_result = await process_message_adk(...)

    # ✅ Wrap sync DB query
    if ready_to_query:
        query_result = await sync_to_async(execute_car_query)(**params)
```

### Fix 2: Gemini API Call (apps/api/conversation_agent_adk.py)

**Before:**
```python
async def process_message_adk(...):
    # ❌ Sync call in async function
    response = decision_client.models.generate_content(...)
```

**After:**
```python
from asgiref.sync import sync_to_async

async def process_message_adk(...):
    # ✅ Wrap the sync Gemini call
    @sync_to_async
    def call_gemini():
        return decision_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[...],
            config={...}
        )

    response = await call_gemini()
```

### Fix 3: Database Query (apps/api/views/multi_agent_chat_views.py)

**Before:**
```python
async def send_message(self, request):
    # ❌ Sync Django ORM call in async context
    query_result = execute_car_query(**params)
```

**After:**
```python
from asgiref.sync import sync_to_async

async def send_message(self, request):
    # ✅ Wrap the sync DB call
    query_result = await sync_to_async(execute_car_query)(**params)
```

---

## Dependencies Removed

We **removed** `nest-asyncio` from requirements.txt because it's not needed with the proper async/await pattern.

**Before:**
```
google-adk>=1.18.0
nest-asyncio==1.6.0  # ❌ NOT NEEDED
```

**After:**
```
google-adk>=1.18.0  # ✅ Just use proper async/await
```

---

## How to Debug Similar Issues

### 1. Look for the error message:
```
You cannot call this from an async context - use a thread or sync_to_async
```

### 2. Find the traceback location

The error will point to where sync code (usually Django ORM) is being called from an async context.

### 3. Check your call chain:

```
View (async?)
  → Agent function (async?)
    → API call (sync or async?)
      → Database query (sync!)
```

### 4. Apply the pattern:
- If calling async from sync: make it async + use await
- If calling sync from async: wrap with `sync_to_async`

---

## Common Patterns

### Pattern: Call sync function from async

```python
from asgiref.sync import sync_to_async

async def my_async_function():
    # Option 1: Decorator
    @sync_to_async
    def call_sync_api():
        return some_sync_library.call()

    result = await call_sync_api()

    # Option 2: Direct wrap (for simple calls)
    result = await sync_to_async(some_sync_function)(arg1, arg2)
```

### Pattern: Call async function from sync (rare, avoid if possible)

```python
from asgiref.sync import async_to_sync

def my_sync_function():
    result = async_to_sync(some_async_function)()
```

**Note:** This is generally NOT recommended in Django views. Prefer making the view async instead.

---

## Testing

### Verify async is working:

```bash
# Simple query (no DB) - tests Gemini API async wrapper
curl -X POST http://localhost/api/v1/agent-chat/message/ \
  -H "Content-Type: application/json" \
  -d '{"message":"test"}'

# Should return: agent asks for buyer/seller role
# ✅ No async errors

# Complex query (with DB) - tests database async wrapper
curl -X POST http://localhost/api/v1/agent-chat/message/ \
  -H "Content-Type: application/json" \
  -d '{"message":"I want to buy toyota"}'

# Should return: car results from database
# ✅ No async errors
```

### What to check in logs:

```bash
docker logs boomdeal 2>&1 | grep -E "async|SynchronousOnlyOperation"

# Should be empty (no async errors)
```

---

## ADK-Specific Notes

### ADK Session Services are ASYNC

All ADK session methods return coroutines:

```python
# ✅ CORRECT
session = await session_service.get_session(...)
session = await session_service.create_session(...)
await session_service.append_event(...)
```

```python
# ❌ WRONG
session = session_service.get_session(...)  # Returns coroutine, not session!
```

### ADK with Django Pattern

```python
from asgiref.sync import sync_to_async
from google.adk.sessions import InMemorySessionService

# Global session service
_session_service = None

def get_session_service():
    global _session_service
    if _session_service is None:
        _session_service = InMemorySessionService()
    return _session_service

# Your async function
async def process_with_adk(user_message: str, session_id: str):
    session_service = get_session_service()

    # ADK calls - use await
    session = await session_service.get_session(
        app_name="my_app",
        user_id="user123",
        session_id=session_id
    )

    # Gemini calls - wrap with sync_to_async
    @sync_to_async
    def call_gemini():
        return client.models.generate_content(...)

    response = await call_gemini()

    # Django ORM - wrap with sync_to_async
    results = await sync_to_async(Car.objects.filter)(brand="Toyota")

    return results
```

---

## Reference: ADK A2A Documentation Pattern

From `day-5a-agent2agent-communication.ipynb` (the pattern we learned from):

```python
async def test_a2a_communication(user_query: str):
    session_service = InMemorySessionService()

    # CRITICAL: Create session BEFORE running (async!)
    session = await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id
    )

    runner = Runner(
        agent=customer_support_agent,
        app_name=app_name,
        session_service=session_service
    )

    # Run agent asynchronously
    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=test_content
    ):
        # Process events
        pass
```

**Key takeaway:** ADK examples in Kaggle notebooks are ALL async. Don't try to make them sync.

---

## Summary Checklist

When integrating ADK with Django:

- [ ] Make your Django view `async def`
- [ ] Use `await` for all ADK session calls
- [ ] Wrap Gemini/sync API calls with `@sync_to_async`
- [ ] Wrap Django ORM calls with `sync_to_async()`
- [ ] Remove `nest-asyncio` from dependencies
- [ ] Test both simple queries and database queries
- [ ] Check logs for `SynchronousOnlyOperation` errors

---

## File Locations Reference

**Files modified for async compatibility:**

1. `apps/api/views/multi_agent_chat_views.py` - Django view (made async)
2. `apps/api/conversation_agent_adk.py` - Gemini API wrapper (added sync_to_async)
3. `apps/api/query_agent.py` - Database query function (called via sync_to_async)
4. `requirements.txt` - Removed nest-asyncio

---

## Credits

Fixed based on:
- Google ADK documentation (Day 5a: Agent2Agent Communication)
- Django 4.2+ async view support
- `asgiref.sync` utilities (part of Django)

Date: 2025-11-16
