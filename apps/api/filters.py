"""
Django Filter classes for API endpoints.

This module provides advanced filtering capabilities for car listings
using django-filter package.
"""

import django_filters
from django.db.models import Q
from apps.cars.models import Car, Brand, CarModel


class CarFilter(django_filters.FilterSet):
    """
    Advanced filter for Car model with multiple filter options.
    """

    # Text search
    search = django_filters.CharFilter(method='filter_search', label='Search')

    # Brand and model filters
    brand = django_filters.CharFilter(field_name='brand__slug', lookup_expr='iexact')
    brand_name = django_filters.CharFilter(field_name='brand__name', lookup_expr='icontains')
    model = django_filters.CharFilter(field_name='model__slug', lookup_expr='iexact')
    model_name = django_filters.CharFilter(field_name='model__name', lookup_expr='icontains')

    # Price filters
    price_min = django_filters.NumberFilter(field_name='price', lookup_expr='gte')
    price_max = django_filters.NumberFilter(field_name='price', lookup_expr='lte')
    price_range = django_filters.RangeFilter(field_name='price')

    # Year filters
    year_min = django_filters.NumberFilter(field_name='year', lookup_expr='gte')
    year_max = django_filters.NumberFilter(field_name='year', lookup_expr='lte')
    year_range = django_filters.RangeFilter(field_name='year')
    year = django_filters.NumberFilter(field_name='year')

    # Mileage filters
    mileage_min = django_filters.NumberFilter(field_name='mileage', lookup_expr='gte')
    mileage_max = django_filters.NumberFilter(field_name='mileage', lookup_expr='lte')
    mileage_range = django_filters.RangeFilter(field_name='mileage')

    # Categorical filters
    fuel_type = django_filters.CharFilter(field_name='fuel_type', lookup_expr='iexact')
    transmission = django_filters.CharFilter(field_name='transmission', lookup_expr='iexact')
    condition = django_filters.CharFilter(field_name='condition', lookup_expr='iexact')
    body_type = django_filters.CharFilter(method='filter_body_type')
    color = django_filters.CharFilter(field_name='color', lookup_expr='iexact')

    # Location filters
    location = django_filters.CharFilter(field_name='location', lookup_expr='icontains')
    city = django_filters.CharFilter(field_name='city', lookup_expr='iexact')

    # Platform filter
    platform = django_filters.CharFilter(field_name='platform__name', lookup_expr='iexact')

    # Status filters
    is_available = django_filters.BooleanFilter(field_name='is_available')
    is_featured = django_filters.BooleanFilter(field_name='is_featured')

    # Date filters
    posted_at = django_filters.DateFilter(field_name='posted_at')
    posted_at_after = django_filters.DateFilter(field_name='posted_at', lookup_expr='gte')
    posted_at_before = django_filters.DateFilter(field_name='posted_at', lookup_expr='lte')

    # Ordering
    ordering = django_filters.OrderingFilter(
        fields=(
            ('price', 'price'),
            ('year', 'year'),
            ('mileage', 'mileage'),
            ('posted_at', 'posted_at'),
            ('view_count', 'view_count'),
        ),
        field_labels={
            'price': 'Price',
            '-price': 'Price (descending)',
            'year': 'Year',
            '-year': 'Year (descending)',
            'mileage': 'Mileage',
            '-mileage': 'Mileage (descending)',
            'posted_at': 'Posted Date',
            '-posted_at': 'Posted Date (descending)',
            'view_count': 'Popularity',
            '-view_count': 'Popularity (descending)',
        }
    )

    class Meta:
        model = Car
        fields = {
            'price': ['exact', 'gte', 'lte'],
            'year': ['exact', 'gte', 'lte'],
            'mileage': ['exact', 'gte', 'lte'],
            'fuel_type': ['exact'],
            'transmission': ['exact'],
            'condition': ['exact'],
            'body_type': ['exact'],
            'color': ['exact'],
        }

    def filter_body_type(self, queryset, name, value):
        """
        Custom filter for body type to handle 'other' category correctly.
        'other' should include both explicit 'other' and NULL values.
        """
        if value.lower() == 'other':
            return queryset.filter(Q(body_type__name__iexact='other') | Q(body_type__isnull=True))
        return queryset.filter(body_type__name__iexact=value)

    def filter_search(self, queryset, name, value):
        """
        Custom search filter that searches across multiple fields.
        """
        if not value:
            return queryset

        return queryset.filter(
            Q(title__icontains=value) |
            Q(description__icontains=value) |
            Q(brand__name__icontains=value) |
            Q(model__name__icontains=value) |
            Q(location__icontains=value) |
            Q(city__icontains=value)
        )


class BrandFilter(django_filters.FilterSet):
    """
    Filter for Brand model.
    """

    search = django_filters.CharFilter(field_name='name', lookup_expr='icontains')
    country = django_filters.CharFilter(field_name='country_of_origin', lookup_expr='iexact')

    class Meta:
        model = Brand
        fields = ['name', 'country_of_origin']