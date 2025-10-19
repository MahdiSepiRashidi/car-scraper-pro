"""
Development settings for carscraperpro project.
"""
from .base import *

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

# Add development-specific apps
INSTALLED_APPS += [
    'debug_toolbar',
    'django_extensions',
]

# Add debug toolbar middleware
MIDDLEWARE += [
    'debug_toolbar.middleware.DebugToolbarMiddleware',
]

# Debug toolbar configuration
INTERNAL_IPS = [
    '127.0.0.1',
    'localhost',
]



# Email backend for development
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# Celery settings for development
CELERY_TASK_ALWAYS_EAGER = False  # Set to True to run tasks synchronously
CELERY_TASK_EAGER_PROPAGATES = True

# Less restrictive CORS for development
CORS_ALLOW_ALL_ORIGINS = True

# Static files configuration for development
STATICFILES_DIRS = [
    BASE_DIR / 'static',
]

# Disable cache for development (optional)
# CACHES = {
#     'default': {
#         'BACKEND': 'django.core.cache.backends.dummy.DummyCache',
#     }
# }

# Enhanced logging for development
LOGGING['handlers']['console']['level'] = 'DEBUG'
LOGGING['loggers']['apps.scrapers']['level'] = 'DEBUG'
LOGGING['loggers']['apps.cars']['level'] = 'DEBUG'

# Selenium WebDriver settings for development
SELENIUM_HEADLESS = True  # Set to False if you want to see the browser during development
