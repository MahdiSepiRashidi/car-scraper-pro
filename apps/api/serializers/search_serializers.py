"""
Search-related serializers for the REST API.

This module contains serializers for search requests, responses,
and faceted search functionality.
"""

from rest_framework import serializers
from decimal import Decimal
from django.utils import timezone


class SearchRequestSerializer(serializers.Serializer):
    """
    Serializer for search request parameters with validation.
    """
    # Text search
    query = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=200,
        help_text="Search query text"
    )

    # Filters
    brand = serializers.CharField(required=False, allow_blank=True)
    model = serializers.CharField(required=False, allow_blank=True)

    # Price range
    min_price = serializers.DecimalField(
        required=False,
        max_digits=10,
        decimal_places=2,
        min_value=0,
        help_text="Minimum price"
    )
    max_price = serializers.DecimalField(
        required=False,
        max_digits=10,
        decimal_places=2,
        min_value=0,
        help_text="Maximum price"
    )

    # Year range
    min_year = serializers.IntegerField(
        required=False,
        min_value=1950,
        max_value=2030,
        help_text="Minimum manufacturing year"
    )
    max_year = serializers.IntegerField(
        required=False,
        min_value=1950,
        max_value=2030,
        help_text="Maximum manufacturing year"
    )

    # Mileage range
    min_mileage = serializers.IntegerField(
        required=False,
        min_value=0,
        help_text="Minimum mileage in KM"
    )
    max_mileage = serializers.IntegerField(
        required=False,
        min_value=0,
        help_text="Maximum mileage in KM"
    )

    # Categorical filters
    fuel_type = serializers.CharField(required=False, allow_blank=True)
    transmission = serializers.CharField(required=False, allow_blank=True)
    condition = serializers.CharField(required=False, allow_blank=True)
    body_type = serializers.CharField(required=False, allow_blank=True)
    color = serializers.CharField(required=False, allow_blank=True)

    # Location filters
    location_city = serializers.CharField(required=False, allow_blank=True)
    location_state = serializers.CharField(required=False, allow_blank=True)

    # Platform filter
    platform = serializers.CharField(required=False, allow_blank=True)

    # Status filters
    is_verified = serializers.BooleanField(required=False)
    is_featured = serializers.BooleanField(required=False)

    # Sorting
    sort_by = serializers.ChoiceField(
        required=False,
        choices=[
            'price_asc', 'price_desc',
            'year_asc', 'year_desc',
            'mileage_asc', 'mileage_desc',
            'date_asc', 'date_desc',
            'relevance', 'popular'
        ],
        default='date_desc',
        help_text="Sort order"
    )

    # Pagination
    page = serializers.IntegerField(required=False, min_value=1, default=1)
    page_size = serializers.IntegerField(
        required=False,
        min_value=1,
        max_value=100,
        default=20
    )

    def validate(self, data):
        """Cross-field validation."""
        # Validate price range
        if 'min_price' in data and 'max_price' in data:
            if data['min_price'] > data['max_price']:
                raise serializers.ValidationError(
                    "min_price cannot be greater than max_price"
                )

        # Validate year range
        if 'min_year' in data and 'max_year' in data:
            if data['min_year'] > data['max_year']:
                raise serializers.ValidationError(
                    "min_year cannot be greater than max_year"
                )

        # Validate mileage range
        if 'min_mileage' in data and 'max_mileage' in data:
            if data['min_mileage'] > data['max_mileage']:
                raise serializers.ValidationError(
                    "min_mileage cannot be greater than max_mileage"
                )

        return data


class FacetSerializer(serializers.Serializer):
    """
    Serializer for faceted search results (aggregations).
    """
    field = serializers.CharField()
    values = serializers.ListField(
        child=serializers.DictField()
    )

    def to_representation(self, instance):
        """
        Custom representation for facet data.
        Expected format: {'field': 'brand', 'values': [{'value': 'Toyota', 'count': 150}]}
        """
        return {
            'field': instance.get('field'),
            'values': instance.get('values', [])
        }


class SearchResponseSerializer(serializers.Serializer):
    """
    Serializer for search response with results and metadata.
    """
    results = serializers.ListField(
        help_text="List of car search results"
    )

    # Pagination metadata
    total_count = serializers.IntegerField(
        help_text="Total number of results"
    )
    page = serializers.IntegerField()
    page_size = serializers.IntegerField()
    total_pages = serializers.IntegerField()
    has_next = serializers.BooleanField()
    has_previous = serializers.BooleanField()

    # Search metadata
    query = serializers.CharField(allow_blank=True)
    filters_applied = serializers.DictField()
    sort_by = serializers.CharField()

    # Facets for filtering
    facets = FacetSerializer(many=True, required=False)

    # Search suggestions
    suggestions = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        help_text="Alternative search suggestions"
    )

    # Performance metrics
    search_time_ms = serializers.IntegerField(
        required=False,
        help_text="Search execution time in milliseconds"
    )

    def to_representation(self, instance):
        """Custom representation for search response."""
        representation = super().to_representation(instance)

        # Add additional metadata
        representation['metadata'] = {
            'timestamp': timezone.now().isoformat(),
            'version': 'v1'
        }

        return representation