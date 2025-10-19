"""
Django model and view mixins for the Car Scraper Pro application.

This module provides reusable mixins that can be combined with Django models
and views to add common functionality. These mixins promote code reuse and
maintain consistent behavior across the application.

Mixin Categories:
    - Model Mixins: Reusable functionality for Django models
    - View Mixins: Common functionality for Django views
    - Admin Mixins: Enhancements for Django admin interface
    - API Mixins: Common functionality for DRF API views
"""

from typing import Any, Dict, List, Optional
from django.db import models
from django.utils import timezone
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
import logging

logger = logging.getLogger(__name__)


# =============================================================================
# MODEL MIXINS
# =============================================================================

class SlugMixin(models.Model):
    """
    Mixin that provides automatic slug generation functionality.

    This mixin adds a slug field and automatic slug generation based on
    a specified field. The slug is URL-friendly and unique within the model.

    Fields:
        slug (SlugField): URL-friendly identifier
    """

    slug = models.SlugField(
        max_length=100,
        unique=True,
        help_text="URL-friendly identifier (auto-generated)"
    )

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        """Override save to auto-generate slug if not provided."""
        if not self.slug and hasattr(self, 'get_slug_source'):
            from django.utils.text import slugify
            source_text = self.get_slug_source()
            if source_text:
                base_slug = slugify(source_text)[:95]  # Leave room for uniqueness suffix

                # Ensure uniqueness
                slug = base_slug
                counter = 1
                while self.__class__.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                    slug = f"{base_slug}-{counter}"
                    counter += 1

                self.slug = slug

        super().save(*args, **kwargs)

    def get_slug_source(self):
        """
        Override this method to specify which field to use for slug generation.

        Returns:
            str: Text to use for slug generation
        """
        if hasattr(self, 'name'):
            return self.name
        elif hasattr(self, 'title'):
            return self.title
        return str(self)


class CounterMixin(models.Model):
    """
    Mixin that provides counter functionality for related objects.

    This mixin adds fields to track counts of related objects and provides
    methods to update these counts efficiently.

    Fields:
        total_count (PositiveIntegerField): Total count of related objects
        active_count (PositiveIntegerField): Count of active related objects
    """

    total_count = models.PositiveIntegerField(
        default=0,
        help_text="Total count of related objects"
    )

    active_count = models.PositiveIntegerField(
        default=0,
        help_text="Count of active related objects"
    )

    class Meta:
        abstract = True

    def update_counts(self, save=True):
        """
        Update the counter fields based on related objects.

        Override get_count_queryset() to specify which related objects to count.

        Args:
            save (bool): Whether to save the model after updating counts
        """
        if hasattr(self, 'get_count_queryset'):
            queryset = self.get_count_queryset()
            self.total_count = queryset.count()
            self.active_count = queryset.filter(is_active=True).count() if hasattr(queryset.model,
                                                                                   'is_active') else self.total_count

            if save:
                self.save(update_fields=['total_count', 'active_count'])

    def get_count_queryset(self):
        """
        Override this method to specify which queryset to count.

        Returns:
            QuerySet: The queryset to count
        """
        raise NotImplementedError("Subclasses must implement get_count_queryset()")


class VersionMixin(models.Model):
    """
    Mixin that provides version tracking functionality.

    This mixin adds version information to models to track changes
    and enable optimistic locking for concurrent updates.

    Fields:
        version (PositiveIntegerField): Version number for optimistic locking
        last_modified_by (CharField): User who last modified the record
    """

    version = models.PositiveIntegerField(
        default=1,
        help_text="Version number for optimistic locking"
    )

    last_modified_by = models.CharField(
        max_length=100,
        blank=True,
        help_text="User who last modified this record"
    )

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        """Override save to increment version number."""
        if self.pk:  # Only increment for updates, not creates
            self.version += 1
        super().save(*args, **kwargs)

    def save_with_version_check(self, expected_version, *args, **kwargs):
        """
        Save with optimistic locking version check.

        Args:
            expected_version (int): Expected current version

        Raises:
            ValidationError: If version mismatch indicates concurrent modification
        """
        if self.pk:
            current = self.__class__.objects.get(pk=self.pk)
            if current.version != expected_version:
                raise ValidationError(
                    f"Record was modified by another user. "
                    f"Expected version {expected_version}, found {current.version}"
                )

        self.save(*args, **kwargs)


class MetadataMixin(models.Model):
    """
    Mixin that provides metadata storage functionality.

    This mixin adds a JSON field to store flexible metadata that doesn't
    warrant separate fields. Useful for storing scraping metadata, source
    information, and other structured data.

    Fields:
        metadata (JSONField): Flexible metadata storage
    """

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional metadata in JSON format"
    )

    class Meta:
        abstract = True

    def set_metadata(self, key: str, value: Any, save: bool = False):
        """
        Set a metadata value.

        Args:
            key (str): Metadata key
            value (Any): Metadata value
            save (bool): Whether to save after setting
        """
        if not isinstance(self.metadata, dict):
            self.metadata = {}

        self.metadata[key] = value

        if save:
            self.save(update_fields=['metadata'])

    def get_metadata(self, key: str, default: Any = None) -> Any:
        """
        Get a metadata value.

        Args:
            key (str): Metadata key
            default (Any): Default value if key not found

        Returns:
            Any: Metadata value or default
        """
        if not isinstance(self.metadata, dict):
            return default

        return self.metadata.get(key, default)

    def has_metadata(self, key: str) -> bool:
        """Check if a metadata key exists."""
        if not isinstance(self.metadata, dict):
            return False

        return key in self.metadata

    def remove_metadata(self, key: str, save: bool = False) -> bool:
        """
        Remove a metadata key.

        Args:
            key (str): Metadata key to remove
            save (bool): Whether to save after removal

        Returns:
            bool: True if key was removed, False if it didn't exist
        """
        if not isinstance(self.metadata, dict) or key not in self.metadata:
            return False

        del self.metadata[key]

        if save:
            self.save(update_fields=['metadata'])

        return True


# =============================================================================
# VIEW MIXINS
# =============================================================================

class ExceptionHandlingMixin:
    """
    Mixin that provides consistent exception handling for views.

    This mixin catches common exceptions and returns appropriate HTTP responses
    with structured error information.
    """

    def dispatch(self, request, *args, **kwargs):
        """Override dispatch to add exception handling."""
        try:
            return super().dispatch(request, *args, **kwargs)
        except ValidationError as e:
            logger.warning(f"Validation error in {self.__class__.__name__}: {e}")
            return self.handle_validation_error(e)
        except PermissionError as e:
            logger.warning(f"Permission error in {self.__class__.__name__}: {e}")
            return self.handle_permission_error(e)
        except Exception as e:
            logger.error(f"Unexpected error in {self.__class__.__name__}: {e}", exc_info=True)
            return self.handle_unexpected_error(e)

    def handle_validation_error(self, error):
        """Handle validation errors."""
        return JsonResponse(
            {
                'error': 'Validation Error',
                'message': str(error),
                'timestamp': timezone.now().isoformat()
            },
            status=400
        )

    def handle_permission_error(self, error):
        """Handle permission errors."""
        return JsonResponse(
            {
                'error': 'Permission Denied',
                'message': 'You do not have permission to perform this action',
                'timestamp': timezone.now().isoformat()
            },
            status=403
        )

    def handle_unexpected_error(self, error):
        """Handle unexpected errors."""
        return JsonResponse(
            {
                'error': 'Internal Server Error',
                'message': 'An unexpected error occurred',
                'timestamp': timezone.now().isoformat()
            },
            status=500
        )


class PaginationMixin:
    """
    Mixin that provides pagination functionality for views.

    This mixin adds consistent pagination behavior with configurable
    page sizes and metadata in responses.
    """

    default_page_size = 20
    max_page_size = 100
    page_size_param = 'page_size'
    page_param = 'page'

    def get_page_size(self, request):
        """Get page size from request parameters."""
        try:
            page_size = int(request.GET.get(self.page_size_param, self.default_page_size))
            return min(page_size, self.max_page_size)
        except (ValueError, TypeError):
            return self.default_page_size

    def get_page_number(self, request):
        """Get page number from request parameters."""
        try:
            return max(1, int(request.GET.get(self.page_param, 1)))
        except (ValueError, TypeError):
            return 1

    def paginate_queryset(self, queryset, request):
        """
        Paginate a queryset and return page data.

        Args:
            queryset: Django queryset to paginate
            request: HTTP request object

        Returns:
            dict: Paginated data with metadata
        """
        page_size = self.get_page_size(request)
        page_number = self.get_page_number(request)

        total_count = queryset.count()
        total_pages = (total_count + page_size - 1) // page_size  # Ceiling division

        start = (page_number - 1) * page_size
        end = start + page_size

        page_data = queryset[start:end]

        return {
            'data': page_data,
            'pagination': {
                'page': page_number,
                'page_size': page_size,
                'total_count': total_count,
                'total_pages': total_pages,
                'has_next': page_number < total_pages,
                'has_previous': page_number > 1
            }
        }


class FilterMixin:
    """
    Mixin that provides filtering functionality for views.

    This mixin adds common filtering capabilities including search,
    date ranges, and field-based filtering.
    """

    filterable_fields = []
    searchable_fields = []
    date_filter_fields = []

    def filter_queryset(self, queryset, request):
        """
        Apply filters to queryset based on request parameters.

        Args:
            queryset: Django queryset to filter
            request: HTTP request object

        Returns:
            QuerySet: Filtered queryset
        """
        # Apply field-based filters
        for field in self.filterable_fields:
            value = request.GET.get(field)
            if value:
                filter_kwargs = {field: value}
                queryset = queryset.filter(**filter_kwargs)

        # Apply search filter
        search_query = request.GET.get('search')
        if search_query and self.searchable_fields:
            from django.db.models import Q
            search_filter = Q()
            for field in self.searchable_fields:
                search_filter |= Q(**{f"{field}__icontains": search_query})
            queryset = queryset.filter(search_filter)

        # Apply date range filters
        for field in self.date_filter_fields:
            date_from = request.GET.get(f"{field}_from")
            date_to = request.GET.get(f"{field}_to")

            if date_from:
                queryset = queryset.filter(**{f"{field}__gte": date_from})
            if date_to:
                queryset = queryset.filter(**{f"{field}__lte": date_to})

        return queryset


# =============================================================================
# ADMIN MIXINS
# =============================================================================

class ReadOnlyAdminMixin:
    """
    Mixin that makes Django admin interface read-only.

    This mixin disables add, change, and delete permissions in the admin
    interface, making it suitable for viewing scraped data without modification.
    """

    def has_add_permission(self, request):
        """Disable add permission."""
        return False

    def has_change_permission(self, request, obj=None):
        """Disable change permission."""
        return False

    def has_delete_permission(self, request, obj=None):
        """Disable delete permission."""
        return False


class ExportAdminMixin:
    """
    Mixin that adds export functionality to Django admin.

    This mixin adds actions to export selected records in various formats
    including CSV, JSON, and Excel.
    """

    actions = ['export_as_csv', 'export_as_json']

    def export_as_csv(self, request, queryset):
        """Export selected records as CSV."""
        import csv
        from django.http import HttpResponse

        meta = self.model._meta
        field_names = [field.name for field in meta.fields]

        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename={meta.object_name}.csv'

        writer = csv.writer(response)
        writer.writerow(field_names)

        for obj in queryset:
            row = []
            for field in field_names:
                value = getattr(obj, field)
                if callable(value):
                    value = value()
                row.append(str(value) if value is not None else '')
            writer.writerow(row)