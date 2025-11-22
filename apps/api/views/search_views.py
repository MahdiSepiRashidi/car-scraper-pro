"""
Search API views with advanced filtering and faceted search.

This module provides comprehensive search functionality with
multiple filters, sorting options, and faceted results for
efficient car discovery.
"""

import time
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Q, Count, Avg, Min, Max, Prefetch
from django.core.cache import cache

from apps.cars.models import Car, CarImage, Brand, CarModel
from apps.api.serializers import (
    SearchRequestSerializer,
    SearchResponseSerializer,
    CarSearchSerializer,
    FacetSerializer
)
from apps.api.pagination import StandardResultsSetPagination


class SearchViewSet(viewsets.ViewSet):
    """
    ViewSet for advanced car search functionality.

    Provides endpoints for:
    - search: Main search with filters and facets
    - autocomplete: Search suggestions for brands and models
    - filters: Get available filter options with counts
    """

    pagination_class = StandardResultsSetPagination

    @action(detail=False, methods=['get', 'post'])
    def search(self, request):
        """
        Advanced search endpoint with multiple filters and sorting.

        Supports both GET and POST methods for complex queries.
        Returns paginated results with facets and search metadata.
        """
        start_time = time.time()

        serializer = SearchRequestSerializer(
            data=request.data if request.method == 'POST' else request.query_params
        )

        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )

        search_params = serializer.validated_data

        queryset = self._build_search_queryset(search_params)
        queryset = self._apply_sorting(queryset, search_params.get('sort_by', 'date_desc'))

        facets = self._generate_facets(queryset, search_params)

        page = search_params.get('page', 1)
        page_size = search_params.get('page_size', 20)
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size

        total_count = queryset.count()
        total_pages = (total_count + page_size - 1) // page_size
        results = queryset[start_idx:end_idx]

        results_serializer = CarSearchSerializer(
            results,
            many=True,
            context={
                'request': request,
                'search_query': search_params.get('query', '')
            }
        )

        search_time_ms = int((time.time() - start_time) * 1000)

        return Response({
            'results': results_serializer.data,
            'total_count': total_count,
            'page': page,
            'page_size': page_size,
            'total_pages': total_pages,
            'has_next': page < total_pages,
            'has_previous': page > 1,
            'query': search_params.get('query', ''),
            'filters_applied': self._get_applied_filters(search_params),
            'sort_by': search_params.get('sort_by', 'date_desc'),
            'facets': facets,
            'search_time_ms': search_time_ms
        })

    def _build_search_queryset(self, params):
        """
        Build optimized queryset based on search parameters.

        Applies all filters including text search, price ranges,
        specifications, and quality filters.
        """
        queryset = Car.objects.filter(is_available=True).select_related(
            'brand',
            'model',
            'platform'
        ).prefetch_related(
            Prefetch(
                'car_images',
                queryset=CarImage.objects.filter(is_primary=True).order_by('display_order')
            )
        )

        query = params.get('query', '').strip()
        if query:
            queryset = queryset.filter(
                Q(title__icontains=query) |
                Q(description__icontains=query) |
                Q(brand__name__icontains=query) |
                Q(model__name__icontains=query)
            )

        brand = params.get('brand')
        if brand:
            queryset = queryset.filter(
                Q(brand__slug=brand) | Q(brand__name__iexact=brand)
            )

        model = params.get('model')
        if model:
            queryset = queryset.filter(
                Q(model__slug=model) | Q(model__name__iexact=model)
            )

        min_price = params.get('min_price')
        if min_price is not None:
            queryset = queryset.filter(price__gte=min_price)

        max_price = params.get('max_price')
        if max_price is not None:
            queryset = queryset.filter(price__lte=max_price)

        min_year = params.get('min_year')
        if min_year:
            queryset = queryset.filter(year__gte=min_year)

        max_year = params.get('max_year')
        if max_year:
            queryset = queryset.filter(year__lte=max_year)

        min_mileage = params.get('min_mileage')
        if min_mileage is not None:
            queryset = queryset.filter(mileage__gte=min_mileage)

        max_mileage = params.get('max_mileage')
        if max_mileage is not None:
            queryset = queryset.filter(mileage__lte=max_mileage)

        fuel_type = params.get('fuel_type')
        if fuel_type:
            queryset = queryset.filter(fuel_type__iexact=fuel_type)

        transmission = params.get('transmission')
        if transmission:
            queryset = queryset.filter(transmission__iexact=transmission)

        condition = params.get('condition')
        if condition:
            queryset = queryset.filter(condition__iexact=condition)

        body_type = params.get('body_type')
        if body_type:
            queryset = queryset.filter(body_type__name__iexact=body_type)

        color = params.get('color')
        if color:
            queryset = queryset.filter(color__iexact=color)

        city = params.get('city')
        if city:
            queryset = queryset.filter(city__iexact=city)

        location_state = params.get('location_state')
        if location_state:
            queryset = queryset.filter(location__iexact=location_state)

        platform = params.get('platform')
        if platform:
            queryset = queryset.filter(platform__name__iexact=platform)

        is_featured = params.get('is_featured')
        if is_featured is not None:
            queryset = queryset.filter(is_featured=is_featured)

        min_quality_score = params.get('min_quality_score')
        if min_quality_score is not None:
            queryset = queryset.filter(data_quality_score__gte=min_quality_score)

        return queryset

    def _apply_sorting(self, queryset, sort_by):
        """
        Apply sorting to queryset based on sort parameter.

        Supports multiple sort options including price, year,
        mileage, date, and popularity.
        """
        sort_mapping = {
            'price_asc': 'price',
            'price_desc': '-price',
            'year_asc': 'year',
            'year_desc': '-year',
            'mileage_asc': 'mileage',
            'mileage_desc': '-mileage',
            'date_asc': 'posted_at',
            'date_desc': '-posted_at',
            'popular': '-view_count',
            'relevance': '-posted_at',
        }

        order_by = sort_mapping.get(sort_by, '-posted_at')
        return queryset.order_by(order_by)

    def _generate_facets(self, queryset, params):
        """
        Generate faceted search results for filter options.

        Returns aggregated counts for brands, fuel types,
        transmissions, and other categorical filters.
        """
        facets = []

        brand_facets = queryset.values('brand__name', 'brand__slug').annotate(
            count=Count('id')
        ).order_by('-count')[:10]

        if brand_facets:
            facets.append({
                'field': 'brand',
                'values': [
                    {
                        'name': item['brand__name'],
                        'slug': item['brand__slug'],
                        'count': item['count']
                    }
                    for item in brand_facets if item['brand__name']
                ]
            })

        fuel_facets = queryset.values('fuel_type').annotate(
            count=Count('id')
        ).order_by('-count')

        if fuel_facets:
            facets.append({
                'field': 'fuel_type',
                'values': [
                    {'value': item['fuel_type'], 'count': item['count']}
                    for item in fuel_facets if item['fuel_type']
                ]
            })

        transmission_facets = queryset.values('transmission').annotate(
            count=Count('id')
        ).order_by('-count')

        if transmission_facets:
            facets.append({
                'field': 'transmission',
                'values': [
                    {'value': item['transmission'], 'count': item['count']}
                    for item in transmission_facets if item['transmission']
                ]
            })

        year_stats = queryset.aggregate(
            min_year=Min('year'),
            max_year=Max('year')
        )

        if year_stats['min_year'] and year_stats['max_year']:
            facets.append({
                'field': 'year_range',
                'values': [{
                    'range': f"{year_stats['min_year']}-{year_stats['max_year']}",
                    'min': year_stats['min_year'],
                    'max': year_stats['max_year']
                }]
            })

        price_stats = queryset.aggregate(
            min_price=Min('price'),
            max_price=Max('price'),
            avg_price=Avg('price')
        )

        if price_stats['min_price'] and price_stats['max_price']:
            facets.append({
                'field': 'price_range',
                'values': [{
                    'min': price_stats['min_price'],
                    'max': price_stats['max_price'],
                    'average': round(price_stats['avg_price'], 2) if price_stats['avg_price'] else None
                }]
            })

        return facets

    def _get_applied_filters(self, params):
        """Extract active filters from search parameters."""
        filters = {}

        filter_fields = [
            'brand', 'model', 'min_price', 'max_price',
            'min_year', 'max_year', 'min_mileage', 'max_mileage',
            'fuel_type', 'transmission', 'condition', 'body_type',
            'color', 'city', 'platform', 'is_featured', 'min_quality_score'
        ]

        for field in filter_fields:
            value = params.get(field)
            if value is not None and value != '':
                filters[field] = value

        return filters

    @action(detail=False, methods=['get'])
    def autocomplete(self, request):
        """
        Provide autocomplete suggestions for search queries.

        Returns matching brands, models, and car titles
        for improved search experience.
        """
        query = request.query_params.get('q', '').strip()

        if not query or len(query) < 2:
            return Response({'suggestions': []})

        suggestions = []

        brands = Brand.objects.filter(
            name__icontains=query,
            is_deleted=False
        ).values_list('name', flat=True)[:5]

        suggestions.extend([
            {'type': 'brand', 'text': brand}
            for brand in brands
        ])

        models = CarModel.objects.filter(
            name__icontains=query,
            is_deleted=False
        ).select_related('brand').values_list('name', 'brand__name')[:5]

        suggestions.extend([
            {'type': 'model', 'text': f"{model[0]} ({model[1]})"}
            for model in models
        ])

        cars = Car.objects.filter(
            title__icontains=query,
            is_available=True
        ).values_list('title', flat=True)[:5]

        suggestions.extend([
            {'type': 'car', 'text': title}
            for title in cars
        ])

        return Response({
            'query': query,
            'suggestions': suggestions[:10]
        })

    @action(detail=False, methods=['get'])
    def filters(self, request):
        """
        Get all available filter options with counts.

        Returns comprehensive filter data for building
        dynamic filter UI components.
        """
        cache_key = 'search_filters_all'
        cached_data = cache.get(cache_key)

        if cached_data:
            return Response(cached_data)

        all_cars = Car.objects.filter(is_available=True)

        filters_data = {
            'brands': self._get_filter_options(all_cars, 'brand__name', 'brand__slug'),
            'fuel_types': self._get_filter_options(all_cars, 'fuel_type'),
            'transmissions': self._get_filter_options(all_cars, 'transmission'),
            'conditions': self._get_filter_options(all_cars, 'condition'),
            'body_types': self._get_filter_options(all_cars, 'body_type__name'),
            'colors': self._get_filter_options(all_cars, 'color'),
            'locations': self._get_filter_options(all_cars, 'city'),
            'platforms': self._get_filter_options(all_cars, 'platform__name'),
            'year_range': all_cars.aggregate(
                min_year=Min('year'),
                max_year=Max('year')
            ),
            'price_range': all_cars.aggregate(
                min_price=Min('price'),
                max_price=Max('price')
            ),
            'mileage_range': all_cars.aggregate(
                min_mileage=Min('mileage'),
                max_mileage=Max('mileage')
            )
        }

        cache.set(cache_key, filters_data, 60 * 30)

        return Response(filters_data)

    def _get_filter_options(self, queryset, field, slug_field=None):
        """
        Helper method to get filter options with counts.

        Returns aggregated options for categorical filters
        with car counts for each option.
        """
        # Values to exclude from filter options
        excluded_values = {'other', 'unknown', 'null', 'none', ''}

        if slug_field:
            options = queryset.values(field, slug_field).annotate(
                count=Count('id')
            ).order_by('-count')

            return [
                {
                    'value': item[field],
                    'slug': item[slug_field],
                    'count': item['count']
                }
                for item in options
                if item[field] and item[field].lower() not in excluded_values
            ]
        else:
            options = queryset.values(field).annotate(
                count=Count('id')
            ).order_by('-count')

            return [
                {
                    'value': item[field],
                    'count': item['count']
                }
                for item in options
                if item[field] and item[field].lower() not in excluded_values
            ]