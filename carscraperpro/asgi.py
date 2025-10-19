"""
ASGI configuration for carscraperpro project.

This module provides ASGI application for handling both HTTP and WebSocket connections.
It enables Django to work with async servers like Uvicorn or Daphne.

For more information on this file, see:
https://docs.djangoproject.com/en/5.2/howto/deployment/asgi/
"""
import os
import sys
from django.core.asgi import get_asgi_application
from pathlib import Path

# Add the project root directory to the Python path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

# Set default Django settings module for the 'asgi' application
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.development')

# Initialize Django ASGI application early to ensure the AppRegistry is populated
# before importing code that may import ORM models
django_asgi_app = get_asgi_application()

# Import other ASGI applications or middleware here if needed
# For example, if you want to add WebSocket support in the future:
# from channels.routing import ProtocolTypeRouter, URLRouter
# from channels.auth import AuthMiddlewareStack

# For now, we'll use the basic Django ASGI application
application = django_asgi_app

# Future WebSocket/Channel routing can be added like this:
# application = ProtocolTypeRouter({
#     "http": django_asgi_app,
#     "websocket": AuthMiddlewareStack(
#         URLRouter([
#             # WebSocket URL patterns will go here
#         ])
#     ),
# })