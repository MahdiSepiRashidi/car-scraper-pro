"""
Car models and related entities for the Car Scraper Pro application.

This module defines the core database models for storing car listing data
that has been scraped and processed from various platforms. It includes
models for cars, brands, images, price history, and features.

Models:
    Brand: Car manufacturer/brand information
    CarModel: Specific car model within a brand
    Car: Main car listing entity with all details
    CarImage: Images associated with car listings
    PriceHistory: Historical price tracking for cars
    CarFeature: Additional features and specifications
    CarView: Analytics tracking for car views
"""

import re
from decimal import Decimal
from typing import override

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg, Count, Q
from django.urls import reverse
from django.utils import timezone

from apps.common.models import (CounterMixin, MetadataMixin, SlugMixin,
                                SoftDeleteMixin, TimeStampedModel)
from apps.common.validators import CarDataValidator
from apps.scrapers.models import Platform, RawCarData
from apps.wizard.serializers import CityResponseSerializer

BODY_TYPE_CHOICES = [(x,x)for x in CarDataValidator.VALID_BODY_TYPES] 

class Color(TimeStampedModel, SoftDeleteMixin):
    name = models.CharField(max_length=150)

    class Meta:
        ordering = ['name']
        verbose_name = 'Color'
        verbose_name_plural = 'Colors'
        indexes = [
            models.Index(fields=['name']),
        ]



class Brand(TimeStampedModel, SoftDeleteMixin, SlugMixin, CounterMixin):
    """
    Car brand/manufacturer model.

    This model stores information about car brands and manufacturers,
    including normalized names, logos, and statistics about car listings.

    Fields:
        name (CharField): Official brand name
        slug (SlugField): URL-friendly identifier (inherited)
        logo_url (URLField): Brand logo image URL
        official_website (URLField): Brand's official website
        country_of_origin (CharField): Country where brand originated
        founded_year (PositiveIntegerField): Year the brand was founded
        is_luxury (BooleanField): Whether this is considered a luxury brand
        is_active (BooleanField): Whether brand is still in production
        Statistics fields for car counts and pricing
    """

    name = models.CharField(
        max_length=100,
        unique=True,
        help_text="Official brand name (e.g., 'Mercedes-Benz', 'Toyota')"
    )

    display_name = models.CharField(
        max_length=100,
        blank=True,
        help_text="Display name if different from official name"
    )

    logo_url = models.URLField(
        blank=True,
        help_text="URL to brand logo image"
    )

    official_website = models.URLField(
        blank=True,
        help_text="Brand's official website URL"
    )

    country_of_origin = models.CharField(
        max_length=50,
        blank=True,
        help_text="Country where the brand originated"
    )

    founded_year = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1800), MaxValueValidator(2030)],
        help_text="Year the brand was founded"
    )

    is_luxury = models.BooleanField(
        default=False,
        help_text="Whether this is considered a luxury brand"
    )

    is_electric_focused = models.BooleanField(
        default=False,
        help_text="Whether this brand focuses primarily on electric vehicles"
    )

    # Statistics fields
    average_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="Average price of cars from this brand"
    )

    price_range_min = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="Minimum price of cars from this brand"
    )

    price_range_max = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="Maximum price of cars from this brand"
    )

    popularity_score = models.FloatField(
        default=0.0,
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)],
        help_text="Popularity score based on listing frequency and views"
    )

    class Meta:
        ordering = ['name']
        verbose_name = 'Car Brand'
        verbose_name_plural = 'Car Brands'
        indexes = [
            models.Index(fields=['name']),
            models.Index(fields=['total_count']),
            models.Index(fields=['country_of_origin']),
        ]

    def __str__(self):
        return self.display_name or self.name

    def get_slug_source(self):
        """Use brand name for slug generation."""
        return self.name

    def get_count_queryset(self):
        """Return queryset of cars for counting."""
        return self.cars.all()

    def update_car_count(self):
        """Update car count and related statistics."""
        cars = self.cars.filter(is_available=True)

        self.total_count = cars.count()
        self.active_count = self.total_count

        if self.total_count > 0:
            # Update price statistics
            price_stats = cars.aggregate(
                avg_price=Avg('price'),
                min_price=models.Min('price'),
                max_price=models.Max('price')
            )

            self.average_price = price_stats['avg_price'] or 0
            self.price_range_min = price_stats['min_price'] or 0
            self.price_range_max = price_stats['max_price'] or 0

            # Calculate popularity score based on views and listings
            total_views = cars.aggregate(total=models.Sum('view_count'))['total'] or 0
            self.popularity_score = min(100.0, (self.total_count * 2) + (total_views / 100))

        self.save(update_fields=[
            'total_count', 'active_count', 'average_price',
            'price_range_min', 'price_range_max', 'popularity_score'
        ])

    def get_popular_models(self, limit=5):
        """Get most popular models for this brand."""
        return self.car_models.annotate(
            car_count=Count('cars')
        ).order_by('-car_count')[:limit]

    def get_absolute_url(self):
        """Get URL for brand detail page."""
        return reverse('cars:brand_detail', kwargs={'slug': self.slug})


class CarModel(TimeStampedModel, SoftDeleteMixin, SlugMixin, CounterMixin):
    """
    Car model within a brand.

    This model represents specific car models (e.g., "C-Class" for Mercedes-Benz,
    "Camry" for Toyota) and tracks statistics about listings for each model.

    Fields:
        brand (ForeignKey): Related brand
        name (CharField): Model name
        slug (SlugField): URL-friendly identifier
        model_year_start (PositiveIntegerField): First year of production
        model_year_end (PositiveIntegerField): Last year of production
        body_type (CharField): Primary body type for this model
        is_discontinued (BooleanField): Whether model is no longer produced
        Statistics and popularity fields
    """

    brand = models.ForeignKey(
        Brand,
        on_delete=models.CASCADE,
        related_name='car_models',
        help_text="Brand that manufactures this model"
    )

    name = models.CharField(
        max_length=100,
        help_text="Model name (e.g., 'C-Class', 'Camry', 'X5')"
    )

    display_name = models.CharField(
        max_length=100,
        blank=True,
        help_text="Display name if different from standard name"
    )

    model_year_start = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1900), MaxValueValidator(2030)],
        help_text="First year this model was produced"
    )

    model_year_end = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1900), MaxValueValidator(2030)],
        help_text="Last year this model was produced (null if still in production)"
    )

    primary_body_type = models.CharField(
        max_length=50,
        blank=True,
        choices=[
            ('sedan', 'Sedan'),
            ('hatchback', 'Hatchback'),
            ('suv', 'SUV'),
            ('coupe', 'Coupe'),
            ('convertible', 'Convertible'),
            ('wagon', 'Wagon'),
            ('pickup', 'Pickup'),
            ('van', 'Van'),
            ('minivan', 'Minivan'),
            ('crossover', 'Crossover'),
            ('truck', 'Truck'),
        ],
        help_text="Primary body type for this model"
    )

    is_discontinued = models.BooleanField(
        default=False,
        help_text="Whether this model is no longer in production"
    )

    # Statistics
    average_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="Average price for this model"
    )

    average_year = models.FloatField(
        default=0.0,
        help_text="Average year of cars for this model"
    )

    popularity_rank = models.PositiveIntegerField(
        default=0,
        help_text="Popularity rank within brand (1 = most popular)"
    )

    class Meta:
        ordering = ['brand__name', 'name']
        unique_together = ['brand', 'name']
        verbose_name = 'Car Model'
        verbose_name_plural = 'Car Models'
        indexes = [
            models.Index(fields=['brand', 'name']),
            models.Index(fields=['primary_body_type']),
            models.Index(fields=['is_discontinued']),
        ]

    def __str__(self):
        return f"{self.brand.name} {self.display_name or self.name}"

    def get_slug_source(self):
        """Use brand and model name for slug generation."""
        return f"{self.brand.name} {self.name}"

    def get_count_queryset(self):
        """Return queryset of cars for counting."""
        return self.cars.all()

    def update_car_count(self):
        """Update car count and related statistics."""
        cars = self.cars.filter(is_available=True)

        self.total_count = cars.count()
        self.active_count = self.total_count

        if self.total_count > 0:
            # Update statistics
            stats = cars.aggregate(
                avg_price=Avg('price'),
                avg_year=Avg('year')
            )

            self.average_price = stats['avg_price'] or 0
            self.average_year = stats['avg_year'] or 0

        self.save(update_fields=['total_count', 'active_count', 'average_price', 'average_year'])

    def get_absolute_url(self):
        """Get URL for model detail page."""
        return reverse('cars:model_detail', kwargs={'slug': self.slug})

class BodyType(TimeStampedModel, SoftDeleteMixin, MetadataMixin):
    name = models.CharField(choices=BODY_TYPE_CHOICES, unique=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Body Type'
        verbose_name_plural = 'Body Types'

    def __str__(self)->str:
        return self.name

    def __repr__(self):
        return self.__str__()




class Car(TimeStampedModel, SoftDeleteMixin, MetadataMixin):
    """
    Main car listing model.

    This model stores complete information about individual car listings
    that have been scraped and processed from various platforms.

    Fields:
        Basic information (title, description, brand, model, year)
        Pricing information (price, currency, negotiable)
        Technical specifications (mileage, fuel type, transmission, etc.)
        Condition and features
        Location and contact information
        Platform and source tracking
        Analytics and view tracking
    """

    platform = models.ForeignKey(
        Platform,
        on_delete=models.CASCADE,
        related_name='cars',
        help_text="Platform where this car was scraped from"
    )

    raw_data_source = models.ForeignKey(
        RawCarData,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='processed_cars',
        help_text="Raw data record this car was processed from"
    )

    external_id = models.CharField(
        max_length=200,
        help_text="Original ID from the source platform"
    )

    listing_url = models.URLField(
        max_length=500,
        help_text="Original listing URL on source platform"
    )

    # Basic car information
    title = models.CharField(
        max_length=200,
        help_text="Car listing title"
    )

    description = models.TextField(
        blank=True,
        help_text="Detailed description of the car"
    )

    brand = models.ForeignKey(
        Brand,
        on_delete=models.CASCADE,
        related_name='cars',
        help_text="Car brand/manufacturer"
    )

    model = models.ForeignKey(
        CarModel,
        on_delete=models.CASCADE,
        related_name='cars',
        help_text="Specific car model"
    )

    year = models.PositiveIntegerField(
        validators=[MinValueValidator(1950), MaxValueValidator(2030)],
        help_text="Manufacturing year"
    )

    # Pricing information
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(100), MaxValueValidator(500000)],
        help_text="Listed price"
    )

    currency = models.CharField(
        max_length=3,
        default='OMR',
        choices=[
            ('OMR', 'Omani Rial'),
            ('AED', 'UAE Dirham'),
            ('USD', 'US Dollar'),
            ('EUR', 'Euro'),
        ],
        help_text="Price currency"
    )

    is_negotiable = models.BooleanField(
        default=True,
        help_text="Whether the price is negotiable"
    )

    # Technical specifications - ADDED MISSING FIELDS
    mileage = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MaxValueValidator(1000000)],
        help_text="Car mileage in kilometers"
    )

    fuel_type = models.CharField(
        max_length=20,
        blank=True,
        choices=[
            ('petrol', 'Petrol'),
            ('diesel', 'Diesel'),
            ('hybrid', 'Hybrid'),
            ('electric', 'Electric'),
            ('gasoline', 'Gasoline'),
            ('other', 'Other'),
        ],
        help_text="Fuel type"
    )

    transmission = models.CharField(
        max_length=20,
        blank=True,
        choices=[
            ('manual', 'Manual'),
            ('automatic', 'Automatic'),
            ('cvt', 'CVT'),
            ('semi_automatic', 'Semi-Automatic'),
        ],
        help_text="Transmission type"
    )

    engine_size = models.FloatField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0.1), MaxValueValidator(10.0)],
        help_text="Engine size in liters"
    )

    body_type = models.ForeignKey(BodyType, null=True, blank=True, on_delete=models.CASCADE)

    # Condition and appearance - ADDED MISSING FIELDS
    condition = models.CharField(
        max_length=20,
        blank=True,
        choices=[
            ('new', 'New'),
            ('used', 'Used'),
            ('excellent', 'Excellent'),
            ('good', 'Good'),
            ('fair', 'Fair'),
            ('poor', 'Poor'),
        ],
        help_text="Car condition"
    )

    color = models.CharField(
        max_length=50,
        blank=True,
        help_text="Car exterior color"
    )

    number_of_doors = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(2), MaxValueValidator(6)],
        help_text="Number of doors"
    )

    number_of_seats = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(12)],
        help_text="Number of seats"
    )

    # Additional specifications from scrapers
    power_hp = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(2000)],
        help_text="Engine power in horsepower"
    )

    consumption_l_100_km = models.FloatField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0.1), MaxValueValidator(50.0)],
        help_text="Fuel consumption in liters per 100km"
    )

    # Contact and location information - ADDED MISSING FIELDS
    phone_number = models.CharField(
        max_length=20,
        blank=True,
        help_text="Seller contact phone number"
    )

    location = models.CharField(
        max_length=100,
        blank=True,
        help_text="Car location/city"
    )

    city = models.CharField(
        max_length=50,
        blank=True,
        help_text="Specific city within location"
    )

    seller_name = models.CharField(
        max_length=100,
        blank=True,
        help_text="Name of the seller"
    )

    # Images - ADDED MISSING FIELD
    images = models.JSONField(
        default=list,
        blank=True,
        help_text="List of image URLs for this car"
    )

    main_image_url = models.URLField(
        blank=True,
        help_text="URL of the main/primary image"
    )

    # Platform and tracking
    posted_at = models.DateTimeField(
        help_text="When the listing was originally posted"
    )

    scraped_at = models.DateTimeField(
        auto_now_add=True,
        help_text="When this record was scraped"
    )

    last_seen_at = models.DateTimeField(
        auto_now=True,
        help_text="Last time this listing was seen/updated"
    )

    is_available = models.BooleanField(
        default=True,
        help_text="Whether the listing is still available"
    )

    # Analytics and quality
    view_count = models.PositiveIntegerField(
        default=0,
        help_text="Number of times this car has been viewed"
    )

    data_quality_score = models.FloatField(
        default=0.0,
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)],
        help_text="Data quality score (0-100) based on completeness"
    )

    is_featured = models.BooleanField(
        default=False,
        help_text="Whether this car is featured/promoted"
    )

    class Meta:
        ordering = ['-posted_at', '-created_at']
        verbose_name = 'Car Listing'
        verbose_name_plural = 'Car Listings'
        indexes = [
            # Composite indexes for common queries
            models.Index(fields=['platform', 'external_id'], name='car_platform_external_idx'),
            models.Index(fields=['brand', 'model', 'year'], name='car_brand_model_year_idx'),
            models.Index(fields=['price', 'currency'], name='car_price_currency_idx'),
            models.Index(fields=['is_available', '-posted_at'], name='car_available_posted_idx'),
            models.Index(fields=['location', 'price'], name='car_location_price_idx'),

            # Single field indexes for filtering
            models.Index(fields=['fuel_type'], name='car_fuel_type_idx'),
            models.Index(fields=['transmission'], name='car_transmission_idx'),
            models.Index(fields=['condition'], name='car_condition_idx'),
            models.Index(fields=['mileage'], name='car_mileage_idx'),

            # Timestamp indexes
            models.Index(fields=['-scraped_at'], name='car_scraped_at_idx'),
            models.Index(fields=['-posted_at'], name='car_posted_at_idx'),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['platform', 'external_id'],
                name='unique_car_per_platform'
            )
        ]

    def __str__(self):
        return f"{self.brand.name} {self.model.name} {self.year} - {self.price} {self.currency}"

    def get_absolute_url(self):
        """Get URL for car detail page."""
        return reverse('cars:car_detail', kwargs={'pk': self.pk})

    def get_main_image(self):
        """Get the main image URL."""
        if self.main_image_url:
            return self.main_image_url
        elif self.images and isinstance(self.images, list) and self.images:
            return self.images[0]
        return None

    def get_image_count(self):
        """Get total number of images."""
        if isinstance(self.images, list):
            return len(self.images)
        return 0

    def calculate_age_years(self):
        """Calculate car age in years."""
        from datetime import datetime
        current_year = datetime.now().year
        return max(0, current_year - self.year)

    def calculate_data_quality_score(self):
        """Calculate and update data quality score based on field completeness."""
        # Define important fields and their weights
        important_fields = {
            'title': 10, 'brand': 10, 'model': 10, 'year': 10, 'price': 15,
            'mileage': 8, 'fuel_type': 5, 'transmission': 5, 'condition': 8,
            'color': 3, 'location': 5, 'phone_number': 6, 'description': 5
        }

        total_possible = sum(important_fields.values())
        achieved_score = 0

        for field, weight in important_fields.items():
            value = getattr(self, field, None)
            if value and str(value).strip():
                achieved_score += weight

        # Bonus points for images
        if self.images and len(self.images) > 0:
            achieved_score += min(5, len(self.images))  # Max 5 points for images

        self.data_quality_score = min(100.0, (achieved_score / total_possible) * 100)
        return self.data_quality_score

    def increment_view_count(self):
        """Increment the view count for this car."""
        self.view_count += 1
        self.save(update_fields=['view_count'])

    def mark_as_unavailable(self):
        """Mark this car as no longer available."""
        self.is_available = False
        self.save(update_fields=['is_available'])

    def get_similar_cars(self, limit=5):
        """Get similar cars based on brand, model, and year."""
        return Car.objects.filter(
            brand=self.brand,
            model=self.model,
            year__range=(self.year - 2, self.year + 2),
            is_available=True,
            is_deleted=False
        ).exclude(pk=self.pk)[:limit]


class CarImage(TimeStampedModel, SoftDeleteMixin):
    """
    Car image model for storing multiple images per car listing.

    This model provides more structured image management compared to
    the simple JSON field in the Car model.
    """

    car = models.ForeignKey(
        Car,
        on_delete=models.CASCADE,
        related_name='car_images',
        help_text="Car this image belongs to"
    )

    image_url = models.URLField(
        help_text="URL of the image"
    )

    image_title = models.CharField(
        max_length=100,
        blank=True,
        help_text="Optional title/description for the image"
    )

    is_primary = models.BooleanField(
        default=False,
        help_text="Whether this is the primary/main image"
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text="Order in which images should be displayed"
    )

    width = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Image width in pixels"
    )

    height = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Image height in pixels"
    )

    file_size = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Image file size in bytes"
    )

    class Meta:
        ordering = ['display_order', 'created_at']
        verbose_name = 'Car Image'
        verbose_name_plural = 'Car Images'
        indexes = [
            models.Index(fields=['car', 'is_primary']),
            models.Index(fields=['display_order']),
        ]

    def __str__(self):
        return f"Image for {self.car} ({'Primary' if self.is_primary else 'Secondary'})"


class PriceHistory(TimeStampedModel):
    """
    Track price changes for cars over time.

    This model stores historical price data to analyze market trends
    and price fluctuations for individual cars.
    """

    car = models.ForeignKey(
        Car,
        on_delete=models.CASCADE,
        related_name='price_history',
        help_text="Car whose price is being tracked"
    )

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Price at this point in time"
    )

    currency = models.CharField(
        max_length=3,
        default='OMR',
        help_text="Currency of the price"
    )

    recorded_at = models.DateTimeField(
        auto_now_add=True,
        help_text="When this price was recorded"
    )

    price_change = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Change from previous price (positive = increase)"
    )

    change_percentage = models.FloatField(
        null=True,
        blank=True,
        help_text="Percentage change from previous price"
    )

    class Meta:
        ordering = ['-recorded_at']
        verbose_name = 'Price History'
        verbose_name_plural = 'Price Histories'
        indexes = [
            models.Index(fields=['car', '-recorded_at']),
            models.Index(fields=['-recorded_at']),
        ]

    def __str__(self):
        return f"{self.car} - {self.price} {self.currency} at {self.recorded_at}"


class CarFeature(TimeStampedModel):
    """
    Additional car features and specifications.

    This model stores extra features and specifications that don't
    fit into the main Car model fields, providing flexibility
    for different types of car data.
    """

    car = models.ForeignKey(
        Car,
        on_delete=models.CASCADE,
        related_name='features',
        help_text="Car this feature belongs to"
    )

    feature_name = models.CharField(
        max_length=100,
        help_text="Name of the feature (e.g., 'Air Conditioning', 'Sunroof')"
    )

    feature_value = models.CharField(
        max_length=200,
        blank=True,
        help_text="Value of the feature (e.g., 'Yes', 'Automatic', '2.0L')"
    )

    feature_category = models.CharField(
        max_length=50,
        blank=True,
        choices=[
            ('safety', 'Safety'),
            ('comfort', 'Comfort'),
            ('technology', 'Technology'),
            ('performance', 'Performance'),
            ('exterior', 'Exterior'),
            ('interior', 'Interior'),
            ('other', 'Other'),
        ],
        help_text="Category of this feature"
    )

    is_standard = models.BooleanField(
        default=False,
        help_text="Whether this is a standard feature for this model"
    )

    class Meta:
        unique_together = ['car', 'feature_name']
        verbose_name = 'Car Feature'
        verbose_name_plural = 'Car Features'
        indexes = [
            models.Index(fields=['car']),
            models.Index(fields=['feature_category']),
        ]

    def __str__(self):
        return f"{self.car} - {self.feature_name}: {self.feature_value}"


class CarView(TimeStampedModel):
    """
    Track car views for analytics.

    This model stores detailed view tracking information
    for analytics and recommendation purposes.
    """

    car = models.ForeignKey(
        Car,
        on_delete=models.CASCADE,
        related_name='detailed_views',
        help_text="Car that was viewed"
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text="IP address of the viewer"
    )

    user_agent = models.CharField(
        max_length=200,
        blank=True,
        help_text="Browser user agent string"
    )

    referrer_url = models.URLField(
        blank=True,
        help_text="URL that referred to this car page"
    )

    session_id = models.CharField(
        max_length=100,
        blank=True,
        help_text="Session identifier for grouping views"
    )

    view_duration = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="How long the car was viewed (in seconds)"
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Car View'
        verbose_name_plural = 'Car Views'
        indexes = [
            models.Index(fields=['car', '-created_at']),
            models.Index(fields=['-created_at']),
            models.Index(fields=['ip_address']),
        ]

    def __str__(self):
        return f"View of {self.car} at {self.created_at}"
