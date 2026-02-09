
# ======== FRONTEND BUILD ========
FROM node:20-alpine AS frontend-build
WORKDIR /client
COPY client/package*.json ./
RUN npm install
COPY client/ .

# CACHE-BUSTING: Force rebuild when ANGULAR_ENV changes
ARG ANGULAR_ENV
RUN echo "Building for environment: ${ANGULAR_ENV}" > /tmp/build-env.txt && \
    npm run build -- --configuration=${ANGULAR_ENV}

# ======== FINAL IMAGE (NGINX + BACKEND + CHROME) ========
# Use base image with pre-installed system packages (build base image separately)
# To use base image: uncomment next line and comment python:3.12-slim
# FROM boomdeal-base:20251120

# For now, keep using python:3.12-slim (comment this when using base image)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install system dependencies (skip this when using base image)
RUN apt-get update && apt-get install -y --fix-missing\
    postgresql-client \
    nginx \
 && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

# Copy backend code
COPY . .

# Fix script permissions
RUN chmod +x start.sh wait-for-postgres.sh

# Collect Django static files
ENV DJANGO_SETTINGS_MODULE=carscraperpro.settings.production
RUN python manage.py collectstatic --noinput

RUN mkdir -p /etc/ssl/boomdeal/
COPY ./certs/* /etc/ssl/boomdeal/ 
ARG NGINX
COPY ./nginx/${NGINX} /etc/nginx/sites-available/default

# Copy frontend build
COPY --from=frontend-build ./client/dist/car-scraper/browser /usr/share/nginx/html/

# Copy backend static files (icons)
COPY ./static /usr/share/nginx/html/icons/


# Expose HTTP port
EXPOSE ${PORT}

CMD ["sh", "./start.sh"]
