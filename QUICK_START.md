# Quick Start - Test Chatbot & UI

**No Docker needed!** The project already connects to a remote database.

## Prerequisites
- Python 3.10+
- Git

## Setup (5 minutes)

### 1. Clone & Install
```bash
git clone <repository-url>
cd new/car-scraper-pro

# Install uv (Python package manager)
pip install uv

# Install dependencies
uv pip install -r requirements.txt
```

### 2. Environment Setup
The `.env` file is already configured to use the remote database. Just make sure it exists:

```bash
# Check if .env exists
cat .env
```

Should show:
```
GEMINI_API_KEY="AIzaSyAhSFoX67geQtVemsaCXxiomWPKkhPlTr4"
DB_NAME=carscraperpro
DB_USER=carspro
DB_PASSWORD=5432
DB_HOST=54.38.212.94
DB_PORT=5432
```

### 3. Run Backend Server
```bash
uv run python manage.py runserver 0.0.0.0:8000
```

Server will start at: `http://localhost:8000`

### 4. Run Frontend (Angular UI)

Open a **new terminal** and run:
```bash
cd client
npm install
npm start
```

Frontend will start at: `http://localhost:4200`

**Note:** The frontend now uses a proxy to connect to the backend. All `/api/` requests from the frontend will automatically go to `http://localhost:8000/api/`

## Test the Chatbot

### Option 1: Using curl (Terminal)
```bash
curl -X POST http://localhost:8000/api/chat/message/ \
  -H "Content-Type: application/json" \
  -d '{"message": "Show me Toyota cars under 5000 OMR"}'
```

### Option 2: Using Browser (Best Option!)
Open: `http://localhost:4200` (Angular UI with chatbot interface)

### Option 3: Using API Docs
Open: `http://localhost:8000/api/docs/`

## Common Issues

### Issue: "uv: command not found"
```bash
# Install uv
pip install uv

# Or use pip directly
pip install -r requirements.txt
python manage.py runserver
```

### Issue: "Port 8000 already in use"
```bash
# Kill the process
lsof -ti:8000 | xargs kill -9

# Or use different port
uv run python manage.py runserver 8001
```

### Issue: "Database connection failed"
The remote database might be down. Check with:
```bash
uv run python manage.py check --database default
```

### Issue: "Module not found"
```bash
# Reinstall dependencies
uv pip install -r requirements.txt --force-reinstall
```

## Quick Test Commands

**Health Check:**
```bash
curl http://localhost:8000/health/
```

**Chat Health:**
```bash
curl http://localhost:8000/api/chat/health/
```

**Send Chat Message:**
```bash
curl -X POST http://localhost:8000/api/chat/message/ \
  -H "Content-Type: application/json" \
  -d '{"message": "I want a Mercedes"}'
```

## Important Notes

1. **No homepage on backend!** `http://localhost:8000/` will show 404 - this is normal
2. **Use the Angular UI:** `http://localhost:4200/` for the full interface
3. **Chat API endpoint:** `POST http://localhost:8000/api/chat/message/`
4. **Use `localhost`, not `0.0.0.0`** in your browser

## Having Issues?

See `TROUBLESHOOTING.md` for common problems and solutions.

## That's It!

No Docker, no local database setup needed. The backend connects to the remote database automatically.

---

## If He Wants Docker Anyway

### Install Docker (Ubuntu/Debian)
```bash
# Update packages
sudo apt update

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Add user to docker group (no sudo needed)
sudo usermod -aG docker $USER

# Log out and back in, then test
docker --version
```

### Install Docker (Mac)
Download from: https://www.docker.com/products/docker-desktop

### Install Docker (Windows)
Download from: https://www.docker.com/products/docker-desktop

### Run with Docker
```bash
cd new/car-scraper-pro
docker-compose up
```

But again, **Docker is NOT required** for testing. The simple Python setup works fine!
