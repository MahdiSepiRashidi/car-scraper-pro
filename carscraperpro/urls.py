"""
URL configuration for carscraperpro project.

This module defines the main URL routing for the entire application.
It includes routing for API endpoints, admin interface, static files,
and development tools.

URL patterns:
    /admin/ - Django admin interface
    /api/v1/ - Main API endpoints (cars, search, etc.)
    /api/scraper/ - Scraping management endpoints
    /api/docs/ - API documentation (Swagger/OpenAPI)
    /media/ - Media files (car images, etc.)
    /static/ - Static files (CSS, JS, etc.)
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import (SpectacularAPIView, SpectacularRedocView,
                                   SpectacularSwaggerView)

from apps.common.auth_views import EmailRegisterView
from .auth import register, login


def api_health_check(request):
    """Simple health check endpoint for monitoring."""
    return JsonResponse(
        {"status": "healthy", "service": "carscraperpro", "version": "1.0.0"}
    )


# Main URL patterns
urlpatterns = [
    # Admin interface
    path("admin/", admin.site.urls),
    # Health check endpoint
    path("health/", api_health_check, name="health_check"),
    # API documentation endpoints
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/", include("apps.api.urls")),
    path("api/v1/", include("apps.wizard.urls")),
    path("api/auth/register", register),
    path("api/auth/login", login),
]

# Serve media files during development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

    # Add debug toolbar for development
    if "debug_toolbar" in settings.INSTALLED_APPS:
        import debug_toolbar

        urlpatterns = [
            path("__debug__/", include(debug_toolbar.urls)),
        ] + urlpatterns

# Custom error handlers (optional)
handler404 = "apps.common.views.custom_404_view"
handler500 = "apps.common.views.custom_500_view"

# Customize admin site
admin.site.site_header = "CarScraperPro Administration"
admin.site.site_title = "CarScraperPro Admin"
admin.site.index_title = "Welcome to CarScraperPro Administration"
