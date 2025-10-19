"""
Django admin configuration for cars app.

This module configures the Django admin interface for managing car listings,
brands, models, and related data. It provides comprehensive management
capabilities with search, filtering, and bulk operations.
"""

from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone
from django.db.models import Count, Avg, Q
from django.urls import reverse
from django.contrib import messages

from .models import Brand, CarModel, Car, CarImage, PriceHistory, CarFeature, CarView


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    """Admin interface for Brand model."""

    list_display = [
        'name', 'car_count_display', 'average_price_display',
        'is_luxury', 'is_electric_focused', 'country_of_origin', 'created_at'
    ]

    list_filter = ['country_of_origin', 'is_luxury', 'is_electric_focused', 'created_at']

    search_fields = ['name', 'display_name', 'country_of_origin']

    readonly_fields = ['slug', 'total_count', 'active_count', 'created_at', 'updated_at']

    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'display_name', 'slug', 'country_of_origin', 'logo_url', 'official_website')
        }),
        ('Classification', {
            'fields': ('is_luxury', 'is_electric_focused', 'founded_year')
        }),
        ('Statistics', {
            'fields': ('total_count', 'active_count', 'average_price', 'price_range_min', 'price_range_max', 'popularity_score'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )

    actions = ['update_car_count', 'mark_as_luxury', 'mark_as_non_luxury']

    def car_count_display(self, obj):
        """Display car count with link to filtered car list."""
        if obj.total_count > 0:
            url = reverse('admin:cars_car_changelist') + f'?brand__id={obj.id}'
            return format_html(
                '<a href="{}" style="text-decoration: none;">'
                '<span style="background-color: #007cba; color: white; padding: 2px 6px; '
                'border-radius: 3px; font-size: 11px;">{}</span></a>',
                url, obj.total_count
            )
        return "0"

    car_count_display.short_description = 'Cars'
    car_count_display.admin_order_field = 'total_count'

    def average_price_display(self, obj):
        """Display average price with currency formatting."""
        if obj.average_price > 0:
            return format_html(
                '<span style="font-weight: bold; color: #28a745;">{:,.0f} OMR</span>',
                obj.average_price
            )
        return '-'

    average_price_display.short_description = 'Avg Price'
    average_price_display.admin_order_field = 'average_price'

    def update_car_count(self, request, queryset):
        """Action to update car count for selected brands."""
        updated_count = 0
        for brand in queryset:
            brand.update_car_count()
            updated_count += 1

        self.message_user(
            request,
            f'Car count updated for {updated_count} brand(s).'
        )

    update_car_count.short_description = 'Update car count'

    def mark_as_luxury(self, request, queryset):
        """Mark selected brands as luxury."""
        count = queryset.update(is_luxury=True)
        self.message_user(request, f'{count} brand(s) marked as luxury.')

    mark_as_luxury.short_description = 'Mark as luxury brand'

    def mark_as_non_luxury(self, request, queryset):
        """Mark selected brands as non-luxury."""
        count = queryset.update(is_luxury=False)
        self.message_user(request, f'{count} brand(s) marked as non-luxury.')

    mark_as_non_luxury.short_description = 'Mark as non-luxury brand'


@admin.register(CarModel)
class CarModelAdmin(admin.ModelAdmin):
    """Admin interface for CarModel model."""

    list_display = ['model_display', 'brand', 'car_count_display', 'average_price_display', 'is_discontinued']

    list_filter = ['brand', 'is_discontinued', 'primary_body_type', 'created_at']

    search_fields = ['name', 'display_name', 'brand__name']

    readonly_fields = ['slug', 'total_count', 'active_count', 'created_at', 'updated_at']

    fieldsets = (
        ('Basic Information', {
            'fields': ('brand', 'name', 'display_name', 'slug')
        }),
        ('Specifications', {
            'fields': ('primary_body_type', 'model_year_start', 'model_year_end', 'is_discontinued')
        }),
        ('Statistics', {
            'fields': ('total_count', 'active_count', 'average_price', 'average_year', 'popularity_rank'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )

    actions = ['activate_models', 'deactivate_models']

    def model_display(self, obj):
        """Display model with brand."""
        return f"{obj.brand.name} {obj.display_name or obj.name}"

    model_display.short_description = 'Model'

    def car_count_display(self, obj):
        """Display car count with link to filtered car list."""
        if obj.total_count > 0:
            url = reverse('admin:cars_car_changelist') + f'?model__id={obj.id}'
            return format_html(
                '<a href="{}" style="text-decoration: none;">'
                '<span style="background-color: #007cba; color: white; padding: 2px 6px; '
                'border-radius: 3px; font-size: 11px;">{}</span></a>',
                url, obj.total_count
            )
        return "0"

    car_count_display.short_description = 'Cars'
    car_count_display.admin_order_field = 'total_count'

    def average_price_display(self, obj):
        """Display average price."""
        if obj.average_price > 0:
            return f"{obj.average_price:,.0f} OMR"
        return "N/A"

    average_price_display.short_description = 'Avg Price'
    average_price_display.admin_order_field = 'average_price'

    def activate_models(self, request, queryset):
        """Activate selected models."""
        count = queryset.update(is_discontinued=False)
        self.message_user(request, f'{count} model(s) activated.')

    activate_models.short_description = 'Activate selected models'

    def deactivate_models(self, request, queryset):
        """Deactivate selected models."""
        count = queryset.update(is_discontinued=True)
        self.message_user(request, f'{count} model(s) deactivated.')

    deactivate_models.short_description = 'Deactivate selected models'


class CarImageInline(admin.TabularInline):
    """Inline admin for car images."""
    model = CarImage
    extra = 0
    fields = ['image_url', 'image_title', 'is_primary', 'display_order']
    readonly_fields = ['created_at']


class CarFeatureInline(admin.TabularInline):
    """Inline admin for car features."""
    model = CarFeature
    extra = 0
    fields = ['feature_name', 'feature_value', 'feature_category']


@admin.register(Car)
class CarAdmin(admin.ModelAdmin):
    """Admin interface for Car model."""

    list_display = [
        'car_display', 'price_display', 'platform', 'location',
        'quality_score_display', 'is_available', 'view_count', 'scraped_at'
    ]

    list_filter = [
        'platform', 'brand', 'is_available', 'is_featured',
        'fuel_type', 'transmission', 'condition', 'year', 'scraped_at'
    ]

    search_fields = [
        'title', 'brand__name', 'model__name', 'external_id',
        'seller_name', 'phone_number', 'location'
    ]

    readonly_fields = [
        'external_id', 'listing_url', 'raw_data_source',
        'data_quality_score', 'view_count', 'last_seen_at', 'created_at', 'updated_at'
    ]

    fieldsets = (
        ('Basic Information', {
            'fields': (
                'platform', 'external_id', 'listing_url', 'title', 'description'
            )
        }),
        ('Car Details', {
            'fields': (
                'brand', 'model', 'year', 'condition', 'mileage',
                'fuel_type', 'transmission', 'engine_size',
                'body_type', 'color', 'number_of_doors', 'number_of_seats'
            )
        }),
        ('Pricing', {
            'fields': (
                'price', 'currency', 'is_negotiable'
            )
        }),
        ('Contact & Location', {
            'fields': (
                'location', 'city', 'seller_name', 'phone_number'
            )
        }),
        ('Images', {
            'fields': (
                'images', 'main_image_url'
            )
        }),
        ('Status & Analytics', {
            'fields': (
                'is_available', 'is_featured', 'view_count', 'data_quality_score'
            )
        }),
        ('Timestamps', {
            'fields': (
                'posted_at', 'scraped_at', 'last_seen_at'
            ),
            'classes': ('collapse',)
        })
    )

    inlines = [CarImageInline, CarFeatureInline]

    actions = [
        'mark_as_available', 'mark_as_sold', 'mark_as_featured',
        'unmark_as_featured', 'update_quality_scores'
    ]

    def car_display(self, obj):
        """Display car information."""
        return f"{obj.brand.name} {obj.model.name} {obj.year}"

    car_display.short_description = 'Car'

    def price_display(self, obj):
        """Display price with currency."""
        return f"{obj.price:,.0f} {obj.currency}"

    price_display.short_description = 'Price'
    price_display.admin_order_field = 'price'

    def quality_score_display(self, obj):
        """Display quality score with color coding."""
        score = obj.data_quality_score
        if score >= 80:
            color = '#28a745'  # Green
        elif score >= 60:
            color = '#ffc107'  # Yellow
        else:
            color = '#dc3545'  # Red

        return format_html(
            '<span style="color: {}; font-weight: bold;">{:.1f}%</span>',
            color, score
        )

    quality_score_display.short_description = 'Quality'
    quality_score_display.admin_order_field = 'data_quality_score'

    def mark_as_available(self, request, queryset):
        """Mark selected cars as available."""
        count = queryset.update(is_available=True)
        self.message_user(request, f'{count} car(s) marked as available.')

    mark_as_available.short_description = 'Mark as available'

    def mark_as_sold(self, request, queryset):
        """Mark selected cars as sold (unavailable)."""
        count = queryset.update(is_available=False)
        self.message_user(request, f'{count} car(s) marked as sold.')

    mark_as_sold.short_description = 'Mark as sold'

    def mark_as_featured(self, request, queryset):
        """Mark selected cars as featured."""
        count = queryset.update(is_featured=True)
        self.message_user(request, f'{count} car(s) marked as featured.')

    mark_as_featured.short_description = 'Mark as featured'

    def unmark_as_featured(self, request, queryset):
        """Remove featured status from selected cars."""
        count = queryset.update(is_featured=False)
        self.message_user(request, f'{count} car(s) unmarked as featured.')

    unmark_as_featured.short_description = 'Remove featured status'

    def update_quality_scores(self, request, queryset):
        """Recalculate quality scores for selected cars."""
        updated_count = 0
        for car in queryset:
            car.calculate_data_quality_score()
            car.save(update_fields=['data_quality_score'])
            updated_count += 1

        self.message_user(
            request,
            f'Quality scores recalculated for {updated_count} car(s).'
        )

    update_quality_scores.short_description = 'Recalculate quality scores'


@admin.register(CarImage)
class CarImageAdmin(admin.ModelAdmin):
    """Admin interface for CarImage model."""

    list_display = [
        'car', 'image_thumbnail', 'is_primary', 'display_order', 'created_at'
    ]

    list_filter = ['is_primary', 'created_at']

    search_fields = ['car__title', 'car__brand__name', 'image_title']

    readonly_fields = ['created_at', 'updated_at']

    def image_thumbnail(self, obj):
        """Display image thumbnail."""
        if obj.image_url:
            return format_html(
                '<img src="{}" style="width: 80px; height: 60px; object-fit: cover; '
                'border-radius: 3px;" />',
                obj.image_url
            )
        return 'No Image'

    image_thumbnail.short_description = 'Thumbnail'


@admin.register(PriceHistory)
class PriceHistoryAdmin(admin.ModelAdmin):
    """Admin interface for PriceHistory model."""

    list_display = [
        'car', 'price_display', 'price_change_display', 'recorded_at'
    ]

    list_filter = ['currency', 'recorded_at']

    search_fields = ['car__title', 'car__brand__name']

    readonly_fields = ['recorded_at']

    def price_display(self, obj):
        """Display price with currency."""
        return f"{obj.price:,.0f} {obj.currency}"

    price_display.short_description = 'Price'
    price_display.admin_order_field = 'price'

    def price_change_display(self, obj):
        """Display price change with color coding."""
        if obj.price_change:
            if obj.price_change > 0:
                color = '#dc3545'  # Red for increase
                arrow = '↑'
            else:
                color = '#28a745'  # Green for decrease
                arrow = '↓'

            return format_html(
                '<span style="color: {}; font-weight: bold;">{} {:+,.0f} {}</span>',
                color, arrow, obj.price_change, obj.currency
            )
        return '-'

    price_change_display.short_description = 'Change'
    price_change_display.admin_order_field = 'price_change'


@admin.register(CarFeature)
class CarFeatureAdmin(admin.ModelAdmin):
    """Admin interface for CarFeature model."""

    list_display = [
        'car', 'feature_name', 'feature_value', 'feature_category', 'created_at'
    ]

    list_filter = ['feature_category', 'is_standard', 'created_at']

    search_fields = [
        'car__title', 'feature_name', 'feature_value', 'feature_category'
    ]

    readonly_fields = ['created_at']


@admin.register(CarView)
class CarViewAdmin(admin.ModelAdmin):
    """Admin interface for CarView model."""

    list_display = ['car', 'ip_address', 'session_id', 'created_at', 'view_duration']

    list_filter = ['created_at']

    search_fields = ['car__title', 'ip_address', 'session_id']

    readonly_fields = ['created_at']

    def has_add_permission(self, request):
        """Prevent manual addition of views through admin."""
        return False

    def has_change_permission(self, request, obj=None):
        """Prevent editing of views through admin."""
        return False


# Customize admin site header and title
admin.site.site_header = 'CarScraperPro - Car Management'
admin.site.site_title = 'Car Admin'
admin.site.index_title = 'Car Listings Management'