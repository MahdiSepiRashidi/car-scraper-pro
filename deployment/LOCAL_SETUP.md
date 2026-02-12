# Local Development Setup Guide

## Prerequisites
- Python 3.10+
- PostgreSQL 14+
- Git

## Quick Start

### 1. Clone and Navigate
```bash
git clone <repository-url>
cd new/car-scraper-pro
```

### 2. Install Python Dependencies
```bash
# Install uv if you don't have it
pip install uv

# Install project dependencies
uv pip install -r requirements.txt
```

### 3. Set Up Local Database

**Option A: Using Docker (Recommended)**
```bash
# Start PostgreSQL container
docker-compose up -d pg_db

# Database will be available at localhost:5432
```

**Option B: Local PostgreSQL Installation**
```bash
# Install PostgreSQL (Ubuntu/Debian)
sudo apt update
sudo apt install postgresql postgresql-contrib

# Start PostgreSQL service
sudo systemctl start postgresql
sudo systemctl enable postgresql

# Create database and user
sudo -u postgres psql
```

In PostgreSQL shell:
```sql
CREATE DATABASE carscraperpro;
CREATE USER carspro WITH PASSWORD '5432';
GRANT ALL PRIVILEGES ON DATABASE carscraperpro TO carspro;
ALTER DATABASE carscraperpro OWNER TO carspro;
\q
```

### 4. Configure Environment Variables

Create or update `.env` file:
```bash
# Copy example file
cp .env.example .env
```

Edit `.env` with these values:
```env
# Django Settings
SECRET_KEY=ft6o=4-dl57(2=-g(dd+2exbewy&gq%)4kypydu4g$iiv5!8@r
DEBUG=True

# Database Configuration (LOCAL)
DB_NAME=carscraperpro
DB_USER=carspro
DB_PASSWORD=5432
DB_HOST=localhost
DB_PORT=5432

# OpenRouter AI Configuration
OPENROUTER_API_KEY=your-openrouter-api-key-here
OPENROUTER_MODEL=openai/gpt-5.2
```

### 5. Run Database Migrations
```bash
uv run python manage.py migrate
```

### 6. Create Admin User (Optional)
```bash
uv run python manage.py createsuperuser
```

### 7. Load Sample Data (Optional)

If you have a database dump:
```bash
# From SQL dump
psql -h localhost -U carspro -d carscraperpro < dump.sql

# Or from Django fixture
uv run python manage.py loaddata fixture.json
```

### 8. Run Development Server
```bash
uv run python manage.py runserver 0.0.0.0:8000
```

Server will be available at: `http://localhost:8000`

## API Endpoints

### Health Check
```bash
curl http://localhost:8000/health/
```

### Chat Endpoint
```bash
curl -X POST http://localhost:8000/api/v1/agent-chat/message/ \
  -H "Content-Type: application/json" \
  -d '{"message": "Show me Toyota cars"}'
```

### Authentication
```bash
# Register
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "test@example.com", "password": "password123"}'

# Login
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "test@example.com", "password": "password123"}'
```

## Troubleshooting

### Database Connection Issues
```bash
# Check if PostgreSQL is running
sudo systemctl status postgresql

# Check if database exists
psql -h localhost -U carspro -d carscraperpro -c "\dt"
```

### Port Already in Use
```bash
# Kill process on port 8000
lsof -ti:8000 | xargs kill -9

# Or use different port
uv run python manage.py runserver 8001
```

### Missing Dependencies
```bash
# Reinstall all dependencies
uv pip install -r requirements.txt --force-reinstall
```

### Database Migration Errors
```bash
# Reset migrations (WARNING: deletes all data)
uv run python manage.py migrate --fake-initial
```

## Project Structure
```
new/car-scraper-pro/
├── apps/                  # Django apps
│   ├── api/              # REST API endpoints
│   ├── cars/             # Car models
│   └── scrapers/         # Web scrapers
├── carscraperpro/        # Project settings
├── client/               # Frontend (if applicable)
├── manage.py             # Django management
└── requirements.txt      # Python dependencies
```

## Development Tips

1. **Use development settings:**
   ```bash
   export DJANGO_SETTINGS_MODULE=carscraperpro.settings.development
   ```

2. **Run tests:**
   ```bash
   uv run python manage.py test
   ```

3. **Access Django admin:**
   - URL: `http://localhost:8000/admin/`
   - Create superuser first (step 6)

4. **View API docs:**
   - Swagger: `http://localhost:8000/api/docs/`
   - ReDoc: `http://localhost:8000/api/redoc/`

## Need Help?

- Check logs in `logs/` directory
- Run with verbose output: `uv run python manage.py runserver --verbosity 3`
- Check database: `psql -h localhost -U carspro -d carscraperpro`
