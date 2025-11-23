from datetime import datetime, timedelta
from statistics import mean, median
from typing import List, Optional

from rest_framework import serializers

from apps.cars.models import Car


class RangeStatsSerializer(serializers.Serializer):
    min = serializers.IntegerField()
    middle = serializers.IntegerField()
    max = serializers.IntegerField()

class Past3MonthsStatsSerializer(serializers.Serializer):
    total_listings = serializers.IntegerField()
    average_price = serializers.FloatField()
    price_range = RangeStatsSerializer()
    mileage_range = RangeStatsSerializer()



class CarLandingResponseSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField()
    title = serializers.CharField()
    images = serializers.SerializerMethodField()
    location = serializers.CharField(allow_null=True)
    body_condition = serializers.CharField(source='condition', allow_null=True)
    body_type = serializers.CharField(source='body_type.name', allow_null=True)
    car_license = serializers.CharField(default=None)
    car_make = serializers.CharField(source='brand.name', allow_null=True)
    category = serializers.CharField(default=None)
    city = serializers.CharField(allow_null=True, source="location")
    condition = serializers.CharField( allow_null=True)
    engine_size_cc = serializers.SerializerMethodField()
    exterior_color = serializers.CharField(source='color', allow_null=True)
    fuel = serializers.CharField(source='fuel_type', allow_null=True)
    insurance = serializers.CharField(default=None)
    interior_color = serializers.CharField(default=None)
    kilometers = serializers.SerializerMethodField()
    model = serializers.CharField(source='model.name', allow_null=True)
    neighborhood = serializers.CharField(source='location', allow_null=True)
    number_of_seats = serializers.IntegerField(allow_null=True)
    paint = serializers.CharField(default=None)
    posted_at = serializers.DateTimeField()
    price = serializers.SerializerMethodField()
    technology_options = serializers.CharField(default=None)
    transmission = serializers.CharField(allow_null=True)
    trim = serializers.CharField(default=None)
    url = serializers.URLField(source='listing_url')
    year = serializers.IntegerField()
    platform = serializers.CharField(source='platform.name', allow_null=True)
    is_best_deal = serializers.BooleanField()

    class Meta:
        model = Car
        fields = [
            'id', 'title', 'images', 'location',
            'body_condition', 'body_type', 'car_license', 'car_make', 'category', 'city',
            'condition', 'engine_size_cc', 'exterior_color', 'fuel', 'insurance',
            'interior_color', 'kilometers', 'model', 'neighborhood', 'number_of_seats',
            'paint', 'posted_at', 'price', 'technology_options', 'transmission',
            'trim', 'url', 'year', 'platform', 'is_best_deal'
        ]

    def get_engine_size_cc(self, obj):
        return int(obj.engine_size * 1000) if obj.engine_size else None

    def get_kilometers(self, obj):
        return {
            "min": obj.mileage or 0,
            "max": obj.mileage or 0
        }

    def get_price(self, obj):
        return {
            "amount": float(obj.price) if obj.price else 0,
            "currency": obj.currency or ""
        }

    def get_images(self, obj):
        """Get images from car_images relationship or fallback to empty list."""
        # Try to get images from CarImage relationship
        car_images = obj.car_images.all()
        if car_images:
            return [img.image_url for img in car_images if img.image_url]
        
        # If no CarImage records, return empty list (frontend will use fallback icon)
        return []


class SearchAnalysisRequestSerializer(serializers.Serializer):
    role = serializers.CharField()
    country = serializers.CharField(required=False)
    car_makes = serializers.ListField(child=serializers.CharField())
    models = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)
    trim = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)
    body_types = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)
    year = serializers.ListField(child=serializers.IntegerField(), required=False, allow_null=True)
    year_buckets = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)
    platforms = serializers.ListField(child=serializers.CharField())
    body_condition = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)
    paint = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)
    category = serializers.CharField(required=False, allow_null=True)
    city = serializers.CharField( required=False, allow_null=True)
    neighborhood = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)
    condition = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)
    exterior_color = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)
    interior_color = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)
    fuel = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)
    exterior_options = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)
    interior_options = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)
    technology_options = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)
    kilometers_min = serializers.IntegerField(required=False, allow_null=True)
    kilometers_max = serializers.IntegerField(required=False, allow_null=True)
    number_of_seats = serializers.IntegerField(required=False, allow_null=True)
    transmission = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)

class SearchAnalysisResponseSerializer(serializers.Serializer):
    role = serializers.CharField()
    country = serializers.CharField(required=False)
    car_make = serializers.ListField(child=serializers.CharField())
    model = serializers.ListField(child=serializers.CharField(), required=False)
    trim = serializers.ListField(child=serializers.CharField(), required=False)
    body_type = serializers.ListField(child=serializers.CharField(), required=False)
    year = serializers.ListField(child=serializers.IntegerField(), required=False)
    year_buckets = serializers.ListField(child=serializers.CharField(), required=False)
    platforms = serializers.ListField(child=serializers.CharField())
    body_condition = serializers.ListField(child=serializers.CharField(), required=False)
    paint = serializers.ListField(child=serializers.CharField(), required=False)
    category = serializers.ListField(child=serializers.CharField(), required=False)
    city = serializers.ListField(child=serializers.CharField(), required=False)
    neighborhood = serializers.ListField(child=serializers.CharField(), required=False)
    condition = serializers.ListField(child=serializers.CharField(), required=False)
    exterior_color = serializers.ListField(child=serializers.CharField(), required=False)
    interior_color = serializers.ListField(child=serializers.CharField(), required=False)
    fuel = serializers.ListField(child=serializers.CharField(), required=False)
    exterior_options = serializers.ListField(child=serializers.CharField(), required=False)
    interior_options = serializers.ListField(child=serializers.CharField(), required=False)
    technology_options = serializers.ListField(child=serializers.CharField(), required=False)
    kilometers_min = serializers.IntegerField(required=False)
    kilometers_max = serializers.IntegerField(required=False)
    number_of_seats = serializers.IntegerField(required=False)
    transmission = serializers.ListField(child=serializers.CharField(), required=False)

    # Calculated stats
    past_3_months_stats = Past3MonthsStatsSerializer()
    total_active_ads = serializers.IntegerField()
    cars = CarLandingResponseSerializer(many=True)



