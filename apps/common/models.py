"""
Common base models and mixins for the carscraperpro project.

This module provides reusable model classes, mixins, and utilities that can be
inherited by other apps in the project. It includes base models for common
patterns like timestamping, status tracking, and metadata storage.

Classes:
    StatusChoices: Common status choices for models
    TimeStampedModel: Abstract model with created/updated timestamps
    SlugMixin: Mixin for models that need URL-friendly slugs
    MetadataMixin: Mixin for models that store JSON metadata
    SoftDeleteMixin: Mixin for models that support soft deletion
    AuditMixin: Mixin for tracking model changes
"""

import json
from django.db import models
from django.utils import timezone
from django.utils.text import slugify
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.contrib.postgres.fields import JSONField


class StatusChoices(models.TextChoices):
    """
    Common status choices used across multiple models in the application.

    This provides a standardized set of status values that can be used
    for various entities like scraping jobs, car listings, processing tasks, etc.
    """
    PENDING = 'pending', 'Pending'
    PROCESSING = 'processing', 'Processing'
    COMPLETED = 'completed', 'Completed'
    FAILED = 'failed', 'Failed'
    CANCELLED = 'cancelled', 'Cancelled'
    ACTIVE = 'active', 'Active'
    INACTIVE = 'inactive', 'Inactive'
    DRAFT = 'draft', 'Draft'
    PUBLISHED = 'published', 'Published'
    ARCHIVED = 'archived', 'Archived'


class TimeStampedModel(models.Model):
    """
    Abstract base model that adds timestamp fields for creation and modification.

    This model provides created_at and updated_at fields that are automatically
    managed. All other models that need timestamping should inherit from this.

    Fields:
        created_at (DateTimeField): Timestamp when record was created
        updated_at (DateTimeField): Timestamp when record was last modified
    """

    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text="Timestamp when the record was created"
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        help_text="Timestamp when the record was last updated"
    )

    class Meta:
        abstract = True
        ordering = ['-created_at']

    def get_age_in_days(self) -> int:
        """Get the age of the record in days."""
        if not self.created_at:
            return 0

        age_delta = timezone.now() - self.created_at
        return age_delta.days

    def get_time_since_update_in_hours(self) -> float:
        """Get hours since last update."""
        if not self.updated_at:
            return 0.0

        time_delta = timezone.now() - self.updated_at
        return time_delta.total_seconds() / 3600


class SlugMixin(models.Model):
    """
    Mixin that adds a slug field with automatic generation from a name field.

    This mixin provides a slug field that can be used for URL-friendly
    identifiers. The slug is automatically generated from the 'name' field
    when the model is saved.

    Fields:
        slug (SlugField): URL-friendly identifier
    """

    slug = models.SlugField(
        max_length=100,
        unique=True,
        blank=True,
        help_text="URL-friendly identifier (auto-generated from name)"
    )

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        """Override save to auto-generate slug from name field."""
        if not self.slug and hasattr(self, 'name') and self.name:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1

            # Ensure slug is unique
            while self.__class__.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1

            self.slug = slug

        super().save(*args, **kwargs)

    def get_absolute_url(self):
        """Get URL using slug. Override in child models."""
        return f"/{self._meta.model_name}/{self.slug}/"


class MetadataMixin(models.Model):
    """
    Mixin that adds a JSON metadata field for storing flexible data.

    This mixin provides a JSON field that can store arbitrary metadata
    about the model instance. Useful for storing configuration, settings,
    or other flexible data that doesn't warrant separate fields.

    Fields:
        metadata (JSONField): JSON field for storing arbitrary metadata
    """

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="JSON field for storing arbitrary metadata"
    )

    class Meta:
        abstract = True

    def set_metadata(self, key: str, value, save: bool = False) -> None:
        """
        Set a metadata key-value pair.

        Args:
            key (str): Metadata key
            value: Value to store (must be JSON serializable)
            save (bool): Whether to save the model after setting
        """
        if not isinstance(self.metadata, dict):
            self.metadata = {}

        self.metadata[key] = value

        if save:
            self.save(update_fields=['metadata'])

    def get_metadata(self, key: str, default=None):
        """
        Get a metadata value by key.

        Args:
            key (str): Metadata key
            default: Default value if key not found

        Returns:
            Metadata value or default
        """
        if not isinstance(self.metadata, dict):
            return default

        return self.metadata.get(key, default)

    def has_metadata(self, key: str) -> bool:
        """Check if a metadata key exists."""
        return isinstance(self.metadata, dict) and key in self.metadata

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


class SoftDeleteMixin(models.Model):
    """
    Mixin that adds soft deletion capability to models.

    Instead of actually deleting records from the database, this mixin
    marks them as deleted with a timestamp. Provides methods to restore
    deleted records and query only non-deleted records.

    Fields:
        deleted_at (DateTimeField): Timestamp when record was soft deleted
        is_deleted (BooleanField): Flag indicating if record is deleted
    """

    deleted_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the record was soft deleted"
    )

    is_deleted = models.BooleanField(
        default=False,
        help_text="Flag indicating if the record is soft deleted"
    )

    class Meta:
        abstract = True

    def soft_delete(self, save: bool = True) -> None:
        """Mark the record as deleted."""
        self.is_deleted = True
        self.deleted_at = timezone.now()

        if save:
            self.save(update_fields=['is_deleted', 'deleted_at'])

    def restore(self, save: bool = True) -> None:
        """Restore a soft deleted record."""
        self.is_deleted = False
        self.deleted_at = None

        if save:
            self.save(update_fields=['is_deleted', 'deleted_at'])

    @property
    def is_active(self) -> bool:
        """Check if record is active (not soft deleted)."""
        return not self.is_deleted


class SoftDeleteManager(models.Manager):
    """
    Custom manager for models with soft deletion.

    This manager automatically filters out soft deleted records from
    all queries unless explicitly requested.
    """

    def get_queryset(self):
        """Override to exclude soft deleted records by default."""
        return super().get_queryset().filter(is_deleted=False)

    def with_deleted(self):
        """Get queryset including soft deleted records."""
        return super().get_queryset()

    def only_deleted(self):
        """Get queryset with only soft deleted records."""
        return super().get_queryset().filter(is_deleted=True)


class AuditMixin(models.Model):
    """
    Mixin that adds audit fields for tracking who created/modified records.

    This mixin adds fields to track which user created and last modified
    a record, along with timestamps. Useful for maintaining audit trails.

    Fields:
        created_by (ForeignKey): User who created the record
        updated_by (ForeignKey): User who last updated the record
    """

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(app_label)s_%(class)s_created",
        help_text="User who created this record"
    )

    updated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(app_label)s_%(class)s_updated",
        help_text="User who last updated this record"
    )

    class Meta:
        abstract = True

    def set_created_by(self, user: User, save: bool = False) -> None:
        """Set the created_by field."""
        self.created_by = user

        if save:
            self.save(update_fields=['created_by'])

    def set_updated_by(self, user: User, save: bool = False) -> None:
        """Set the updated_by field."""
        self.updated_by = user

        if save:
            self.save(update_fields=['updated_by'])


class BaseModel(TimeStampedModel, MetadataMixin, SoftDeleteMixin):
    """
    Base model that combines common mixins for most use cases.

    This model combines timestamping, metadata storage, and soft deletion
    capabilities. Most models in the application should inherit from this
    unless they have specific requirements.

    Inherits:
        TimeStampedModel: Automatic timestamping
        MetadataMixin: JSON metadata storage
        SoftDeleteMixin: Soft deletion capability
    """

    # Use the soft delete manager by default
    objects = SoftDeleteManager()
    all_objects = models.Manager()  # Manager that includes deleted records

    class Meta:
        abstract = True

    def __str__(self):
        """Default string representation."""
        if hasattr(self, 'name'):
            return str(self.name)
        elif hasattr(self, 'title'):
            return str(self.title)
        else:
            return f"{self._meta.verbose_name} #{self.pk}"

    def clean(self):
        """Override clean for model-level validation."""
        super().clean()

        # Add any common validation logic here
        if hasattr(self, 'name') and self.name:
            self.name = self.name.strip()

        if hasattr(self, 'title') and self.title:
            self.title = self.title.strip()

    def save(self, *args, **kwargs):
        """Override save to call full_clean before saving."""
        self.full_clean()
        super().save(*args, **kwargs)


class CounterMixin(models.Model):
    """
    Mixin that provides counter functionality for related objects.

    This mixin adds fields to track counts of related objects and provides
    methods to update these counts efficiently. Useful for models that need
    to maintain aggregate counts for performance optimization.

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
        help_text="Count of active (non-deleted) related objects"
    )

    class Meta:
        abstract = True

    def update_counts(self, save: bool = True) -> None:
        """
        Update counter fields based on actual counts.

        This method should be overridden in child models to provide
        specific counting logic for related objects.

        Args:
            save (bool): Whether to save the model after updating counts
        """
        # Default implementation - child classes should override
        if hasattr(self, 'get_count_queryset'):
            queryset = self.get_count_queryset()
            self.total_count = queryset.count()

            # Count active items if the related model has is_active field
            try:
                self.active_count = queryset.filter(is_available=True).count()
            except AttributeError:
                try:
                    self.active_count = queryset.filter(is_deleted=False).count()
                except AttributeError:
                    self.active_count = self.total_count

        if save:
            self.save(update_fields=['total_count', 'active_count'])

    def increment_count(self, field_name: str = 'total_count', save: bool = True) -> None:
        """
        Increment a counter field.

        Args:
            field_name (str): Name of the counter field to increment
            save (bool): Whether to save after incrementing
        """
        current_value = getattr(self, field_name, 0)
        setattr(self, field_name, current_value + 1)

        if save:
            self.save(update_fields=[field_name])

    def decrement_count(self, field_name: str = 'total_count', save: bool = True) -> None:
        """
        Decrement a counter field (minimum value is 0).

        Args:
            field_name (str): Name of the counter field to decrement
            save (bool): Whether to save after decrementing
        """
        current_value = getattr(self, field_name, 0)
        new_value = max(0, current_value - 1)
        setattr(self, field_name, new_value)

        if save:
            self.save(update_fields=[field_name])

    def get_count_queryset(self):
        """
        Return the queryset to count for this model.

        This method should be overridden in child models to specify
        which related objects should be counted.

        Returns:
            QuerySet: Queryset of objects to count
        """
        # Default implementation - should be overridden
        return self.__class__.objects.none()