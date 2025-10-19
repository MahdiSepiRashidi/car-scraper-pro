"""
Common views and error handlers for the carscraperpro project.

This module provides reusable views, mixins, and error handlers that can be
used across the application. It includes custom error pages, health checks,
and common view functionality.

Views:
    - Error handlers (404, 500, etc.)
    - Health check views
    - Base view classes and mixins
"""

import logging
from typing import Dict, Any
from django.http import JsonResponse, HttpResponse, Http404
from django.shortcuts import render
from django.views.generic import View
from django.views.decorators.http import require_http_methods
from django.views.decorators.cache import never_cache
from django.conf import settings
from django.utils import timezone
from django.core.exceptions import ValidationError, PermissionDenied
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .exceptions import CarScraperProException

logger = logging.getLogger(__name__)


# =============================================================================
# ERROR HANDLERS
# =============================================================================

def custom_404_view(request, exception=None):
    """
    Custom 404 error handler.

    Returns JSON response for API requests and HTML for web requests.
    This provides consistent error responses across different request types.

    Args:
        request: The HTTP request object
        exception: The exception that caused the 404

    Returns:
        JsonResponse or HttpResponse: Appropriate error response
    """
    # Log the 404 error for debugging
    logger.warning(f"404 error for URL: {request.get_full_path()}")

    # Determine if this is an API request
    if request.path.startswith('/api/') or 'application/json' in request.headers.get('Accept', ''):
        return JsonResponse(
            {
                'error': 'Not Found',
                'message': 'The requested resource was not found.',
                'status_code': 404,
                'path': request.get_full_path(),
                'timestamp': timezone.now().isoformat()
            },
            status=404
        )

    # Return HTML error page for web requests
    return render(
        request,
        '404.html',
        {
            'request_path': request.get_full_path(),
            'timestamp': timezone.now()
        },
        status=404
    )


def custom_500_view(request):
    """
    Custom 500 error handler.

    Returns JSON response for API requests and HTML for web requests.
    This provides consistent error handling for internal server errors.

    Args:
        request: The HTTP request object

    Returns:
        JsonResponse or HttpResponse: Appropriate error response
    """
    # Log the 500 error
    logger.error(f"500 error for URL: {request.get_full_path()}")

    # Determine if this is an API request
    if request.path.startswith('/api/') or 'application/json' in request.headers.get('Accept', ''):
        return JsonResponse(
            {
                'error': 'Internal Server Error',
                'message': 'An unexpected error occurred. Please try again later.',
                'status_code': 500,
                'timestamp': timezone.now().isoformat()
            },
            status=500
        )

    # Return HTML error page for web requests
    return render(
        request,
        '500.html',
        {
            'timestamp': timezone.now()
        },
        status=500
    )


def custom_403_view(request, exception=None):
    """
    Custom 403 error handler for permission denied errors.

    Args:
        request: The HTTP request object
        exception: The exception that caused the 403

    Returns:
        JsonResponse or HttpResponse: Appropriate error response
    """
    logger.warning(f"403 error for URL: {request.get_full_path()}")

    if request.path.startswith('/api/') or 'application/json' in request.headers.get('Accept', ''):
        return JsonResponse(
            {
                'error': 'Forbidden',
                'message': 'You do not have permission to access this resource.',
                'status_code': 403,
                'path': request.get_full_path(),
                'timestamp': timezone.now().isoformat()
            },
            status=403
        )

    return render(
        request,
        '403.html',
        {
            'request_path': request.get_full_path(),
            'timestamp': timezone.now()
        },
        status=403
    )


# =============================================================================
# HEALTH CHECK VIEWS
# =============================================================================

@api_view(['GET'])
@permission_classes([AllowAny])
@never_cache
def health_check_view(request):
    """
    Basic health check endpoint for monitoring services.

    This endpoint provides information about the application's health status,
    including database connectivity, cache status, and basic metrics.

    Returns:
        Response: JSON response with health status information
    """
    health_data = {
        'status': 'healthy',
        'service': 'carscraperpro',
        'version': getattr(settings, 'APP_VERSION', '1.0.0'),
        'timestamp': timezone.now().isoformat(),
        'environment': getattr(settings, 'ENVIRONMENT', 'development'),
        'debug_mode': settings.DEBUG
    }

    # Check database connectivity
    try:
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        health_data['database'] = 'connected'
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        health_data['database'] = 'disconnected'
        health_data['status'] = 'unhealthy'

    # Check cache connectivity
    try:
        from django.core.cache import cache
        cache.set('health_check', 'test', 30)
        if cache.get('health_check') == 'test':
            health_data['cache'] = 'connected'
        else:
            health_data['cache'] = 'disconnected'
    except Exception as e:
        logger.error(f"Cache health check failed: {e}")
        health_data['cache'] = 'disconnected'
        health_data['status'] = 'degraded'

    # Add Celery status if available
    try:
        from celery import current_app
        inspect = current_app.control.inspect()
        active_workers = inspect.active()
        if active_workers:
            health_data['celery'] = 'connected'
            health_data['active_workers'] = len(active_workers)
        else:
            health_data['celery'] = 'no_workers'
            health_data['status'] = 'degraded'
    except Exception as e:
        logger.warning(f"Celery health check failed: {e}")
        health_data['celery'] = 'unavailable'

    # Determine HTTP status based on overall health
    http_status = 200 if health_data['status'] == 'healthy' else 503

    return Response(health_data, status=http_status)


@api_view(['GET'])
@permission_classes([AllowAny])
@never_cache
def detailed_health_check_view(request):
    """
    Detailed health check endpoint with comprehensive system information.

    This endpoint provides detailed information about system components,
    performance metrics, and operational status.

    Returns:
        Response: JSON response with detailed health information
    """
    from django.db import connection
    from django.core.cache import cache
    import psutil
    import os

    health_data = {
        'status': 'healthy',
        'service': 'carscraperpro',
        'timestamp': timezone.now().isoformat(),
        'components': {},
        'metrics': {},
        'system': {}
    }

    # Database health and metrics
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT version()")
            db_version = cursor.fetchone()[0] if cursor.rowcount > 0 else 'unknown'

        health_data['components']['database'] = {
            'status': 'healthy',
            'version': db_version,
            'connection_queries': len(connection.queries)
        }
    except Exception as e:
        logger.error(f"Database detailed health check failed: {e}")
        health_data['components']['database'] = {
            'status': 'unhealthy',
            'error': str(e)
        }
        health_data['status'] = 'unhealthy'

    # Cache health and metrics
    try:
        cache_start_time = timezone.now()
        cache.set('detailed_health_check', 'test', 30)
        cache_value = cache.get('detailed_health_check')
        cache_response_time = (timezone.now() - cache_start_time).total_seconds() * 1000

        health_data['components']['cache'] = {
            'status': 'healthy' if cache_value == 'test' else 'unhealthy',
            'response_time_ms': round(cache_response_time, 2)
        }
    except Exception as e:
        logger.error(f"Cache detailed health check failed: {e}")
        health_data['components']['cache'] = {
            'status': 'unhealthy',
            'error': str(e)
        }
        health_data['status'] = 'degraded'

    # System metrics
    try:
        health_data['system'] = {
            'cpu_percent': psutil.cpu_percent(interval=1),
            'memory_percent': psutil.virtual_memory().percent,
            'disk_percent': psutil.disk_usage('/').percent,
            'process_id': os.getpid(),
            'python_version': f"{psutil.PYTHON_VERSION}"
        }
    except Exception as e:
        logger.warning(f"System metrics collection failed: {e}")
        health_data['system'] = {'error': str(e)}

    # Application metrics (if available)
    try:
        from apps.cars.models import Car
        from apps.scrapers.models import ScrapingJob

        health_data['metrics'] = {
            'total_cars': Car.objects.count(),
            'cars_today': Car.objects.filter(
                created_at__date=timezone.now().date()
            ).count(),
            'recent_jobs': ScrapingJob.objects.filter(
                created_at__gte=timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
            ).count()
        }
    except Exception as e:
        logger.warning(f"Application metrics collection failed: {e}")
        health_data['metrics'] = {'error': str(e)}

    # Determine HTTP status
    http_status = 200 if health_data['status'] == 'healthy' else 503

    return Response(health_data, status=http_status)


# =============================================================================
# BASE VIEW CLASSES
# =============================================================================

class BaseAPIView(View):
    """
    Base view class with common functionality for API views.

    This class provides common error handling, logging, and utility methods
    that can be used by other API views in the application.
    """

    def dispatch(self, request, *args, **kwargs):
        """Override dispatch to add common error handling."""
        try:
            return super().dispatch(request, *args, **kwargs)
        except CarScraperProException as e:
            logger.warning(f"Application error in {self.__class__.__name__}: {e}")
            return self.handle_application_error(e)
        except ValidationError as e:
            logger.warning(f"Validation error in {self.__class__.__name__}: {e}")
            return self.handle_validation_error(e)
        except PermissionDenied as e:
            logger.warning(f"Permission denied in {self.__class__.__name__}: {e}")
            return self.handle_permission_error(e)
        except Exception as e:
            logger.error(f"Unexpected error in {self.__class__.__name__}: {e}", exc_info=True)
            return self.handle_unexpected_error(e)

    def handle_application_error(self, error: CarScraperProException) -> JsonResponse:
        """Handle custom application errors."""
        return JsonResponse(
            {
                'error': error.error_code,
                'message': error.message,
                'details': error.details,
                'timestamp': timezone.now().isoformat()
            },
            status=400
        )

    def handle_validation_error(self, error: ValidationError) -> JsonResponse:
        """Handle Django validation errors."""
        return JsonResponse(
            {
                'error': 'VALIDATION_ERROR',
                'message': str(error),
                'timestamp': timezone.now().isoformat()
            },
            status=400
        )

    def handle_permission_error(self, error: PermissionDenied) -> JsonResponse:
        """Handle permission denied errors."""
        return JsonResponse(
            {
                'error': 'PERMISSION_DENIED',
                'message': 'You do not have permission to perform this action.',
                'timestamp': timezone.now().isoformat()
            },
            status=403
        )

    def handle_unexpected_error(self, error: Exception) -> JsonResponse:
        """Handle unexpected errors."""
        if settings.DEBUG:
            error_message = str(error)
        else:
            error_message = 'An unexpected error occurred. Please try again later.'

        return JsonResponse(
            {
                'error': 'INTERNAL_SERVER_ERROR',
                'message': error_message,
                'timestamp': timezone.now().isoformat()
            },
            status=500
        )


# =============================================================================
# UTILITY VIEWS
# =============================================================================

@require_http_methods(["GET"])
def robots_txt_view(request):
    """
    Serve robots.txt file for web crawlers.

    This view provides a dynamic robots.txt file that can be configured
    based on the environment (development vs production).
    """
    lines = [
        "User-agent: *",
    ]

    if settings.DEBUG:
        # In development, disallow all crawling
        lines.append("Disallow: /")
    else:
        # In production, allow crawling but exclude sensitive areas
        lines.extend([
            "Disallow: /admin/",
            "Disallow: /api/",
            "Allow: /api/docs/",
            "Sitemap: https://example.com/sitemap.xml"  # Update with actual domain
        ])

    return HttpResponse("\n".join(lines), content_type="text/plain")


@api_view(['GET'])
@permission_classes([AllowAny])
def api_info_view(request):
    """
    Provide basic API information and available endpoints.

    This endpoint gives developers information about the API,
    including version, available endpoints, and documentation links.
    """
    from django.urls import reverse

    api_info = {
        'service': 'CarScraperPro API',
        'version': '1.0.0',
        'description': 'Comprehensive car listing API with data from multiple platforms',
        'documentation': {
            'swagger': request.build_absolute_uri(reverse('swagger-ui')),
            'redoc': request.build_absolute_uri(reverse('redoc')),
            'schema': request.build_absolute_uri(reverse('schema'))
        },
        'endpoints': {
            'health': request.build_absolute_uri(reverse('health_check')),
            'cars': request.build_absolute_uri('/api/v1/cars/'),
            'brands': request.build_absolute_uri('/api/v1/brands/'),
            'search': request.build_absolute_uri('/api/v1/cars/search/')
        },
        'support': {
            'email': 'support@carscraperpro.com',
            'documentation': 'https://docs.carscraperpro.com'
        },
        'rate_limits': {
            'authenticated': '1000 requests per hour',
            'anonymous': '100 requests per hour'
        }
    }

    return Response(api_info)