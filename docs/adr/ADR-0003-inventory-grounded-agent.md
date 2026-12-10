# ADR-0003: Inventory-Grounded Conversational Agent

## Status

Accepted

## Date

2026-05-11

## Context

Early agent designs relied on a multi-step planner that produced free-form suggestions before
querying the catalog. This led to three recurring problems:

- The agent could recommend cars, models, or years that did not exist in the live inventory.
- Conversations looped on "no results" instead of offering nearby real options.
- Aggressive re-asking of already-known fields made the chat feel robotic and unreliable.

The product needs replies that are always grounded in the current database, cheap to run under
constrained network conditions, and predictable enough to test.

## Decision

Use a single structured LLM turn plus deterministic backend control:

1. **One LLM call returns strict JSON** — `user_role`, `ready_to_query`, extracted `fields`, and a
   natural `message`. The model's job is language understanding, not inventory knowledge.
2. **Deterministic guards run after the LLM** in `apps/api/agent.py`:
   - brand change clears stale model/body type;
   - reset/meta intents short-circuit;
   - shorthand model tokens ("S", "S400") deterministically replace stale context;
   - required-field prompts are enforced without over-asking.
3. **Grounded search** in `apps/api/views/multi_agent_chat_views.py` resolves fields against real
   `Brand`/`CarModel` rows via `apps/cars/repositories/` and queries PostgreSQL for counts and
   listings. Counts and options in replies come only from the database.
4. **Graceful fallbacks**: on an empty result, propose nearby years or similar model families with
   live counts, cache the pending choice in Redis, and continue when the user confirms.

## Consequences

- Positive:
  - The agent cannot hallucinate inventory; every recommendation is a real listing.
  - Single LLM call keeps latency and cost low and is easy to mock in unit tests.
  - Deterministic guards are straightforward to test and reason about.
- Negative:
  - Prompt/schema changes require care to keep JSON shape stable.
  - Some conversational nuance is traded for predictability.

## Follow-ups

- Expand unit coverage for new shorthand and fallback cases.
- Keep prompts and deterministic guards in sync as new intents are added.
