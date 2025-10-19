"""
Brand-related API views.

This module contains ViewSets for brand listing and detail operations
with optimized queries for performance.
"""

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Count, Q
from django.core.cache import cache
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page

from apps.cars.models import Brand, CarModel, Car
from apps.api.serializers import (
    BrandSerializer,
    BrandDetailSerializer,
    CarModelSerializer,
    CarListSerializer
)
from apps.api.pagination import StandardResultsSetPagination


class BrandViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for brand listing and details.

    Provides read-only endpoints for:
    - list: Get all brands with car counts
    - retrieve: Get detailed brand information with statistics
    - models: Get all models for a specific brand
    - cars: Get all cars for a specific brand
    - popular: Get most popular brands by car count
    """

    pagination_class = StandardResultsSetPagination
    lookup_field = 'slug'

    def get_queryset(self):
        """
        Get brands with active cars only.

        Annotates with car counts for efficient filtering
        and sorting operations.
        """
        queryset = Brand.objects.filter(is_deleted=False)

        if self.action in ['list', 'popular']:
            queryset = queryset.annotate(
                active_cars_count=Count(
                    'cars',
                    filter=Q(cars__is_available=True)
                )
            ).filter(active_cars_count__gt=0)

        return queryset.order_by('name')

    def get_serializer_class(self):
        """Return appropriate serializer based on action."""
        if self.action == 'retrieve':
            return BrandDetailSerializer
        return BrandSerializer

    @method_decorator(cache_page(60 * 15))
    def list(self, request, *args, **kwargs):
        """
        List all brands with car counts.

        Heavily cached as brand data changes infrequently.
        Cache expires after 15 minutes.
        """
        return super().list(request, *args, **kwargs)

    @method_decorator(cache_page(60 * 10))
    def retrieve(self, request, *args, **kwargs):
        """
        Get detailed brand information including models and statistics.

        Cache expires after 10 minutes.
        """
        return super().retrieve(request, *args, **kwargs)

    @action(detail=True, methods=['get'])
    def models(self, request, slug=None):
        """
        Get all car models for a specific brand.

        Returns models with active car counts and price ranges.
        Results are paginated if requested.
        """
        brand = self.get_object()

        models = brand.car_models.filter(is_deleted=False).annotate(
            active_cars_count=Count(
                'cars',
                filter=Q(cars__is_available=True)
            )
        ).filter(active_cars_count__gt=0).order_by('name')

        page = self.paginate_queryset(models)
        if page is not None:
            serializer = CarModelSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = CarModelSerializer(models, many=True)
        return Response({
            'brand': brand.name,
            'total_models': models.count(),
            'models': serializer.data
        })

    @action(detail=True, methods=['get'])
    def cars(self, request, slug=None):
        """
        Get all cars for a specific brand with filtering options.

        Supports additional filters:
        - model: Filter by specific model slug
        - year: Filter by manufacturing year

        Results are paginated and ordered by posting date.
        """
        brand = self.get_object()

        cars = Car.objects.filter(
            brand=brand,
            is_available=True
        ).select_related(
            'brand',
            'model',
            'platform'
        ).prefetch_related('car_images')

        model_slug = request.query_params.get('model')
        if model_slug:
            cars = cars.filter(model__slug=model_slug)

        year = request.query_params.get('year')
        if year:
            cars = cars.filter(year=year)

        cars = cars.order_by('-posted_at')

        page = self.paginate_queryset(cars)
        if page is not None:
            serializer = CarListSerializer(
                page,
                many=True,
                context={'request': request}
            )
            return self.get_paginated_response(serializer.data)

        serializer = CarListSerializer(
            cars,
            many=True,
            context={'request': request}
        )
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    @method_decorator(cache_page(60 * 15))
    def popular(self, request):
        """
        Get most popular brands based on active car count.

        Returns top 20 brands ordered by number of available listings.
        Cache expires after 15 minutes.
        """
        popular_brands = self.get_queryset().order_by(
            '-active_cars_count'
        )[:20]

        serializer = self.get_serializer(popular_brands, many=True)

        return Response({
            'count': len(popular_brands),
            'results': serializer.data
        })