# API Endpoints Reference

## Summary
All API endpoints follow this structure:
- **Base URL (Production):** `https://boomdeal.net/api/`
- **Base URL (Test):** `http://test.boomdeal.net:8080/api/`
- **Base URL (Local):** `http://localhost:8000/api/`

## Frontend Configuration

### Environment Files
- **environment.prod.ts:** `apiUrl: 'https://boomdeal.net/api/v1/'`
- **environment.test.ts:** `apiUrl: 'http://test.boomdeal.net:8080/api/v1/'`
- **environment.ts:** `apiUrl: 'http://a/api/v1/'` (proxied to localhost:8000)

### How Frontend Builds URLs

**For Chat (chat.service.ts):**
```typescript
apiUrl + 'agent-chat/message/'
=> https://boomdeal.net/api/v1/agent-chat/message/
```

**For Wizard & Analysis (car.service.ts):**
```typescript
apiUrl.replace('/v1/', '/') + 'landing/wizard/makes'
=> https://boomdeal.net/api/landing/wizard/makes
```

## Complete Endpoint List

### Chat Endpoints
- **POST** `/api/v1/agent-chat/message/` - Send chat message
- **GET** `/api/v1/agent-chat/health/` - Health check
- **DELETE** `/api/v1/agent-chat/conversation/<id>/` - Delete conversation

### Landing/Wizard Endpoints
- **POST** `/api/landing/search-analysis` - Car search and analysis
- **GET** `/api/landing/wizard/makes` - Get car makes
- **GET** `/api/landing/wizard/models` - Get car models
- **GET** `/api/landing/wizard/body-types` - Get body types
- **GET** `/api/landing/wizard/years` - Get years
- **GET** `/api/landing/wizard/cities` - Get cities
- **GET** `/api/landing/wizard/colors` - Get colors

### V1 API Endpoints (REST)
- **GET** `/api/v1/cars/` - List cars
- **GET** `/api/v1/cars/{id}/` - Car details
- **GET** `/api/v1/cars/{id}/similar/` - Similar cars
- **GET** `/api/v1/cars/{id}/price_history/` - Price history
- **GET** `/api/v1/cars/popular/` - Popular cars
- **GET** `/api/v1/cars/featured/` - Featured cars
- **GET** `/api/v1/brands/` - List brands
- **GET** `/api/v1/brands/{slug}/` - Brand details
- **GET** `/api/v1/search/search/` - Search cars
- **POST** `/api/v1/search/search/` - Advanced search

### Auth Endpoints
- **POST** `/api/auth/login` - Login
- **POST** `/api/auth/register` - Register
- **POST** `/api/auth/refresh/` - Refresh token

## URL Routing (Backend)

### Main Project (carscraperpro/urls.py)
```python
path("api/", include("apps.api.urls"))
path("api/", include("apps.wizard.urls"))
```

### API App (apps/api/urls.py)
```python
router.register(r"agent-chat", MultiAgentChatViewSet, basename="agent-chat")
path("v1/", include(router.urls))
```

### Wizard App (apps/wizard/urls.py)
```python
router.register(r"landing/wizard", WizardViewSet, basename="wizard")
path("landing/search-analysis", SearchAnalysisView.as_view())
```

## Testing Endpoints

### Test Chat
```bash
curl -X POST https://boomdeal.net/api/v1/agent-chat/message/ \
  -H "Content-Type: application/json" \
  -d '{"message":"hello","conversation_id":"test"}'
```

### Test Analysis
```bash
curl -X POST https://boomdeal.net/api/landing/search-analysis \
  -H "Content-Type: application/json" \
  -d '{"role":"buyer","car_makes":["toyota"],"platforms":["opensooq"]}'
```

### Test Wizard
```bash
curl "https://boomdeal.net/api/landing/wizard/makes?role=buyer&country=OM"
```

## Common Issues

### Issue: "Page not found at /api/agent-chat/message/"
**Cause:** Frontend using `/api/` instead of `/api/v1/`
**Fix:** Update environment files to use `/api/v1/`

### Issue: "No module named 'apps.api.views.multi_agent_chat_views'"
**Cause:** Docker container has cached old code
**Fix:** Rebuild with `docker-compose up -d --build --force-recreate`

### Issue: Endpoints return empty or old data
**Cause:** Database not updated or backend filter missing
**Fix:** Check `is_available=True, is_deleted=False` filter in views
