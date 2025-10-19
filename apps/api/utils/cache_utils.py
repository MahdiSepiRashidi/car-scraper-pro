"""
Caching utilities for API endpoints.

This module provides Redis-based caching utilities for improving
API performance and reducing database load.
"""

import hashlib
import json
from functools import wraps
from django.core.cache import cache
from django.conf import settings
from rest_framework.response import Response


def get_cache_key(prefix, *args, **kwargs):
    """
    Generate a cache key from prefix and arguments.

    Args:
        prefix: Cache key prefix (e.g., 'car_list', 'brand_detail')
        *args: Positional arguments to include in key
        **kwargs: Keyword arguments to include in key

    Returns:
        str: Generated cache key
    """
    # Combine all arguments into a string
    key_parts = [str(prefix)]
    key_parts.extend(str(arg) for arg in args)
    key_parts.extend(f"{k}:{v}" for k, v in sorted(kwargs.items()))

    # Create hash for long keys
    key_string = ':'.join(key_parts)
    if len(key_string) > 200:
        key_hash = hashlib.md5(key_string.encode()).hexdigest()
        return f"{prefix}:{key_hash}"

    return key_string


def cache_response(timeout=300, key_prefix='api'):
    """
    Decorator to cache API responses.

    Args:
        timeout: Cache timeout in seconds (default: 5 minutes)
        key_prefix: Prefix for cache keys

    Usage:
        @cache_response(timeout=600, key_prefix='cars')
        def list(self, request):
            ...
    """

    def decorator(func):
        @wraps(func)
        def wrapper(self, request, *args, **kwargs):
            # Generate cache key from request
            cache_key = get_cache_key(
                key_prefix,
                func.__name__,
                request.path,
                request.GET.urlencode(),
                *args,
                **kwargs
            )

            # Try to get cached response
            cached_data = cache.get(cache_key)
            if cached_data is not None:
                return Response(cached_data)

            # Execute function and cache result
            response = func(self, request, *args, **kwargs)

            if isinstance(response, Response) and response.status_code == 200:
                cache.set(cache_key, response.data, timeout)

            return response

        return wrapper

    return decorator


def invalidate_cache(pattern):
    """
    Invalidate cache entries matching a pattern.

    Args:
        pattern: Cache key pattern to invalidate (e.g., 'cars:*', 'brand:toyota:*')

    Note:
        This requires Redis as the cache backend for pattern matching.
    """
    try:
        from django.core.cache.backends.redis import RedisCache

        if isinstance(cache, RedisCache):
            # Get Redis client
            client = cache._cache.get_client()

            # Find and delete matching keys
            keys = client.keys(f"*{pattern}*")
            if keys:
                client.delete(*keys)
                return len(keys)

        return 0
    except Exception as e:
        # Log error but don't fail
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Cache invalidation failed: {e}")
        return 0


def cache_car_list(timeout=300):
    """
    Specialized cache decorator for car listing endpoints.

    Includes query parameters in cache key for proper filtering.
    """
    return cache_response(timeout=timeout, key_prefix='car_list')


def cache_car_detail(timeout=600):
    """
    Specialized cache decorator for car detail endpoints.

    Longer timeout as individual car details change less frequently.
    """
    return cache_response(timeout=timeout, key_prefix='car_detail')


def cache_stats(timeout=1800):
    """
    Specialized cache decorator for statistics endpoints.

    Very long timeout as stats change slowly.
    """
    return cache_response(timeout=timeout, key_prefix='stats')


class CacheManager:
    """
    Manager class for cache operations.

    Provides methods for managing cache entries related to specific models.
    """

    @staticmethod
    def invalidate_car_caches(car_id=None):
        """
        Invalidate all caches related to cars.

        Args:
            car_id: Optional specific car ID to invalidate
        """
        if car_id:
            patterns = [
                f'car_detail:*:{car_id}:*',
                f'car_list:*',
                f'search:*'
            ]
        else:
            patterns = [
                'car_list:*',
                'car_detail:*',
                'search:*',
                'stats:*'
            ]

        for pattern in patterns:
            invalidate_cache(pattern)

    @staticmethod
    def invalidate_brand_caches(brand_slug=None):
        """
        Invalidate all caches related to brands.

        Args:
            brand_slug: Optional specific brand slug to invalidate
        """
        if brand_slug:
            patterns = [
                f'brand:*:{brand_slug}:*',
                'stats:*'
            ]
        else:
            patterns = [
                'brand:*',
                'stats:*'
            ]

        for pattern in patterns:
            invalidate_cache(pattern)

    @staticmethod
    def invalidate_all():
        """
        Invalidate all API caches.

        Use with caution as this clears all cached data.
        """
        patterns = [
            'car_list:*',
            'car_detail:*',
            'brand:*',
            'search:*',
            'stats:*'
        ]

        for pattern in patterns:
            invalidate_cache(pattern)