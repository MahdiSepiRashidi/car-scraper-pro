"""
API URL configuration for Phase 4 implementation.

This module defines all REST API endpoints with proper routing
to ViewSets and individual views.
"""

from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView
from apps.api.views.auth_views import CustomTokenObtainPairView

from apps.api.views import (BrandViewSet, CarViewSet, SearchViewSet,
                            StatsViewSet, ChatViewSet)
from apps.api.views.multi_agent_chat_views import MultiAgentChatViewSet
from apps.api.views import landing_wizard

# Create router and register viewsets
router = DefaultRouter()

# Register viewsets with the router
router.register(r"cars", CarViewSet, basename="car")
router.register(r"brands", BrandViewSet, basename="brand")
router.register(r"search", SearchViewSet, basename="search")
router.register(r"stats", StatsViewSet, basename="stats")
router.register(r"chat", ChatViewSet, basename="chat")
router.register(r"agent-chat", MultiAgentChatViewSet, basename="agent-chat")

# URL patterns
urlpatterns = [
    # Router URLs (includes all viewset endpoints)
    path("v1/", include(router.urls)),
    path("admin/", admin.site.urls),
    path("api/auth/login", CustomTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/auth/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    
    # Landing wizard endpoints
    path("landing/wizard/makes/", landing_wizard.get_makes, name="wizard_makes"),
    path("landing/wizard/body-types/", landing_wizard.get_body_types, name="wizard_body_types"),
    path("landing/wizard/models/", landing_wizard.get_models, name="wizard_models"),
    path("landing/wizard/years/", landing_wizard.get_years, name="wizard_years"),
]

# Available endpoints:
#
# Cars:
#   GET    /api/v1/cars/                    - List all cars
#   GET    /api/v1/cars/{id}/               - Get car details
#   GET    /api/v1/cars/{id}/similar/       - Get similar cars
#   GET    /api/v1/cars/{id}/price_history/ - Get price history
#   GET    /api/v1/cars/popular/            - Get popular cars
#   GET    /api/v1/cars/featured/           - Get featured cars
#   GET    /api/v1/cars/recent/             - Get recent cars
#
# Brands:
#   GET    /api/v1/brands/                  - List all brands
#   GET    /api/v1/brands/{slug}/           - Get brand details
#   GET    /api/v1/brands/{slug}/models/    - Get brand models
#   GET    /api/v1/brands/{slug}/cars/      - Get brand cars
#   GET    /api/v1/brands/popular/          - Get popular brands
#
# Search:
#   GET    /api/v1/search/search/           - Search cars
#   POST   /api/v1/search/search/           - Advanced search
#   GET    /api/v1/search/autocomplete/     - Search autocomplete
#   GET    /api/v1/search/filters/          - Get available filters
#
# Statistics:
#   GET    /api/v1/stats/market_overview/   - Market overview
#   GET    /api/v1/stats/top_brands/        - Top brands statistics
#   GET    /api/v1/stats/price_distribution/ - Price distribution
#   GET    /api/v1/stats/regional_stats/    - Regional statistics
#   GET    /api/v1/stats/trends/            - Market trends
