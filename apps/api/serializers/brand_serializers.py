"""
Brand and CarModel serializers for the REST API.

This module contains serializers for brand and car model entities,
optimized for different API endpoints with proper query optimization.
"""

from django.db.models import Avg, Count, Max, Min, Q
from django.utils import timezone
from rest_framework import serializers

from apps.cars.models import Brand, Car, CarModel
from apps.common.utils import format_currency


class CarModelSerializer(serializers.ModelSerializer):
    """
    Serializer for car models with aggregated statistics.

    Includes car counts, price ranges, and latest model year
    for each car model.
    """
    cars_count = serializers.SerializerMethodField()
    price_range = serializers.SerializerMethodField()
    latest_year = serializers.SerializerMethodField()

    class Meta:
        model = CarModel
        fields = [
            'id',
            'name',
            'slug',
            'cars_count',
            'price_range',
            'latest_year',
            'is_deleted',
        ]
        read_only_fields = ['id', 'slug']

    def get_cars_count(self, obj):
        """Count available cars for this model."""
        return obj.cars.filter(is_available=True).count()

    def get_price_range(self, obj):
        """Calculate price statistics for available cars."""
        cars = obj.cars.filter(
            is_available=True,
            price__isnull=False,
            price__gt=0
        )

        if not cars.exists():
            return None

        price_stats = cars.aggregate(
            min_price=Min('price'),
            max_price=Max('price'),
            avg_price=Avg('price')
        )

        return {
            'min': price_stats['min_price'],
            'max': price_stats['max_price'],
            'average': round(price_stats['avg_price'], 2) if price_stats['avg_price'] else None,
            'currency': 'OMR'
        }

    def get_latest_year(self, obj):
        """Find the newest model year available."""
        latest_car = obj.cars.filter(
            is_available=True,
            year__isnull=False
        ).order_by('-year').first()

        return latest_car.year if latest_car else None


class BrandSerializer(serializers.ModelSerializer):
    """
    Basic brand serializer for listing views.

    Includes essential brand information with car counts
    and popular models for quick overview.
    """
    cars_count = serializers.SerializerMethodField()
    popular_models = serializers.SerializerMethodField()

    class Meta:
        model = Brand
        fields = [
            'id',
            'name',
            'slug',
            'country_of_origin',
            'logo_url',
            'cars_count',
            'popular_models',
            'is_deleted',
        ]
        read_only_fields = ['id', 'slug']

    def get_cars_count(self, obj):
        """Count available cars for this brand."""
        return obj.cars.filter(is_available=True).count()

    def get_popular_models(self, obj):
        """Get top 3 most popular models by car count."""
        popular_models = obj.car_models.annotate(
            cars_count=Count('cars', filter=Q(cars__is_available=True))
        ).filter(
            cars_count__gt=0,
            is_deleted=False
        ).order_by('-cars_count')[:3]

        return [
            {
                'name': model.name,
                'slug': model.slug,
                'cars_count': model.cars_count
            }
            for model in popular_models
        ]


class BrandDetailSerializer(BrandSerializer):
    """
    Detailed brand serializer with comprehensive statistics.

    Extends basic serializer with market analysis, price distribution,
    and year distribution for in-depth brand information.
    """
    models = CarModelSerializer(source='car_models', many=True, read_only=True)
    market_stats = serializers.SerializerMethodField()
    price_distribution = serializers.SerializerMethodField()
    year_distribution = serializers.SerializerMethodField()

    class Meta(BrandSerializer.Meta):
        fields = BrandSerializer.Meta.fields + [
            # 'website_url', #TODO: ask if we need this, this is irrelevant to serialized model
            'models',
            'market_stats',
            'price_distribution',
            'year_distribution',
        ]

    def get_market_stats(self, obj):
        """Calculate comprehensive market statistics for the brand."""
        active_cars = obj.cars.filter(is_available=True)

        if not active_cars.exists():
            return None

        total_cars = active_cars.count()
        cars_with_price = active_cars.filter(price__isnull=False, price__gt=0)
        cars_with_year = active_cars.filter(year__isnull=False)

        price_stats = cars_with_price.aggregate(
            min_price=Min('price'),
            max_price=Max('price'),
            avg_price=Avg('price')
        ) if cars_with_price.exists() else {}

        year_stats = cars_with_year.aggregate(
            oldest_year=Min('year'),
            newest_year=Max('year'),
            avg_year=Avg('year')
        ) if cars_with_year.exists() else {}

        condition_distribution = active_cars.values('condition').annotate(
            count=Count('id')
        ).order_by('-count')

        fuel_distribution = active_cars.values('fuel_type').annotate(
            count=Count('id')
        ).order_by('-count')

        return {
            'total_cars': total_cars,
            'total_models': obj.car_models.filter(is_deleted=False).count(),
            'price_stats': {
                'min': price_stats.get('min_price'),
                'max': price_stats.get('max_price'),
                'average': round(price_stats.get('avg_price'), 2) if price_stats.get('avg_price') else None,
                'currency': 'OMR'
            } if price_stats else None,
            'year_stats': {
                'oldest': year_stats.get('oldest_year'),
                'newest': year_stats.get('newest_year'),
                'average': round(year_stats.get('avg_year'), 1) if year_stats.get('avg_year') else None
            } if year_stats else None,
            'condition_distribution': [
                {
                    'condition': item['condition'],
                    'count': item['count'],
                    'percentage': round((item['count'] / total_cars) * 100, 1)
                }
                for item in condition_distribution if item['condition']
            ],
            'fuel_distribution': [
                {
                    'fuel_type': item['fuel_type'],
                    'count': item['count'],
                    'percentage': round((item['count'] / total_cars) * 100, 1)
                }
                for item in fuel_distribution if item['fuel_type']
            ]
        }

    def get_price_distribution(self, obj):
        """Calculate price distribution across predefined ranges."""
        cars_with_price = obj.cars.filter(
            is_available=True,
            price__isnull=False,
            price__gt=0
        )

        if not cars_with_price.exists():
            return None

        price_ranges = [
            (0, 5000, 'Under 5K'),
            (5000, 10000, '5K - 10K'),
            (10000, 20000, '10K - 20K'),
            (20000, 30000, '20K - 30K'),
            (30000, 50000, '30K - 50K'),
            (50000, 100000, '50K - 100K'),
            (100000, float('inf'), 'Over 100K')
        ]

        total_cars = cars_with_price.count()
        distribution = []

        for min_price, max_price, label in price_ranges:
            if max_price == float('inf'):
                count = cars_with_price.filter(price__gte=min_price).count()
            else:
                count = cars_with_price.filter(
                    price__gte=min_price,
                    price__lt=max_price
                ).count()

            if count > 0:
                distribution.append({
                    'range': label,
                    'min_price': min_price,
                    'max_price': max_price if max_price != float('inf') else None,
                    'count': count,
                    'percentage': round((count / total_cars) * 100, 1)
                })

        return distribution

    def get_year_distribution(self, obj):
        """Calculate year distribution across predefined ranges."""
        cars_with_year = obj.cars.filter(
            is_available=True,
            year__isnull=False
        )

        if not cars_with_year.exists():
            return None

        current_year = timezone.now().year
        year_ranges = [
            (current_year - 1, current_year + 1, f'{current_year - 1}-{current_year}'),
            (current_year - 3, current_year - 1, f'{current_year - 3}-{current_year - 2}'),
            (current_year - 5, current_year - 3, f'{current_year - 5}-{current_year - 4}'),
            (current_year - 10, current_year - 5, f'{current_year - 10}-{current_year - 6}'),
            (current_year - 15, current_year - 10, f'{current_year - 15}-{current_year - 11}'),
            (0, current_year - 15, f'Before {current_year - 15}')
        ]

        total_cars = cars_with_year.count()
        distribution = []

        for min_year, max_year, label in year_ranges:
            if min_year == 0:
                count = cars_with_year.filter(year__lt=max_year).count()
            else:
                count = cars_with_year.filter(
                    year__gte=min_year,
                    year__lt=max_year
                ).count()

            if count > 0:
                distribution.append({
                    'range': label,
                    'min_year': min_year if min_year > 0 else None,
                    'max_year': max_year,
                    'count': count,
                    'percentage': round((count / total_cars) * 100, 1)
                })

        return distribution
