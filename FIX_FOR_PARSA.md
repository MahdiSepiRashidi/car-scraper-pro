# Fix for API Connection Issue

## The Problem
You're getting an error trying to connect to `http://0.0.0.0:8000/api/chat/message`

## The Solution

### Step 1: Stop the Frontend
Press `Ctrl+C` in the terminal where Angular is running.

### Step 2: Restart the Frontend with Proxy
```bash
cd client
npm start
```

This will now use the proxy configuration that forwards API calls correctly.

### Step 3: Use the Correct URL

**❌ WRONG - Don't use these:**
- `http://0.0.0.0:8000/api/chat/message`
- `http://localhost:8000/api/chat/message`

**✅ CORRECT - Use this:**
- Open browser: `http://localhost:4200`
- The frontend will automatically call the backend through the proxy

### Step 4: Test

Open your browser and go to:
```
http://localhost:4200
```

The Angular app will make API calls to `/api/chat/message` which the proxy will forward to `http://localhost:8000/api/chat/message` automatically.

## If You Want to Test API Directly (Without Frontend)

Use `localhost`, not `0.0.0.0`:

```bash
curl -X POST http://localhost:8000/api/chat/message/ \
  -H "Content-Type: application/json" \
  -d '{"message": "Show me Toyota cars"}'
```

## Why This Happens

- Backend runs on: `http://localhost:8000`
- Frontend runs on: `http://localhost:4200`
- Frontend uses proxy to avoid CORS issues
- Browser can't connect to `0.0.0.0` - use `localhost` instead

## Quick Check

1. Backend running? Check: `curl http://localhost:8000/health/`
2. Frontend running? Check: Open `http://localhost:4200` in browser
3. Both should be running in separate terminals

## Still Not Working?

Make sure both servers are running:

**Terminal 1 (Backend):**
```bash
cd new/car-scraper-pro
uv run python manage.py runserver
```

**Terminal 2 (Frontend):**
```bash
cd new/car-scraper-pro/client
npm start
```

Then open: `http://localhost:4200` in your browser.
