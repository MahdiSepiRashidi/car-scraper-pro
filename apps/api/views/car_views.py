"""
Car-related API views.

This module contains ViewSets for car listing and detail operations
with optimized queries and caching.
"""

import logging
from decimal import Decimal

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Prefetch, Q, F
from django.core.cache import cache
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django.views.decorators.vary import vary_on_headers

from apps.cars.models import Car, CarImage
from apps.api.serializers import (
    CarListSerializer,
    CarDetailSerializer,
    CarSearchSerializer
)
from apps.api.filters import CarFilter
from apps.api.pagination import StandardResultsSetPagination

logger = logging.getLogger(__name__)


class CarViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for car listings and details.

    Provides read-only endpoints for:
    - list: Get paginated list of cars
    - retrieve: Get detailed information about a specific car
    - similar: Get similar cars based on brand and model
    - popular: Get popular cars based on views
    - featured: Get featured cars with high quality data

    All endpoints use query optimization and caching for performance.
    """

    filterset_class = CarFilter
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        """
        Build optimized queryset with selective prefetching based on action.

        Returns only available cars with appropriate related data loaded
        to minimize database queries.
        """
        queryset = Car.objects.filter(is_available=True)

        if self.action == 'list':
            queryset = queryset.select_related(
                'brand',
                'model',
                'platform'
            ).prefetch_related(
                Prefetch(
                    'car_images',
                    queryset=CarImage.objects.filter(is_primary=True).order_by('display_order')
                )
            )
        elif self.action == 'retrieve':
            queryset = queryset.select_related(
                'brand',
                'model',
                'platform'
            ).prefetch_related(
                'car_images',
                'features'
            )
        else:
            queryset = queryset.select_related('brand', 'model')

        return queryset

    def get_serializer_class(self):
        """Return appropriate serializer based on current action."""
        if self.action == 'retrieve':
            return CarDetailSerializer
        elif self.action == 'search':
            return CarSearchSerializer
        return CarListSerializer

    def get_serializer_context(self):
        """Add request context to serializers for URL generation."""
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    @method_decorator(cache_page(60 * 5))
    @method_decorator(vary_on_headers('Accept-Language'))
    def list(self, request, *args, **kwargs):
        """
        List all available cars with filtering and pagination.

        Results are cached for 5 minutes to reduce database load.
        Cache varies by language header if i18n is enabled.
        """
        return super().list(request, *args, **kwargs)

    def retrieve(self, request, *args, **kwargs):
        """
        Get detailed information for a specific car.

        Also tracks view count for analytics purposes.
        """
        instance = self.get_object()
        self._track_car_view(instance)

        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    def _track_car_view(self, car):
        """
        Increment view count for analytics tracking.

        Uses F() expression to avoid race conditions.
        Failures are logged but don't block the response.
        """
        try:
            Car.objects.filter(id=car.id).update(
                view_count=F('view_count') + 1
            )
        except Exception as e:
            logger.error(f"Failed to track view for car {car.id}: {str(e)}")

    @action(detail=True, methods=['get'])
    def similar(self, request, pk=None):
        """
        Find similar cars based on brand, model, and specifications.

        Returns up to 10 similar cars prioritizing:
        1. Same model
        2. Similar price (±30%)
        3. Similar year (±2 years)
        """
        car = self.get_object()

        similar_cars = Car.objects.filter(
            is_available=True,
            brand=car.brand
        ).exclude(id=car.id)

        if car.model:
            similar_cars = similar_cars.filter(
                Q(model=car.model) | Q(brand=car.brand)
            )

        if car.price:
            price_margin = car.price * Decimal('0.3')
            similar_cars = similar_cars.filter(
                price__gte=car.price - price_margin,
                price__lte=car.price + price_margin
            )

        if car.year:
            similar_cars = similar_cars.filter(
                year__gte=car.year - 2,
                year__lte=car.year + 2
            )

        similar_cars = similar_cars.select_related(
            'brand', 'model'
        ).prefetch_related(
            Prefetch(
                'car_images',
                queryset=CarImage.objects.filter(is_primary=True)
            )
        ).order_by('-posted_at')[:10]

        serializer = CarListSerializer(
            similar_cars,
            many=True,
            context=self.get_serializer_context()
        )

        return Response({
            'count': len(similar_cars),
            'results': serializer.data
        })

    @action(detail=False, methods=['get'])
    @method_decorator(cache_page(60 * 10))
    def popular(self, request):
        """
        Get popular cars based on view count and recency.

        Returns top 20 cars from the last 30 days.
        Results are cached for 10 minutes.
        """
        thirty_days_ago = timezone.now() - timezone.timedelta(days=30)

        popular_cars = self.get_queryset().filter(
            posted_at__gte=thirty_days_ago.date()
        ).order_by('-view_count', '-posted_at')[:20]

        serializer = self.get_serializer(popular_cars, many=True)

        return Response({
            'count': len(popular_cars),
            'results': serializer.data
        })

    @action(detail=False, methods=['get'])
    @method_decorator(cache_page(60 * 10))
    def featured(self, request):
        """
        Get featured cars with high quality data and images.

        Returns top 20 featured cars based on quality score.
        Results are cached for 10 minutes.
        """
        featured_cars = self.get_queryset().filter(
            is_featured=True,
            data_quality_score__gte=70
        ).order_by('-data_quality_score', '-posted_at')[:20]

        serializer = self.get_serializer(featured_cars, many=True)

        return Response({
            'count': len(featured_cars),
            'results': serializer.data
        })