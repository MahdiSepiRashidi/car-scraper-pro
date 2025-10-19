"""
Statistics and analytics API views.

This module provides endpoints for market statistics,
trends, and analytics data.
"""

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Count, Avg, Min, Max, Q, F
from django.core.cache import cache
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from decimal import Decimal

from apps.cars.models import Car, Brand, CarModel
from apps.api.serializers import (
    MarketStatsSerializer,
    BrandStatsSerializer,
    PriceDistributionSerializer,
    RegionalStatsSerializer
)


class StatsViewSet(viewsets.ViewSet):
    """
    ViewSet for statistics and analytics endpoints.

    All endpoints are heavily cached as stats data changes slowly.
    """

    @action(detail=False, methods=['get'])
    @method_decorator(cache_page(60 * 30))  # Cache for 30 minutes
    def market_overview(self, request):
        """
        Get comprehensive market overview statistics.

        Returns overall market stats including totals, averages, and distributions.
        """
        cache_key = 'market_overview_stats'
        cached_data = cache.get(cache_key)

        if cached_data:
            return Response(cached_data)

        # Get all active cars
        active_cars = Car.objects.filter(is_available=True)
        total_cars = active_cars.count()

        if total_cars == 0:
            return Response({
                'message': 'No data available',
                'total_cars': 0
            })

        # Basic counts
        total_brands = Brand.objects.filter(is_deleted=False).count()
        total_models = CarModel.objects.all().count()

        # Price statistics
        cars_with_price = active_cars.filter(price__isnull=False, price__gt=0)
        price_stats = cars_with_price.aggregate(
            avg_price=Avg('price'),
            min_price=Min('price'),
            max_price=Max('price')
        )

        # Year statistics
        cars_with_year = active_cars.filter(year__isnull=False)
        year_stats = cars_with_year.aggregate(
            avg_year=Avg('year'),
            min_year=Min('year'),
            max_year=Max('year')
        )

        # Mileage statistics
        cars_with_mileage = active_cars.filter(mileage__isnull=False, mileage__gt=0)
        mileage_stats = cars_with_mileage.aggregate(
            avg_mileage=Avg('mileage'),
            min_mileage=Min('mileage'),
            max_mileage=Max('mileage')
        )

        # Recent activity
        today = timezone.now().date()
        week_ago = today - timezone.timedelta(days=7)
        month_ago = today - timezone.timedelta(days=30)

        new_listings_today = active_cars.filter(posted_at=today).count()
        new_listings_week = active_cars.filter(posted_at__gte=week_ago).count()
        new_listings_month = active_cars.filter(posted_at__gte=month_ago).count()

        # Platform distribution
        platform_dist = active_cars.values('platform__name').annotate(
            count=Count('id')
        ).order_by('-count')

        # Condition distribution
        condition_dist = active_cars.values('condition').annotate(
            count=Count('id')
        ).order_by('-count')

        # Build response
        stats_data = {
            'total_cars': total_cars,
            'total_brands': total_brands,
            'total_models': total_models,
            'average_price': round(price_stats['avg_price'], 2) if price_stats['avg_price'] else 0,
            'median_price': None,  # Would need complex query
            'price_range': {
                'min': price_stats['min_price'],
                'max': price_stats['max_price'],
                'currency': 'OMR'
            },
            'average_year': round(year_stats['avg_year'], 1) if year_stats['avg_year'] else 0,
            'year_range': {
                'min': year_stats['min_year'],
                'max': year_stats['max_year']
            },
            'average_mileage': round(mileage_stats['avg_mileage'], 0) if mileage_stats['avg_mileage'] else 0,
            'mileage_range': {
                'min': mileage_stats['min_mileage'],
                'max': mileage_stats['max_mileage']
            },
            'new_listings_today': new_listings_today,
            'new_listings_week': new_listings_week,
            'new_listings_month': new_listings_month,
            'platform_distribution': [
                {
                    'platform': item['platform__name'],
                    'count': item['count'],
                    'percentage': round((item['count'] / total_cars) * 100, 1)
                }
                for item in platform_dist if item['platform__name']
            ],
            'condition_distribution': [
                {
                    'condition': item['condition'],
                    'count': item['count'],
                    'percentage': round((item['count'] / total_cars) * 100, 1)
                }
                for item in condition_dist if item['condition']
            ],
            'generated_at': timezone.now().isoformat()
        }

        # Cache for 30 minutes
        cache.set(cache_key, stats_data, 60 * 30)

        return Response(stats_data)

    @action(detail=False, methods=['get'])
    @method_decorator(cache_page(60 * 30))
    def top_brands(self, request):
        """
        Get statistics for top brands by car count.

        Returns top 20 brands with detailed statistics.
        """
        limit = int(request.query_params.get('limit', 20))
        limit = min(limit, 50)  # Max 50 brands

        # Get brands with car counts
        brands = Brand.objects.filter(is_deleted=False).annotate(
            total_cars=Count('cars', filter=Q(cars__is_available=True))
        ).filter(total_cars__gt=0).order_by('-total_cars')[:limit]

        total_market_cars = Car.objects.filter(is_available=True).count()

        brand_stats = []
        for brand in brands:
            # Get price stats for this brand
            brand_cars = Car.objects.filter(
                brand=brand,
                is_active=True,
                price__isnull=False,
                price__gt=0
            )

            price_stats = brand_cars.aggregate(
                avg_price=Avg('price'),
                min_price=Min('price'),
                max_price=Max('price')
            )

            # Get popular models
            popular_models = CarModel.objects.filter(
                brand=brand,
                is_active=True
            ).annotate(
                cars_count=Count('cars', filter=Q(cars__is_available=True))
            ).filter(cars_count__gt=0).order_by('-cars_count')[:3]

            brand_stats.append({
                'brand_name': brand.name,
                'brand_slug': brand.slug,
                'total_cars': brand.total_cars,
                'market_share': round((brand.total_cars / total_market_cars) * 100, 2) if total_market_cars > 0 else 0,
                'average_price': round(price_stats['avg_price'], 2) if price_stats['avg_price'] else 0,
                'price_range': {
                    'min': price_stats['min_price'],
                    'max': price_stats['max_price'],
                    'currency': 'OMR'
                },
                'popular_models': [
                    {
                        'name': model.name,
                        'slug': model.slug,
                        'cars_count': model.cars_count
                    }
                    for model in popular_models
                ]
            })

        return Response({
            'total_brands': len(brand_stats),
            'brands': brand_stats
        })

    @action(detail=False, methods=['get'])
    @method_decorator(cache_page(60 * 30))
    def price_distribution(self, request):
        """
        Get price distribution across different ranges.
        """
        cars_with_price = Car.objects.filter(
            is_active=True,
            price__isnull=False,
            price__gt=0
        )

        total_cars = cars_with_price.count()

        if total_cars == 0:
            return Response({
                'message': 'No price data available',
                'distribution': []
            })

        # Define price ranges (in OMR)
        ranges = [
            (0, 5000, 'Under 5K'),
            (5000, 10000, '5K - 10K'),
            (10000, 20000, '10K - 20K'),
            (20000, 30000, '20K - 30K'),
            (30000, 50000, '30K - 50K'),
            (50000, 100000, '50K - 100K'),
            (100000, float('inf'), 'Over 100K')
        ]

        distribution = []

        for min_price, max_price, label in ranges:
            if max_price == float('inf'):
                range_cars = cars_with_price.filter(price__gte=min_price)
            else:
                range_cars = cars_with_price.filter(
                    price__gte=min_price,
                    price__lt=max_price
                )

            count = range_cars.count()

            if count > 0:
                avg_price = range_cars.aggregate(avg=Avg('price'))['avg']

                distribution.append({
                    'range_label': label,
                    'min_price': min_price,
                    'max_price': max_price if max_price != float('inf') else None,
                    'count': count,
                    'percentage': round((count / total_cars) * 100, 1),
                    'average_price': round(avg_price, 2) if avg_price else None
                })

        return Response({
            'total_cars': total_cars,
            'currency': 'OMR',
            'distribution': distribution
        })

    @action(detail=False, methods=['get'])
    @method_decorator(cache_page(60 * 30))
    def regional_stats(self, request):
        """
        Get statistics grouped by location/region.
        """
        # Group by city
        city_stats = Car.objects.filter(
            is_active=True,
            location_city__isnull=False
        ).values('location_city').annotate(
            total_cars=Count('id'),
            avg_price=Avg('price', filter=Q(price__isnull=False, price__gt=0)),
            min_price=Min('price', filter=Q(price__isnull=False, price__gt=0)),
            max_price=Max('price', filter=Q(price__isnull=False, price__gt=0))
        ).order_by('-total_cars')[:20]

        total_cars = Car.objects.filter(is_available=True).count()

        regional_data = []

        for city in city_stats:
            # Get popular brands in this city
            popular_brands = Brand.objects.filter(
                cars__location_city=city['location_city'],
                cars__is_available=True
            ).annotate(
                cars_count=Count('cars')
            ).order_by('-cars_count')[:3]

            regional_data.append({
                'location': city['location_city'],
                'total_cars': city['total_cars'],
                'percentage': round((city['total_cars'] / total_cars) * 100, 1) if total_cars > 0 else 0,
                'average_price': round(city['avg_price'], 2) if city['avg_price'] else 0,
                'price_range': {
                    'min': city['min_price'],
                    'max': city['max_price'],
                    'currency': 'OMR'
                },
                'popular_brands': [
                    {
                        'name': brand.name,
                        'slug': brand.slug,
                        'count': brand.cars_count
                    }
                    for brand in popular_brands
                ]
            })

        return Response({
            'total_locations': len(regional_data),
            'regions': regional_data
        })

    @action(detail=False, methods=['get'])
    @method_decorator(cache_page(60 * 60))  # Cache for 1 hour
    def trends(self, request):
        """
        Get market trends over time.

        Shows new listings and average price trends over the last 30 days.
        """
        days = int(request.query_params.get('days', 30))
        days = min(days, 90)  # Max 90 days

        end_date = timezone.now().date()
        start_date = end_date - timezone.timedelta(days=days)

        # Get daily new listings count
        daily_listings = []
        daily_prices = []

        current_date = start_date
        while current_date <= end_date:
            cars_on_date = Car.objects.filter(
                posted_at=current_date,
                is_active=True
            )

            count = cars_on_date.count()
            avg_price = cars_on_date.filter(
                price__isnull=False,
                price__gt=0
            ).aggregate(avg=Avg('price'))['avg']

            daily_listings.append({
                'date': current_date.isoformat(),
                'count': count
            })

            if avg_price:
                daily_prices.append({
                    'date': current_date.isoformat(),
                    'average_price': round(avg_price, 2)
                })

            current_date += timezone.timedelta(days=1)

        return Response({
            'period': f'{days} days',
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat(),
            'new_listings_trend': daily_listings,
            'price_trend': daily_prices
        })