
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
    wget gnupg unzip fonts-liberation libasound2 \
    libatk-bridge2.0-0 libatk1.0-0 libcups2 libdrm2 libgbm1 libgtk-3-0 \
    libnspr4 libnss3 libx11-6 libxcomposite1 libxdamage1 libxext6 \
    libxfixes3 libxrandr2 libxrender1 xdg-utils postgresql-client \
    nginx \
 && wget -q -O - https://dl.google.com/linux/linux_signing_key.pub | gpg --dearmor > /etc/apt/keyrings/google.gpg \
 && echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/google.gpg] http://dl.google.com/linux/chrome/deb/ stable main" \
    > /etc/apt/sources.list.d/google-chrome.list \
 && apt-get update && apt-get install -y google-chrome-stable \
 && rm -rf /var/lib/apt/lists/*

RUN apt-get update && apt-get install -y --fix-missing certbot python3-certbot-nginx

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

# Copy backend code
COPY . .

# Fix script permissions
RUN chmod +x start.sh wait-for-postgres.sh

# Collect Django static files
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
