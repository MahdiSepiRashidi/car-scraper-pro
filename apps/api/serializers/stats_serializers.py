"""
Statistics and analytics serializers for the REST API.

This module contains serializers for market statistics,
trends, and analytics data.
"""

from rest_framework import serializers
from django.utils import timezone


class MarketStatsSerializer(serializers.Serializer):
    """
    Serializer for overall market statistics.
    """
    total_cars = serializers.IntegerField()
    total_brands = serializers.IntegerField()
    total_models = serializers.IntegerField()

    # Price statistics
    average_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    median_price = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    price_range = serializers.DictField()

    # Year statistics
    average_year = serializers.FloatField()
    year_range = serializers.DictField()

    # Mileage statistics
    average_mileage = serializers.FloatField()
    mileage_range = serializers.DictField()

    # Recent activity
    new_listings_today = serializers.IntegerField()
    new_listings_week = serializers.IntegerField()
    new_listings_month = serializers.IntegerField()

    # Platform breakdown
    platform_distribution = serializers.ListField(
        child=serializers.DictField()
    )

    # Condition breakdown
    condition_distribution = serializers.ListField(
        child=serializers.DictField()
    )

    # Timestamp
    generated_at = serializers.DateTimeField(default=timezone.now)


class BrandStatsSerializer(serializers.Serializer):
    """
    Serializer for top brands statistics.
    """
    brand_name = serializers.CharField()
    brand_slug = serializers.CharField()
    total_cars = serializers.IntegerField()
    market_share = serializers.FloatField()
    average_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    price_range = serializers.DictField()
    popular_models = serializers.ListField(
        child=serializers.DictField()
    )


class PriceDistributionSerializer(serializers.Serializer):
    """
    Serializer for price distribution data.
    """
    range_label = serializers.CharField()
    min_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    max_price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        allow_null=True
    )
    count = serializers.IntegerField()
    percentage = serializers.FloatField()
    average_price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False
    )


class RegionalStatsSerializer(serializers.Serializer):
    """
    Serializer for regional market statistics.
    """
    location = serializers.CharField()
    total_cars = serializers.IntegerField()
    percentage = serializers.FloatField()
    average_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    popular_brands = serializers.ListField(
        child=serializers.DictField()
    )
    price_range = serializers.DictField()


class TrendDataSerializer(serializers.Serializer):
    """
    Serializer for trend data over time.
    """
    period = serializers.CharField()
    date = serializers.DateField()
    value = serializers.FloatField()
    count = serializers.IntegerField(required=False)
    change_percentage = serializers.FloatField(required=False)


class MarketTrendsSerializer(serializers.Serializer):
    """
    Serializer for market trends analysis.
    """
    trend_type = serializers.CharField()
    period = serializers.CharField()  # daily, weekly, monthly
    data_points = TrendDataSerializer(many=True)
    summary = serializers.DictField()