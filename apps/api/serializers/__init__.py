"""
API Serializers package.

This package contains serializers for the REST API endpoints.
All serializers follow Django REST Framework best practices with
optimized field selection and performance considerations.

Serializers:
    CarListSerializer: Optimized for listing views with essential fields
    CarDetailSerializer: Complete car information for detail views
    CarSearchSerializer: Search-specific fields with relevance scoring
    BrandSerializer: Brand information with car counts
    StatsSerializer: Analytics and statistics data
"""

from .car_serializers import (
    CarListSerializer,
    CarDetailSerializer,
    CarSearchSerializer,
    CarImageSerializer,
    PriceHistorySerializer,
)

from .brand_serializers import (
    BrandSerializer,
    BrandDetailSerializer,
    CarModelSerializer,
)

from .search_serializers import (
    SearchRequestSerializer,
    SearchResponseSerializer,
    FacetSerializer,
)

from .stats_serializers import (
    MarketStatsSerializer,
    BrandStatsSerializer,
    PriceDistributionSerializer,
    RegionalStatsSerializer,
)

from .chat_serializers import (
    ChatMessageRequestSerializer,
    ChatMessageResponseSerializer,
    CarResultSerializer,
)

__all__ = [
    # Car serializers
    'CarListSerializer',
    'CarDetailSerializer',
    'CarSearchSerializer',
    'CarImageSerializer',
    'PriceHistorySerializer',

    # Brand serializers
    'BrandSerializer',
    'BrandDetailSerializer',
    'CarModelSerializer',

    # Search serializers
    'SearchRequestSerializer',
    'SearchResponseSerializer',
    'FacetSerializer',

    # Stats serializers
    'MarketStatsSerializer',
    'BrandStatsSerializer',
    'PriceDistributionSerializer',
    'RegionalStatsSerializer',

    # Chat serializers
    'ChatMessageRequestSerializer',
    'ChatMessageResponseSerializer',
    'CarResultSerializer',
]