"""
Models for scraping management and job tracking.

This module defines the database models used for managing web scraping operations
across different car listing platforms. It includes platform configurations,
job tracking, and raw data storage before processing.

Models:
    Platform: Configuration and metadata for each scraping platform
    ScrapingJob: Tracks individual scraping job execution and results
    RawCarData: Stores raw extracted data before processing into Car models
"""

import hashlib
import json
import logging
from typing import List

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.common.models import (MetadataMixin, SlugMixin, StatusChoices,
                                TimeStampedModel)

logger = logging.getLogger(__name__)

class Platform(TimeStampedModel, SlugMixin, MetadataMixin):
    """
    Represents a car listing platform that can be scraped.

    This model stores configuration and metadata for each platform,
    including scraping methods, rate limiting settings, and performance statistics.
    The platform configuration drives how scrapers operate for each source.

    Fields:
        name (CharField): Human-readable platform name
        slug (SlugField): URL-friendly identifier (inherited from SlugMixin)
        base_url (URLField): Base URL for the platform
        scraping_method (CharField): Technical method used for scraping
        is_active (BooleanField): Whether scraping is enabled
        Configuration fields for scraping behavior
        Statistics fields for performance tracking
    """

    class ScrapingMethod(models.TextChoices):
        """Available scraping methods for different platforms."""
        SELENIUM = 'selenium', 'Selenium WebDriver'
        REQUESTS = 'requests', 'HTTP Requests'
        API_DIRECT = 'api_direct', 'Direct API Access'

    # Basic platform information
    name = models.CharField(
        max_length=100,
        unique=True,
        help_text="Platform name (e.g., 'Dubizzle', 'OpenSooq')"
    )

    base_url = models.URLField(
        help_text="Base URL for the platform (e.g., 'https://www.dubizzle.com.om')"
    )

    scraping_method = models.CharField(
        max_length=20,
        choices=ScrapingMethod.choices,
        help_text="Technical method used to scrape this platform"
    )

    is_active = models.BooleanField(
        default=True,
        help_text="Whether scraping is currently enabled for this platform"
    )

    # Scraping configuration settings
    max_pages_per_run = models.PositiveIntegerField(
        default=5,
        validators=[MinValueValidator(1), MaxValueValidator(50)],
        help_text="Maximum pages to scrape in a single run"
    )

    max_cars_per_page = models.PositiveIntegerField(
        default=20,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
        help_text="Maximum cars to process per page"
    )

    delay_between_requests = models.FloatField(
        default=2.0,
        validators=[MinValueValidator(0.1), MaxValueValidator(30.0)],
        help_text="Delay in seconds between HTTP requests"
    )

    request_timeout = models.PositiveIntegerField(
        default=30,
        validators=[MinValueValidator(5), MaxValueValidator(300)],
        help_text="HTTP request timeout in seconds"
    )

    max_retries = models.PositiveIntegerField(
        default=3,
        validators=[MinValueValidator(1), MaxValueValidator(10)],
        help_text="Maximum retry attempts for failed requests"
    )

    # Platform-specific settings stored as JSON
    scraper_config = models.JSONField(
        default=dict,
        blank=True,
        help_text="Platform-specific scraper configuration (JSON)"
    )

    # Performance and quality statistics
    total_scraping_runs = models.PositiveIntegerField(
        default=0,
        help_text="Total number of scraping runs executed"
    )

    successful_runs = models.PositiveIntegerField(
        default=0,
        help_text="Number of successful scraping runs"
    )

    total_cars_scraped = models.PositiveIntegerField(
        default=0,
        help_text="Total number of cars scraped from this platform"
    )

    average_scraping_time = models.FloatField(
        default=0.0,
        validators=[MinValueValidator(0.0)],
        help_text="Average scraping time per run in seconds"
    )

    last_successful_scrape = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp of last successful scraping run"
    )

    data_quality_score = models.FloatField(
        default=0.0,
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)],
        help_text="Data quality score (0-100) based on validation results"
    )

    class Meta:
        verbose_name = "Scraping Platform"
        verbose_name_plural = "Scraping Platforms"
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.get_scraping_method_display()})"

    @property
    def success_rate(self) -> float:
        """Calculate success rate percentage."""
        if self.total_scraping_runs == 0:
            return 0.0
        return (self.successful_runs / self.total_scraping_runs) * 100

    @property
    def is_healthy(self) -> bool:
        """Determine if platform is in healthy state."""
        return (
            self.is_active and
            self.success_rate >= 80.0 and
            self.data_quality_score >= 70.0
        )

    def update_statistics(self, run_successful: bool, duration: float, cars_scraped: int):
        """
        Update platform statistics after a scraping run.

        Args:
            run_successful (bool): Whether the run was successful
            duration (float): Run duration in seconds
            cars_scraped (int): Number of cars scraped in this run
        """
        self.total_scraping_runs += 1
        if run_successful:
            self.successful_runs += 1
            self.last_successful_scrape = timezone.now()

        self.total_cars_scraped += cars_scraped

        # Update average scraping time
        if self.total_scraping_runs == 1:
            self.average_scraping_time = duration
        else:
            self.average_scraping_time = (
                (self.average_scraping_time * (self.total_scraping_runs - 1) + duration)
                / self.total_scraping_runs
            )

        self.save(update_fields=[
            'total_scraping_runs', 'successful_runs', 'total_cars_scraped',
            'average_scraping_time', 'last_successful_scrape'
        ])


class ScrapingJob(TimeStampedModel, MetadataMixin):
    """
    Tracks individual scraping job execution and results.

    This model records the execution details of each scraping operation,
    including parameters, progress, results, and any errors encountered.
    It provides audit trail and performance monitoring capabilities.

    Fields:
        platform (ForeignKey): Platform being scraped
        status (CharField): Current job status
        Execution parameters and timing
        Results and statistics
        Error tracking and debugging info
    """

    platform = models.ForeignKey(
        Platform,
        on_delete=models.CASCADE,
        related_name='scraping_jobs',
        help_text="Platform being scraped in this job"
    )

    status = models.CharField(
        max_length=20,
        choices=StatusChoices.choices,
        default=StatusChoices.PENDING,
        help_text="Current status of the scraping job"
    )

    # Job execution parameters
    start_page = models.PositiveIntegerField(
        default=1,
        help_text="Starting page number for scraping"
    )

    end_page = models.PositiveIntegerField(
        default=5,
        help_text="Ending page number for scraping"
    )

    max_cars_per_page = models.PositiveIntegerField(
        default=20,
        help_text="Maximum cars to process per page"
    )

    # Execution timing
    started_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when job execution started"
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when job execution completed"
    )

    duration_seconds = models.FloatField(
        default=0.0,
        validators=[MinValueValidator(0.0)],
        help_text="Total job execution time in seconds"
    )

    # Results and statistics
    cars_found = models.PositiveIntegerField(
        default=0,
        help_text="Total number of car listings found"
    )

    cars_processed = models.PositiveIntegerField(
        default=0,
        help_text="Number of cars successfully processed"
    )

    cars_saved = models.PositiveIntegerField(
        default=0,
        help_text="Number of cars successfully saved to database"
    )

    pages_scraped = models.PositiveIntegerField(
        default=0,
        help_text="Number of pages successfully scraped"
    )

    errors_count = models.PositiveIntegerField(
        default=0,
        help_text="Total number of errors encountered"
    )

    warnings_count = models.PositiveIntegerField(
        default=0,
        help_text="Total number of warnings generated"
    )

    # Performance metrics
    average_page_time = models.FloatField(
        default=0.0,
        validators=[MinValueValidator(0.0)],
        help_text="Average time per page in seconds"
    )

    cars_per_second = models.FloatField(
        default=0.0,
        validators=[MinValueValidator(0.0)],
        help_text="Processing rate in cars per second"
    )

    # Error and debugging information
    errors = models.JSONField(
        default=list,
        blank=True,
        help_text="List of errors encountered during scraping"
    )

    warnings = models.JSONField(
        default=list,
        blank=True,
        help_text="List of warnings generated during scraping"
    )

    debug_info = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional debugging information"
    )

    class Meta:
        verbose_name = "Scraping Job"
        verbose_name_plural = "Scraping Jobs"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.platform.name} Job #{self.id} ({self.get_status_display()})"

    @property
    def success_rate(self) -> float:
        """Calculate success rate for this job."""
        if self.cars_found == 0:
            return 0.0
        return (self.cars_saved / self.cars_found) * 100

    @property
    def is_running(self) -> bool:
        """Check if job is currently running."""
        return self.status == StatusChoices.PROCESSING

    @property
    def is_completed(self) -> bool:
        """Check if job completed successfully."""
        return self.status == StatusChoices.COMPLETED

    @property
    def is_failed(self) -> bool:
        """Check if job failed."""
        return self.status == StatusChoices.FAILED

    def mark_as_processing(self):
        """Mark job as currently processing."""
        self.status = StatusChoices.PROCESSING
        self.started_at = timezone.now()
        self.save(update_fields=['status', 'started_at'])

    def mark_as_completed(self, cars_found: int = 0, cars_saved: int = 0,
                         pages_scraped: int = 0, errors_count: int = 0,
                         warnings_count: int = 0):
        """Mark job as completed with final statistics."""
        self.status = StatusChoices.COMPLETED
        self.completed_at = timezone.now()

        if self.started_at:
            self.duration_seconds = (self.completed_at - self.started_at).total_seconds()

        self.cars_found = cars_found
        self.cars_saved = cars_saved
        self.pages_scraped = pages_scraped
        self.errors_count = errors_count
        self.warnings_count = warnings_count

        # Calculate performance metrics
        if self.duration_seconds > 0:
            self.cars_per_second = self.cars_found / self.duration_seconds
            if self.pages_scraped > 0:
                self.average_page_time = self.duration_seconds / self.pages_scraped

        self.save(update_fields=[
            'status', 'completed_at', 'duration_seconds', 'cars_found',
            'cars_saved', 'pages_scraped', 'errors_count', 'warnings_count',
            'cars_per_second', 'average_page_time'
        ])

    def mark_as_failed(self, error_message: str):
        """Mark job as failed with error message."""
        self.status = StatusChoices.FAILED
        self.completed_at = timezone.now()

        if self.started_at:
            self.duration_seconds = (self.completed_at - self.started_at).total_seconds()

        self.add_error(error_message)

        self.save(update_fields=[
            'status', 'completed_at', 'duration_seconds',
            'errors', 'errors_count'
        ])

    def add_error(self, error_message: str):
        """
        Add an error message to the job.

        Args:
            error_message (str): Error message to add
        """
        if not isinstance(self.errors, list):
            self.errors = []

        self.errors.append({
            'timestamp': timezone.now().isoformat(),
            'message': error_message
        })

        self.errors_count = len(self.errors)
        self.save(update_fields=['errors', 'errors_count'])

    def add_warning(self, warning_message: str):
        """
        Add a warning message to the job.

        Args:
            warning_message (str): Warning message to add
        """
        if not isinstance(self.warnings, list):
            self.warnings = []

        self.warnings.append({
            'timestamp': timezone.now().isoformat(),
            'message': warning_message
        })

        self.warnings_count = len(self.warnings)
        self.save(update_fields=['warnings', 'warnings_count'])

    def get_performance_summary(self) -> dict:
        """
        Get performance summary for this job.

        Returns:
            dict: Performance metrics and statistics
        """
        return {
            'duration_seconds': self.duration_seconds,
            'cars_per_second': self.cars_per_second,
            'success_rate': self.success_rate,
            'pages_per_minute': (self.pages_scraped * 60) / max(self.duration_seconds, 1),
            'average_page_time': self.average_page_time,
            'error_rate': (self.errors_count / max(self.cars_found, 1)) * 100,
            'efficiency_score': (self.cars_saved / max(self.duration_seconds, 1)) * 100
        }


class RawCarData(TimeStampedModel, MetadataMixin):
    """
    Stores raw car data extracted from scrapers before processing.

    This model acts as a staging area for scraped car data before it's
    validated, cleaned, and converted into structured Car models. It preserves
    the original scraped data for debugging and reprocessing purposes.

    Fields:
        platform (ForeignKey): Source platform
        scraping_job (ForeignKey): Job that extracted this data
        external_id (CharField): Platform-specific car identifier
        listing_url (URLField): Original listing URL
        raw_data (JSONField): Complete extracted data
        Processing status and quality metrics
    """

    platform = models.ForeignKey(
        Platform,
        on_delete=models.CASCADE,
        related_name='raw_car_data',
        help_text="Platform where this car data was scraped from"
    )

    scraping_job = models.ForeignKey(
        ScrapingJob,
        on_delete=models.CASCADE,
        related_name='raw_data',
        null=True,
        blank=True,
        help_text="Scraping job that extracted this data"
    )

    # Platform-specific identifiers
    external_id = models.CharField(
        max_length=200,
        help_text="Car identifier from the source platform"
    )

    listing_url = models.URLField(
        max_length=500,
        help_text="Complete URL of the original car listing"
    )

    # Raw extracted data storage
    raw_data = models.JSONField(
        help_text="Complete raw data as extracted from the scraper"
    )

    extracted_fields = models.JSONField(
        default=dict,
        help_text="Key fields extracted and normalized from raw data"
    )

    # Processing status tracking
    is_processed = models.BooleanField(
        default=False,
        help_text="Whether this raw data has been processed into a Car model"
    )

    processed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when this data was processed"
    )

    processing_attempts = models.PositiveIntegerField(
        default=0,
        help_text="Number of times processing was attempted"
    )

    last_processing_error = models.TextField(
        blank=True,
        help_text="Last error message from processing attempt"
    )

    # Data quality metrics
    data_quality_score = models.FloatField(
        default=0.0,
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)],
        help_text="Data quality score (0-100) based on completeness and validation"
    )

    has_required_fields = models.BooleanField(
        default=False,
        help_text="Whether all required fields are present"
    )

    validation_errors = models.JSONField(
        default=list,
        blank=True,
        help_text="List of validation errors found in the data"
    )

    # Data fingerprint for duplicate detection
    data_hash = models.CharField(
        max_length=64,
        db_index=True,
        help_text="SHA-256 hash of key fields for duplicate detection"
    )

    class Meta:
        verbose_name = "Raw Car Data"
        verbose_name_plural = "Raw Car Data"
        ordering = ['-created_at']
        unique_together = ['platform', 'external_id']
        indexes = [
            models.Index(fields=['platform', 'external_id'], name='raw_platform_external_idx'),
            models.Index(fields=['is_processed', '-created_at'], name='raw_processed_created_idx'),
            models.Index(fields=['data_quality_score'], name='raw_quality_score_idx'),
            models.Index(fields=['-created_at'], name='raw_created_at_idx'),
        ]

    def __str__(self):
        title = self.extracted_fields.get('title', 'Unknown')
        return f"{self.platform.name} - {title[:50]}"

    def save(self, *args, **kwargs):
        """Override save to generate data hash and trigger processing."""
        if not self.data_hash:
            self.data_hash = self.generate_data_hash()

        is_new = self.pk is None
        super().save(*args, **kwargs)

        # Trigger automatic processing for new records
        if is_new:
            self._trigger_automatic_processing()

    def _trigger_automatic_processing(self):
        """Trigger automatic processing of raw data to Car model."""
        try:
            from apps.cars.services.car_data_processor import CarDataProcessor
            processor = CarDataProcessor()
            car = processor.process_raw_data(self)

            if car:
                logger.info(f"Auto-processed raw data {self.id} -> Car {car.id}")
            else:
                logger.warning(f"Auto-processing failed for raw data {self.id}")

        except Exception as e:
            logger.error(f"Auto-processing error for raw data {self.id}: {e}")

    def generate_data_hash(self) -> str:
        """
        Generate SHA-256 hash of key fields for duplicate detection.

        Returns:
            str: SHA-256 hash of key data fields
        """
        # Extract key fields for hashing
        key_fields = {
            'platform': self.platform_id,
            'external_id': self.external_id,
            'title': self.extracted_fields.get('title', ''),
            'price': self.extracted_fields.get('price', ''),
            'year': self.extracted_fields.get('year', ''),
            'brand': self.extracted_fields.get('brand', ''),
            'model': self.extracted_fields.get('model', ''),
        }

        # Create hash from sorted key fields
        data_string = json.dumps(key_fields, sort_keys=True)
        return hashlib.sha256(data_string.encode()).hexdigest()

    def mark_as_processed(self, success: bool = True, error_message: str = ''):
        """
        Mark this raw data as processed.

        Args:
            success (bool): Whether processing was successful
            error_message (str): Error message if processing failed
        """
        self.processing_attempts += 1

        if success:
            self.is_processed = True
            self.processed_at = timezone.now()
            self.last_processing_error = ''
        else:
            self.last_processing_error = error_message

        self.save(update_fields=[
            'is_processed', 'processed_at', 'processing_attempts',
            'last_processing_error'
        ])

    def calculate_quality_score(self) -> float:
        """
        Calculate data quality score based on field completeness and validation.

        Returns:
            float: Quality score between 0-100
        """
        score = 0.0
        max_score = 100.0

        # Required fields (40 points)
        required_fields = ['title', 'price', 'brand']
        present_required = sum(1 for field in required_fields
                             if self.extracted_fields.get(field))
        score += (present_required / len(required_fields)) * 40

        # Optional important fields (30 points)
        important_fields = ['model', 'year', 'mileage', 'description', 'images']
        present_important = sum(1 for field in important_fields
                              if self.extracted_fields.get(field))
        score += (present_important / len(important_fields)) * 30

        # Contact information (20 points)
        contact_fields = ['phone_number', 'location']
        present_contact = sum(1 for field in contact_fields
                            if self.extracted_fields.get(field))
        score += (present_contact / len(contact_fields)) * 20

        # Validation errors penalty (10 points)
        if not self.validation_errors:
            score += 10
        else:
            # Reduce score based on number of validation errors
            error_count = len(self.validation_errors)
            penalty = min(error_count * 2, 10)  # Max 10 point penalty
            score += max(0, 10 - penalty)

        return min(score, max_score)

    def update_quality_score(self):
        """Update the data quality score and save."""
        self.data_quality_score = self.calculate_quality_score()

        # Update has_required_fields flag
        required_fields = ['title', 'price', 'brand']
        self.has_required_fields = all(
            self.extracted_fields.get(field) for field in required_fields
        )

        self.save(update_fields=['data_quality_score', 'has_required_fields'])

    def get_duplicate_candidates(self):
        """
        Get potential duplicate raw data entries.

        Returns:
            QuerySet: Other RawCarData entries that might be duplicates
        """
        return RawCarData.objects.filter(
            data_hash=self.data_hash
        ).exclude(id=self.id)

    def extract_key_fields(self) -> dict:
        """
        Extract and return key fields from raw data.

        Returns:
            dict: Dictionary containing extracted key fields
        """
        if self.extracted_fields:
            return self.extracted_fields

        # If extracted_fields is empty, try to extract from raw_data
        # This is a fallback mechanism
        key_fields = {}

        if isinstance(self.raw_data, dict):
            # Map common field names
            field_mapping = {
                'title': ['title', 'name', 'listing_title'],
                'price': ['price', 'asking_price', 'cost'],
                'brand': ['brand', 'make', 'manufacturer'],
                'model': ['model', 'car_model'],
                'year': ['year', 'model_year'],
                'mileage': ['mileage', 'kilometers', 'km'],
                'description': ['description', 'details'],
                'phone_number': ['phone', 'phone_number', 'contact', 'contact_phone'],
                'location': ['location', 'city', 'area'],
                'images': ['images', 'photos', 'image_urls']
            }

            for target_field, source_fields in field_mapping.items():
                for source_field in source_fields:
                    if source_field in self.raw_data and self.raw_data[source_field]:
                        key_fields[target_field] = self.raw_data[source_field]
                        break

        return key_fields

    def mark_processing_failed(self, errors: List[str]):
        """Mark raw data as failed processing with error details."""
        self.processing_attempts += 1
        self.last_processing_error = '\n'.join(errors)
        self.save(update_fields=['processing_attempts', 'last_processing_error'])
