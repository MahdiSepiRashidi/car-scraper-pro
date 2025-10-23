# Troubleshooting Guide

## Common Issues & Solutions

### 1. 404 Error on Root URL (http://0.0.0.0:8000/)

**Problem:** Visiting `http://0.0.0.0:8000/` or `http://localhost:8000/` shows 404.

**Solution:** This is normal! The backend has no homepage. Use these URLs instead:

✅ **Working URLs:**
- Health check: `http://localhost:8000/health/`
- API docs: `http://localhost:8000/api/docs/`
- Chat endpoint: `http://localhost:8000/api/chat/message/` (POST)
- Admin: `http://localhost:8000/admin/`

✅ **Frontend UI:**
- Angular app: `http://localhost:4200/`

### 2. CORS Error from Frontend

**Problem:** Frontend shows CORS error when calling API.

**Solution:** Make sure backend is running with development settings:

```bash
# Check if CORS is enabled
grep -r "CORS_ALLOW_ALL_ORIGINS" carscraperpro/settings/development.py

# Should show: CORS_ALLOW_ALL_ORIGINS = True
```

If not, add to `carscraperpro/settings/development.py`:
```python
CORS_ALLOW_ALL_ORIGINS = True
ALLOWED_HOSTS = ['*']
```

### 3. Chat API "Doesn't Work"

**Problem:** Frontend says chat API is wrong or not working.

**Correct API Endpoint:**
```
POST http://localhost:8000/api/chat/message/
```

**Test it works:**
```bash
curl -X POST http://localhost:8000/api/chat/message/ \
  -H "Content-Type: application/json" \
  -d '{"message": "Show me Toyota cars"}'
```

**Expected Response:**
```json
{
  "message": "Agent response here...",
  "conversation_id": "uuid-here",
  "has_results": false,
  "cars": null,
  "total_count": null
}
```

**Frontend Configuration:**

If frontend is calling wrong URL, update `client/src/environments/environment.development.ts`:
```typescript
export const environment = {
    apiUrl: 'http://localhost:8000/api/',
    production: false,
};
```

### 4. Cannot Access 0.0.0.0:8000

**Problem:** Browser can't connect to `http://0.0.0.0:8000`

**Solution:** Use `localhost` instead:
- ❌ `http://0.0.0.0:8000`
- ✅ `http://localhost:8000`
- ✅ `http://127.0.0.1:8000`

The server binds to `0.0.0.0` (all interfaces) but you access it via `localhost`.

### 5. Frontend Can't Connect to Backend

**Checklist:**

1. **Backend is running:**
   ```bash
   curl http://localhost:8000/health/
   # Should return: {"status": "healthy", ...}
   ```

2. **Frontend is configured correctly:**
   Check `client/src/environments/environment.development.ts`:
   ```typescript
   apiUrl: 'http://localhost:8000/api/'
   ```

3. **CORS is enabled:**
   Backend should have `CORS_ALLOW_ALL_ORIGINS = True` in development settings.

4. **Both servers are running:**
   - Backend: `http://localhost:8000`
   - Frontend: `http://localhost:4200`

### 6. Database Connection Failed

**Problem:** Backend can't connect to database.

**Check connection:**
```bash
uv run python manage.py check --database default
```

**Current setup uses remote database:**
```env
DB_HOST=54.38.212.94
DB_PORT=5432
```

If remote DB is down, you'll need to set up local database (see LOCAL_SETUP.md).

### 7. Port Already in Use

**Problem:** `Error: That port is already in use.`

**Solution:**
```bash
# Find and kill process on port 8000
lsof -ti:8000 | xargs kill -9

# Or use different port
uv run python manage.py runserver 8001
```

For frontend (port 4200):
```bash
lsof -ti:4200 | xargs kill -9
```

### 8. Module Not Found Errors

**Problem:** `ModuleNotFoundError: No module named 'xyz'`

**Solution:**
```bash
# Backend
uv pip install -r requirements.txt --force-reinstall

# Frontend
cd client
npm install
```

## Quick Verification Commands

**Test Backend:**
```bash
# Health check
curl http://localhost:8000/health/

# Chat health
curl http://localhost:8000/api/chat/health/

# Send chat message
curl -X POST http://localhost:8000/api/chat/message/ \
  -H "Content-Type: application/json" \
  -d '{"message": "test"}'
```

**Test Frontend:**
```bash
# Check if Angular is running
curl http://localhost:4200/
```

## Complete API Endpoint List

### Chat Endpoints
- `POST /api/chat/message/` - Send message to chatbot
- `GET /api/chat/health/` - Check chatbot health

### Car Endpoints
- `GET /api/cars/` - List all cars
- `GET /api/cars/{id}/` - Get car details
- `GET /api/search/search/` - Search cars

### Auth Endpoints
- `POST /api/auth/register` - Register user
- `POST /api/auth/login` - Login user

### Other
- `GET /health/` - System health check
- `GET /api/docs/` - API documentation (Swagger)
- `GET /admin/` - Django admin panel

## Still Having Issues?

1. **Check logs:**
   ```bash
   # Backend logs are in terminal where you ran runserver
   # Or check logs/ directory
   ```

2. **Restart everything:**
   ```bash
   # Kill all processes
   lsof -ti:8000 | xargs kill -9
   lsof -ti:4200 | xargs kill -9
   
   # Start backend
   uv run python manage.py runserver
   
   # Start frontend (new terminal)
   cd client && npm start
   ```

3. **Verify environment:**
   ```bash
   # Check .env file exists
   cat .env
   
   # Check Python version
   python --version  # Should be 3.10+
   
   # Check Node version
   node --version  # Should be 18+
   ```

## For Your Friend

**Tell them:**

1. The backend has NO homepage - that's why `http://localhost:8000/` shows 404
2. Use the Angular UI at `http://localhost:4200/` instead
3. The chat API endpoint is: `POST http://localhost:8000/api/chat/message/`
4. CORS is already enabled, no configuration needed
5. Use `localhost`, not `0.0.0.0` in the browser
