# BoomDeal — Car Scraper Pro

## Quick Start
```bash
cd ~/Desktop/projects/car-scraper/new/car-scraper-pro
```

## Server
- **IP**: `79.133.51.185`, **SSH**: `ssh boomdeal` (port 22, root)
- **Prod URL**: https://boomdeal.net
- **Prod path**: `/root/boomdeal-prod`

## Agent Chat Endpoint
`POST /api/v1/agent-chat/message/`
```json
{"message": "I want a Toyota Camry 2023", "conversation_id": "optional-uuid"}
```

## Deploy
```bash
./deployment/deploy.sh prod master
```
Or push to `master` → GitHub Actions auto-deploys.

**NEVER** `docker-compose down -v` — deletes DB volumes.

## Key Config
- **LLM**: `google/gemini-3-flash` via OpenRouter
- **DB_HOST**: `db` (Docker internal)
- **REDIS_URL**: `redis://redis:6379/0`

## Active Scheduled Tasks
| Task | Schedule | Purpose |
|------|----------|---------|
| `validate_car_urls_task` | Every 6h | Check URLs for 404 → hide dead listings |
| `cleanup_old_cars` | Daily | Hide cars not seen in 30 days |

Scrapers are disabled in DB. Enable via Django admin if needed.

## Known Issues / TODO
- Agent: newly rebuilt (single-agent v2, gemini-3-flash). Monitor for edge cases.
- Scrapers: dubizzle and opensooq scrapers disabled. SooqCars was last active.
- Frontend: various UI issues listed in `new_required_changes/` folder.
- Body type mapping: some cars still in "unknown" body type.

## Architecture
See `docs/ARCHITECTURE.md` for full details.
