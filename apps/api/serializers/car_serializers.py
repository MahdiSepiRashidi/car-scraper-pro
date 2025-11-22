"""
Car serializers for the REST API.

This module contains serializers for car listings with different
levels of detail optimized for various endpoints.
"""

from rest_framework import serializers
from django.db.models import Avg
from django.utils import timezone

from apps.cars.models import Car, CarImage
from apps.common.utils import format_currency


class CarImageSerializer(serializers.ModelSerializer):
    """Serializer for car images."""

    class Meta:
        model = CarImage
        fields = [
            'id',
            'image_url',
            'image_title',
            'is_primary',
            'display_order',
        ]
        read_only_fields = ['id']


class CarListSerializer(serializers.ModelSerializer):
    """
    Optimized serializer for car listing views.

    Includes only essential fields to minimize data transfer
    and improve API response times.
    """
    brand_name = serializers.CharField(source='brand.name', read_only=True)
    model_name = serializers.CharField(source='model.name', read_only=True)
    price_formatted = serializers.SerializerMethodField()
    primary_image = serializers.SerializerMethodField()
    images = serializers.SerializerMethodField()  # Add images array for frontend
    age_in_years = serializers.SerializerMethodField()
    location_display = serializers.SerializerMethodField()
    featured_badge = serializers.SerializerMethodField()
    body_type_name = serializers.SerializerMethodField()

    class Meta:
        model = Car
        fields = [
            'id',
            'title',
            'brand_name',
            'model_name',
            'year',
            'age_in_years',
            'price',
            'price_formatted',
            'currency',
            'mileage',
            'fuel_type',
            'transmission',
            'condition',
            'color',
            'city',
            'location_display',
            'primary_image',
            'images',  # Add to fields list
            'featured_badge',
            'is_featured',
            'posted_at',
            'view_count',
            'body_type_name',
        ]
        read_only_fields = ['id', 'view_count']

    def get_price_formatted(self, obj):
        """Format price with currency symbol."""
        return format_currency(obj.price, obj.currency)

    def get_primary_image(self, obj):
        """Get primary image URL or first available image."""
        # First check the JSONField (used by scrapers)
        if obj.images and len(obj.images) > 0:
            url = obj.images[0]
            return {
                'url': url,
                'thumbnail_url': url.replace('.jpg', '_thumb.jpg') if url and '.jpg' in url else url
            }

        # Fallback to CarImage model
        primary_image = obj.car_images.filter(is_primary=True).first()
        if primary_image:
            return {
                'url': primary_image.image_url,
                'thumbnail_url': primary_image.image_url.replace('.jpg', '_thumb.jpg') if primary_image.image_url else None
            }

        first_image = obj.car_images.first()
        if first_image:
            return {
                'url': first_image.image_url,
                'thumbnail_url': first_image.image_url.replace('.jpg', '_thumb.jpg') if first_image.image_url else None
            }

        return None

    def get_images(self, obj):
        """Get array of all image URLs for compatibility with frontend."""
        # First check the JSONField (used by scrapers)
        if obj.images and len(obj.images) > 0:
            return obj.images[:5]  # Limit to first 5 images

        # Fallback to CarImage model
        images = obj.car_images.all()[:5]
        return [img.image_url for img in images if img.image_url]

    def get_age_in_years(self, obj):
        """Calculate car age from current year."""
        if obj.year:
            current_year = timezone.now().year
            return current_year - obj.year
        return None

    def get_location_display(self, obj):
        """Format location for display."""
        parts = []
        if obj.city:
            parts.append(obj.city)
        if obj.location:
            parts.append(obj.location)
        return ', '.join(parts) if parts else None

    def get_body_type_name(self, obj):
        """Return the body type name."""
        return obj.body_type.name if obj.body_type else None

    def get_featured_badge(self, obj):
        """Determine if car should display featured badge."""
        return (
            obj.is_featured and
            obj.data_quality_score >= 70 and
            obj.car_images.exists() and
            obj.price and
            obj.mileage
        )


class CarDetailSerializer(serializers.ModelSerializer):
    """
    Complete serializer for car detail views.

    Includes all available information about a car including
    relationships, images, and calculated market analysis fields.
    """
    brand_name = serializers.CharField(source='brand.name', read_only=True)
    brand_slug = serializers.CharField(source='brand.slug', read_only=True)
    model_name = serializers.CharField(source='model.name', read_only=True)
    model_slug = serializers.CharField(source='model.slug', read_only=True)
    platform_name = serializers.CharField(source='platform.name', read_only=True)

    price_formatted = serializers.SerializerMethodField()
    age_in_years = serializers.SerializerMethodField()
    location_display = serializers.SerializerMethodField()

    images = CarImageSerializer(source='car_images', many=True, read_only=True)

    similar_cars_count = serializers.SerializerMethodField()
    average_market_price = serializers.SerializerMethodField()
    price_comparison = serializers.SerializerMethodField()

    features_list = serializers.SerializerMethodField()
    contact_info = serializers.SerializerMethodField()
    listing_age_days = serializers.SerializerMethodField()

    class Meta:
        model = Car
        fields = [
            'id',
            'title',
            'description',
            'brand_name',
            'brand_slug',
            'model_name',
            'model_slug',
            'year',
            'age_in_years',
            'mileage',
            'fuel_type',
            'transmission',
            'engine_size',
            'power_hp',
            'consumption_l_100_km',
            'condition',
            'body_type',
            'color',
            'number_of_doors',
            'number_of_seats',
            'price',
            'price_formatted',
            'currency',
            'is_negotiable',
            'city',
            'location',
            'location_display',
            'contact_info',
            'posted_at',
            'listing_age_days',
            'scraped_at',
            'last_seen_at',
            'platform_name',
            'external_id',
            'listing_url',
            'is_available',
            'is_featured',
            'data_quality_score',
            'view_count',
            'images',
            'features_list',
            'similar_cars_count',
            'average_market_price',
            'price_comparison',
        ]
        read_only_fields = ['id', 'view_count', 'listing_age_days']

    def get_price_formatted(self, obj):
        """Format price with currency symbol."""
        return format_currency(obj.price, obj.currency)

    def get_age_in_years(self, obj):
        """Calculate car age from current year."""
        if obj.year:
            current_year = timezone.now().year
            return current_year - obj.year
        return None

    def get_location_display(self, obj):
        """Format location for display."""
        parts = []
        if obj.city:
            parts.append(obj.city)
        if obj.location:
            parts.append(obj.location)
        return ', '.join(parts) if parts else None

    def get_similar_cars_count(self, obj):
        """Count similar cars based on brand and model."""
        if not obj.brand or not obj.model:
            return 0

        return Car.objects.filter(
            brand=obj.brand,
            model=obj.model,
            is_available=True
        ).exclude(id=obj.id).count()

    def get_average_market_price(self, obj):
        """Calculate average market price for similar cars."""
        if not obj.brand or not obj.model:
            return None

        similar_cars = Car.objects.filter(
            brand=obj.brand,
            model=obj.model,
            year__range=(obj.year - 2, obj.year + 2) if obj.year else (2020, 2025),
            is_available=True,
            price__isnull=False,
            price__gt=0
        ).exclude(id=obj.id)

        avg_price = similar_cars.aggregate(avg_price=Avg('price'))['avg_price']

        if avg_price:
            return {
                'amount': round(avg_price, 2),
                'formatted': format_currency(avg_price, obj.currency),
                'sample_size': similar_cars.count()
            }

        return None

    def get_price_comparison(self, obj):
        """Compare this car's price with market average."""
        market_data = self.get_average_market_price(obj)

        if not market_data or not obj.price:
            return None

        avg_price = market_data['amount']
        difference = obj.price - avg_price
        percentage = (difference / avg_price) * 100

        return {
            'vs_market_amount': round(difference, 2),
            'vs_market_percentage': round(percentage, 2),
            'status': 'above' if difference > 0 else 'below' if difference < 0 else 'average',
            'formatted_difference': format_currency(abs(difference), obj.currency)
        }

    def get_features_list(self, obj):
        """Get list of car features organized by category."""
        features = obj.features.all()

        if not features:
            return []

        features_by_category = {}
        for feature in features:
            category = feature.feature_category or 'other'
            if category not in features_by_category:
                features_by_category[category] = []

            features_by_category[category].append({
                'name': feature.feature_name,
                'value': feature.feature_value,
                'is_standard': feature.is_standard
            })

        return features_by_category

    def get_contact_info(self, obj):
        """Get seller contact information."""
        return {
            'seller_name': obj.seller_name,
            'phone_number': obj.phone_number,
        }

    def get_listing_age_days(self, obj):
        """Calculate how many days since listing was posted."""
        if obj.posted_at:
            delta = timezone.now().date() - obj.posted_at.date()
            return delta.days
        return None


class CarSearchSerializer(CarListSerializer):
    """
    Serializer optimized for search results.

    Extends list serializer with search-specific fields
    like relevance score and highlighted matches.
    """
    relevance_score = serializers.SerializerMethodField()

    class Meta(CarListSerializer.Meta):
        fields = CarListSerializer.Meta.fields + ['relevance_score']

    def get_relevance_score(self, obj):
        """
        Calculate relevance score based on search context.

        Factors include data quality, recency, and view count.
        """
        score = 0

        score += obj.data_quality_score * 0.4

        if obj.posted_at:
            days_old = (timezone.now().date() - obj.posted_at.date()).days
            recency_score = max(0, 100 - (days_old / 30) * 100)
            score += recency_score * 0.3

        if obj.view_count:
            popularity_score = min(100, obj.view_count / 10)
            score += popularity_score * 0.3

        return round(score, 2)


class PriceHistorySerializer(serializers.Serializer):
    """Serializer for price history tracking."""

    price = serializers.DecimalField(max_digits=10, decimal_places=2)
    currency = serializers.CharField(max_length=3)
    recorded_at = serializers.DateTimeField()
    price_change = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False
    )