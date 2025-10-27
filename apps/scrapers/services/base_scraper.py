"""
Base scraper class providing common functionality for all platform scrapers.

This module defines the abstract base class and common infrastructure for all
car listing scrapers. It provides standardized interfaces, configuration management,
error handling, and result tracking that all platform-specific scrapers inherit.

Classes:
    ScrapingConfig: Configuration dataclass for scraper parameters
    ScrapingResult: Results dataclass for tracking scraping outcomes
    BaseScraper: Abstract base class for all platform scrapers

The base scraper handles:
- Common initialization and cleanup patterns
- Standardized error handling and logging
- Data validation and quality checks
- Performance monitoring and statistics
- Database integration for job tracking
"""

import hashlib
import json
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Generator, List, Optional, Tuple

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from apps.common.exceptions import (ParsingError, RateLimitExceededError,
                                    ScrapingError, ScrapingTimeoutError,
                                    ValidationError)
from apps.common.utils import (clean_text, get_random_delay,
                               get_random_user_agent, retry_with_backoff)
from apps.common.validators import CarDataValidator

from ..models import Platform, RawCarData, ScrapingJob


@dataclass
class ScrapingConfig:
    """
    Configuration parameters for scraper execution.

    This dataclass encapsulates all configuration needed to run a scraper,
    including platform details, rate limiting, timeouts, and behavior settings.

    Attributes:
        platform_name (str): Name of the platform being scraped
        base_url (str): Base URL for the platform
        max_pages (int): Maximum pages to scrape in one run
        max_cars_per_page (int): Maximum cars to process per page
        delay_between_requests (float): Delay between HTTP requests in seconds
        request_timeout (int): HTTP request timeout in seconds
        max_retries (int): Maximum retry attempts for failed requests
        user_agent (str): User agent string for HTTP requests
        enable_javascript (bool): Whether to enable JavaScript execution
        headless_mode (bool): Whether to run browser in headless mode
        use_proxy (bool): Whether to use proxy for requests
        validate_ssl (bool): Whether to validate SSL certificates
    """

    platform_name: str
    base_url: str
    max_pages: int = 5
    max_cars_per_page: int = 20
    delay_between_requests: float = 2.0
    request_timeout: int = 30
    max_retries: int = 3
    user_agent: Optional[str] = None
    enable_javascript: bool = True
    headless_mode: bool = True
    use_proxy: bool = False
    validate_ssl: bool = True

    def __post_init__(self):
        """Set default user agent if not provided."""
        if not self.user_agent:
            self.user_agent = get_random_user_agent()

    @classmethod
    def from_platform(cls, platform: Platform) -> 'ScrapingConfig':
        """
        Create configuration from Platform model instance.

        Args:
            platform (Platform): Platform model instance

        Returns:
            ScrapingConfig: Configuration object
        """
        return cls(
            platform_name=platform.name,
            base_url=platform.base_url,
            max_pages=platform.max_pages_per_run,
            max_cars_per_page=platform.max_cars_per_page,
            delay_between_requests=platform.delay_between_requests,
            request_timeout=platform.request_timeout,
            max_retries=platform.max_retries,
            headless_mode=getattr(settings, 'SELENIUM_HEADLESS', True),
        )


@dataclass
class ScrapingResult:
    """
    Results and statistics from a scraping operation.

    This dataclass tracks all metrics and outcomes from a scraping job,
    including success/failure counts, timing information, and error details.

    Attributes:
        start_time (datetime): When scraping started
        end_time (datetime): When scraping completed
        pages_scraped (int): Number of pages successfully processed
        cars_found (int): Total cars discovered
        cars_processed(int) : Total cars processed
        cars_saved (int): Cars successfully saved to database
        errors (List[str]): List of error messages
        warnings (List[str]): List of warning messages
        performance_metrics (Dict): Performance statistics
    """

    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    pages_scraped: int = 0
    cars_found: int = 0
    cars_processed: int = 0
    cars_saved: int = 0
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    performance_metrics: Dict[str, Any] = field(default_factory=dict)

    @property
    def duration(self) -> float:
        """Calculate scraping duration in seconds."""
        if not self.start_time or not self.end_time:
            return 0.0
        return (self.end_time - self.start_time).total_seconds()

    @property
    def success_rate(self) -> float:
        """Calculate success rate percentage."""
        if self.cars_found == 0:
            return 0.0
        return (self.cars_saved / self.cars_found) * 100

    @property
    def cars_per_second(self) -> float:
        """Calculate processing rate."""
        if self.duration == 0:
            return 0.0
        return self.cars_saved / self.duration

    def add_error(self, error_message: str):
        """Add error message to results."""
        self.errors.append(f"{timezone.now().isoformat()}: {error_message}")

    def add_warning(self, warning_message: str):
        """Add warning message to results."""
        self.warnings.append(f"{timezone.now().isoformat()}: {warning_message}")

    def finalize(self):
        """Finalize results and calculate performance metrics."""
        self.end_time = timezone.now()

        self.performance_metrics = {
            'duration_seconds': self.duration,
            'success_rate_percent': self.success_rate,
            'cars_per_second': self.cars_per_second,
            'pages_per_minute': (self.pages_scraped * 60) / max(self.duration, 1),
            'error_count': len(self.errors),
            'warning_count': len(self.warnings),
        }

    def to_dict(self) -> Dict[str, Any]:
        """Convert results to dictionary for serialization."""
        return {
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'pages_scraped': self.pages_scraped,
            'cars_found': self.cars_found,
            'cars_saved': self.cars_saved,
            'errors': self.errors,
            'warnings': self.warnings,
            'performance_metrics': self.performance_metrics,
        }


class BaseScraper(ABC):
    """
    Abstract base class for all platform scrapers.

    This class provides the common interface and shared functionality
    that all platform-specific scrapers must implement. It handles
    common patterns like initialization, cleanup, error handling,
    and result tracking.

    Subclasses must implement:
        - initialize(): Setup scraper resources
        - cleanup(): Clean up scraper resources
        - extract_listing_urls(): Get car listing URLs from search pages
        - extract_car_data(): Extract data from individual car listings

    The base class provides:
        - Configuration management
        - Error handling and retry logic
        - Database integration for job tracking
        - Performance monitoring
        - Data validation
    """

    def __init__(self, config: ScrapingConfig):
        """
        Initialize base scraper with configuration.

        Args:
            config (ScrapingConfig): Scraper configuration
        """
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        self.result = ScrapingResult()
        self.start_time = None
        self.platform = None
        self.validator = CarDataValidator()

        # Initialize platform from database
        try:
            self.platform = Platform.objects.get(
                name__iexact=self.config.platform_name
            )
        except Platform.DoesNotExist:
            self.logger.warning(
                f"Platform '{self.config.platform_name}' not found in database. "
                "Creating default platform entry."
            )
            self.platform = self._create_default_platform()

    def _create_default_platform(self) -> Platform:
        """Create default platform entry in database."""
        return Platform.objects.create(
            name=self.config.platform_name,
            base_url=self.config.base_url,
            scraping_method=Platform.ScrapingMethod.SELENIUM,
            max_pages_per_run=self.config.max_pages,
            max_cars_per_page=self.config.max_cars_per_page,
            delay_between_requests=self.config.delay_between_requests,
            request_timeout=self.config.request_timeout,
            max_retries=self.config.max_retries,
        )

    @abstractmethod
    def initialize(self) -> None:
        """
        Initialize scraper resources.

        This method must be implemented by subclasses to set up any
        resources needed for scraping (browser instances, HTTP sessions,
        authentication, etc.).

        Raises:
            ScrapingError: If initialization fails
        """
        pass

    @abstractmethod
    def cleanup(self) -> None:
        """
        Clean up scraper resources.

        This method must be implemented by subclasses to properly
        clean up any resources allocated during initialization
        (close browsers, sessions, files, etc.).
        """
        pass

    @abstractmethod
    def extract_listing_urls(self, page_num: int) -> List[str]:
        """
        Extract car listing URLs from a search results page.

        This method must be implemented by subclasses to extract
        individual car listing URLs from a page of search results.

        Args:
            page_num (int): Page number to scrape (1-based)

        Returns:
            List[str]: List of car listing URLs found on the page

        Raises:
            ScrapingError: If page cannot be accessed or parsed
        """
        pass

    @abstractmethod
    def extract_car_data(self, listing_url: str) -> Optional[Dict[str, Any]]:
        """
        Extract complete car data from a listing page.

        This method must be implemented by subclasses to extract
        all available car information from an individual listing page.

        Args:
            listing_url (str): URL of the car listing page

        Returns:
            Optional[Dict[str, Any]]: Dictionary containing car data,
                                   or None if extraction failed

        Raises:
            ScrapingError: If listing cannot be accessed or parsed
        """
        pass

    def run_scraping(self, job_id: Optional[int] = None) -> ScrapingResult:
        """
        Main method to execute the complete scraping process.

        This method orchestrates the entire scraping workflow:
        1. Initialize resources
        2. Process pages sequentially
        3. Extract and save car data
        4. Handle errors and cleanup
        5. Return results

        Args:
            job_id (Optional[int]): ID of existing ScrapingJob to update

        Returns:
            ScrapingResult: Complete results of the scraping operation

        Raises:
            ScrapingError: If scraping fails critically
        """
        self.result.start_time = timezone.now()
        self.start_time = time.time()
        job = None

        try:
            # Get or create scraping job for tracking
            job = self._get_or_create_job(job_id)
            job.mark_as_processing()

            self.logger.info(
                f"Starting scraping for {self.platform.name} "
                f"(Job ID: {job.id}, Pages: {self.config.max_pages})"
            )

            # Initialize scraper resources
            self.initialize()
            self.logger.info("Scraper initialization completed")

            # Process pages sequentially
            for page_num in range(1, self.config.max_pages + 1):
                self.logger.info(f"Processing page {page_num}/{self.config.max_pages}")

                try:
                    self._process_page(page_num, job)
                    self.result.pages_scraped += 1

                except Exception as e:
                    error_msg = f"Failed to process page {page_num}: {str(e)}"
                    self.logger.error(error_msg, exc_info=True)
                    self.result.add_error(error_msg)

                    # Continue with next page unless too many errors
                    if len(self.result.errors) >= 5:
                        self.logger.error("Too many page errors, stopping scraping")
                        break

                # Rate limiting between pages
                if page_num < self.config.max_pages:
                    delay = get_random_delay(
                        self.config.delay_between_requests,
                        self.config.delay_between_requests + 1.0
                    )
                    self.logger.debug(f"Waiting {delay:.2f} seconds before next page")
                    time.sleep(delay)

            # Finalize results
            self.result.finalize()

            # Update job as completed
            job.mark_as_completed(
                cars_found=self.result.cars_found,
                cars_saved=self.result.cars_saved,
                pages_scraped=self.result.pages_scraped,
                errors_count=len(self.result.errors),
                warnings_count=len(self.result.warnings)
            )

            # Update platform statistics
            self._update_platform_statistics()

            self.logger.info(
                f"Scraping completed successfully. "
                f"Pages: {self.result.pages_scraped}, "
                f"Cars found: {self.result.cars_found}, "
                f"Cars saved: {self.result.cars_saved}, "
                f"Duration: {self.result.duration:.2f}s"
            )

        except Exception as e:
            error_msg = f"Critical scraping error: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            self.result.add_error(error_msg)

            if job:
                job.mark_as_failed(error_msg)

            # Update platform statistics for failed run
            self._update_platform_statistics(success=False)

            raise ScrapingError(error_msg, platform=self.config.platform_name)

        finally:
            # Always cleanup resources
            try:
                self.cleanup()
                self.logger.info("Scraper cleanup completed")
            except Exception as e:
                self.logger.warning(f"Error during cleanup: {e}")

        return self.result

    def _process_page(self, page_num: int, job: ScrapingJob):
        """
        Process page   
        """
        self.logger.info("\n" + "=" * 80)
        self.logger.info(f" PROCESSING PAGE {page_num}")
        self.logger.info("=" * 80)

        page_start_time = time.time()

        try:
            # 1.  URL
            self.logger.info(f"\n Step 1: Extracting listing URLs from page {page_num}")
            listing_urls = self.extract_listing_urls(page_num)

            self.logger.info(f"   - URLs found: {len(listing_urls)}")
            if listing_urls:
                self.logger.info(f"   - First URL: {listing_urls[0][:100]}")
                self.logger.info(f"   - URLs to process: {min(len(listing_urls), self.config.max_cars_per_page)}")

            if not listing_urls:
                self.logger.warning(f"  No listing URLs found on page {page_num}")
                return

            # 2.   listing
            self.logger.info(f"\n Step 2: Processing listings")
            cars_processed = 0
            cars_saved = 0

            for i, listing_url in enumerate(listing_urls[:self.config.max_cars_per_page]):
                self.logger.info(f"\n   --- Listing {i + 1}/{len(listing_urls[:self.config.max_cars_per_page])} ---")
                self.logger.info(f"   URL: {listing_url[:100]}")

                try:
                    #  
                    self.logger.info(f"    Extracting car data...")
                    car_data = self.extract_car_data(listing_url)

                    if car_data:
                        self.logger.info(f"    Data extracted successfully")
                        self.logger.info(f"      - Fields: {len(car_data)}")
                        self.logger.info(f"      - Keys: {list(car_data.keys())[:5]}...")
                        self.result.cars_found += 1
                        cars_processed += 1

                        # 
                        self.logger.info(f"    Saving to database...")
                        if self._save_raw_car_data(car_data, job):
                            self.logger.info(f"    Saved successfully")
                            self.result.cars_saved += 1
                            cars_saved += 1
                        else:
                            self.logger.error(f"    Save failed")
                    else:
                        self.logger.error(f"    No data extracted")

                except Exception as e:
                    self.logger.error(f"    Error processing listing: {e}")
                    import traceback
                    self.logger.error(f"   Traceback: {traceback.format_exc()}")

                # Delay
                if i < len(listing_urls) - 1:
                    delay = 0.5
                    time.sleep(delay)

            # 3.  
            page_duration = time.time() - page_start_time
            self.logger.info(f"\n" + "-" * 80)
            self.logger.info(f" Page {page_num} Summary:")
            self.logger.info(f"   - Duration: {page_duration:.2f}s")
            self.logger.info(f"   - Listings found: {len(listing_urls)}")
            self.logger.info(f"   - Listings processed: {cars_processed}")
            self.logger.info(f"   - Successfully saved: {cars_saved}")
            self.logger.info(f"   - Failed: {cars_processed - cars_saved}")
            self.logger.info("-" * 80)

        except Exception as e:
            self.logger.error(f"\n Critical error on page {page_num}: {e}")
            import traceback
            self.logger.error(f"Traceback:\n{traceback.format_exc()}")
            raise

    def _clean_data_for_json(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Clean data to make it JSON serializable."""
        import datetime

        def clean_value(value):
            if isinstance(value, datetime.datetime):
                return value.isoformat()
            elif isinstance(value, datetime.date):
                return value.isoformat()
            elif isinstance(value, dict):
                return {k: clean_value(v) for k, v in value.items()}
            elif isinstance(value, list):
                return [clean_value(v) for v in value]
            else:
                return value

        return {k: clean_value(v) for k, v in data.items()}

    def _extract_key_fields(self, car_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract key fields from raw car data for quick access.

        Args:
            car_data (Dict[str, Any]): Raw car data

        Returns:
            Dict[str, Any]: Extracted key fields
        """
        key_fields = {}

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
                if source_field in car_data and car_data[source_field]:
                    key_fields[target_field] = car_data[source_field]
                    break

        return key_fields

    def clean_car_data(self, car_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Clean and standardize extracted car data.

        Args:
            car_data (Dict[str, Any]): Raw car data to clean

        Returns:
            Dict[str, Any]: Cleaned car data
        """
        if not car_data:
            return {}

        cleaned_data = {}

        # Clean text fields
        # body_type removed - now determined from dictionary based on brand+model
        text_fields = ['title', 'description', 'brand', 'model', 'color', 'fuel_type',
                       'transmission', 'condition', 'location', 'seller_name']

        for field in text_fields:
            if field in car_data and car_data[field]:
                cleaned_data[field] = clean_text(str(car_data[field]))

        # Clean numeric fields
        numeric_fields = {'price': float, 'year': int, 'mileage': int, 'engine_size': float}

        for field, field_type in numeric_fields.items():
            if field in car_data and car_data[field] is not None:
                try:
                    cleaned_data[field] = field_type(car_data[field])
                except (ValueError, TypeError):
                    self.logger.warning(f"Invalid {field}: {car_data[field]}")

        # Copy other fields as-is
        # body_type removed - now determined from dictionary based on brand+model
        copy_fields = ['currency', 'phone_number', 'images', 'main_image',
                       'listing_url', 'external_id', 'scraped_at', 'platform']

        for field in copy_fields:
            if field in car_data:
                cleaned_data[field] = car_data[field]

        return cleaned_data

    def _save_raw_car_data(self, car_data: Dict[str, Any], job: ScrapingJob) -> bool:
        """
        Save raw car data to database   
        """
        car_data["brand"] = car_data["brand"].lower().replace(" ", "-")
        self.logger.info("=" * 80)
        self.logger.info(" START: _save_raw_car_data")
        self.logger.info("=" * 80)

        try:
            self.logger.info(f" Step 1: Checking car_data")
            self.logger.info(f"   - car_data type: {type(car_data)}")
            self.logger.info(f"   - car_data keys: {list(car_data.keys()) if car_data else 'None'}")
            self.logger.info(f"   - car_data length: {len(car_data) if car_data else 0}")

            if not car_data:
                self.logger.error(" car_data is empty or None!")
                return False

            # 2.  external_id
            self.logger.info(f"\n Step 2: Extracting external_id")
            external_id = car_data.get('external_id') or car_data.get('id')
            self.logger.info(f"   - external_id from 'external_id': {car_data.get('external_id')}")
            self.logger.info(f"   - external_id from 'id': {car_data.get('id')}")
            self.logger.info(f"   - Final external_id: {external_id}")

            if not external_id:
                self.logger.error(" No external_id found!")
                self.logger.error(f"   Available keys: {list(car_data.keys())}")
                return False

            # 3.  platform
            self.logger.info(f"\n Step 3: Checking platform")
            self.logger.info(f"   - Platform object: {self.platform}")
            self.logger.info(f"   - Platform name: {self.platform.name if self.platform else 'None'}")
            self.logger.info(f"   - Platform ID: {self.platform.id if self.platform else 'None'}")

            if not self.platform:
                self.logger.error(" Platform is None!")
                return False

            # 4.   duplicate
            self.logger.info(f"\n Step 4: Checking for duplicates")
            existing = RawCarData.objects.filter(
                platform=self.platform,
                external_id=external_id
            ).exists()

            if existing:
                self.logger.warning(f"  Duplicate detected!")
                self.logger.warning(f"   - Existing PLATFORM: {self.platform}")
                self.logger.warning(f"   - Existing EXT_ID: {external_id}")
                return False
            else:
                self.logger.info(" No duplicate found, proceeding with save")

            # 5.    
            self.logger.info(f"\n Step 5: Preparing data for save")
            listing_url = car_data.get('listing_url', '')
            self.logger.info(f"   - listing_url: {listing_url[:100] if listing_url else 'Empty'}")
            self.logger.info(f"   - raw_data keys: {list(car_data.keys())}")
            #self.logger.info(f"   - raw_data sample: {dict(list(car_data.items())[:3])}")

            # 6.  RawCarData
            self.logger.info(f"\n Step 6: Creating RawCarData object")
            if 'scraped_at' in car_data:
                from datetime import datetime
                if isinstance(car_data['scraped_at'], datetime):
                    car_data = car_data.copy()
                    car_data['scraped_at'] = car_data['scraped_at'].isoformat()
            try:
                raw_car_record = RawCarData(
                    platform=self.platform,
                    external_id=external_id,
                    listing_url=listing_url,
                    raw_data=car_data,
                    extracted_fields=car_data,
                )
                self.logger.info(" RawCarData object created in memory")
            except Exception as e:
                self.logger.error(f" Error creating RawCarData object: {e}")
                self.logger.error(f"   Exception type: {type(e)}")
                import traceback
                self.logger.error(f"   Traceback: {traceback.format_exc()}")
                return False

            # 7.   
            self.logger.info(f"\n Step 7: Saving to database")
            try:
                raw_car_record.save()
                self.logger.info(f" Successfully saved to database!")
                self.logger.info(f"   - RawCarData ID: {raw_car_record.id}")
                self.logger.info(f"   - Created at: {raw_car_record.created_at}")
                self.logger.info(f"   - is_processed: {raw_car_record.is_processed}")
            except Exception as e:
                self.logger.error(f" Error saving to database: {e}")
                self.logger.error(f"   Exception type: {type(e)}")
                import traceback
                self.logger.error(f"   Traceback: {traceback.format_exc()}")
                return False

            # 8.  
            self.logger.info(f"\n  Step 8: Verification")
            try:
                saved_record = RawCarData.objects.get(id=raw_car_record.id) #TODO: why should id be set manually and lose indexing optimizations??
                self.logger.info(f" Record verified in database")
                self.logger.info(f"   - ID: {saved_record.id}")
                self.logger.info(f"   - External ID: {saved_record.external_id}")
                self.logger.info(f"   - Platform: {saved_record.platform.name}")
                self.logger.info(f"   - Has raw_data: {bool(saved_record.raw_data)}")
                self.logger.info(f"   - Has extracted_fields: {bool(saved_record.extracted_fields)}")
            except Exception as e:
                self.logger.error(f" Verification failed: {e}")

            self.logger.info("=" * 80)
            self.logger.info(" END: _save_raw_car_data - SUCCESS")
            self.logger.info("=" * 80)
            return True

        except Exception as e:
            self.logger.error("=" * 80)
            self.logger.error(f" END: _save_raw_car_data - FAILED")
            self.logger.error(f" Unexpected error: {e}")
            self.logger.error(f"Exception type: {type(e)}")
            import traceback
            self.logger.error(f"Traceback:\n{traceback.format_exc()}")
            self.logger.error("=" * 80)
            return False

    def _fallback_field_extraction(self, car_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Fallback extraction method when primary mapping fails.

        Provides basic field extraction to ensure some structured data is always available.
        """
        fallback_extracted = {}

        # Basic field mappings for essential data
        field_mappings = {
            'title': ['title', 'name', 'listing_title'],
            'price': ['price', 'asking_price', 'cost'],
            'brand': ['brand', 'make', 'manufacturer'],
            'model': ['model', 'car_model'],
            'year': ['year', 'model_year'],
            'currency': ['currency', 'price_currency'],
            'location': ['location', 'city', 'area']
        }

        for target_field, source_fields in field_mappings.items():
            for source_field in source_fields:
                if source_field in car_data and car_data[source_field]:
                    fallback_extracted[target_field] = car_data[source_field]
                    break

        # Add metadata
        fallback_extracted['extraction_method'] = 'fallback'
        fallback_extracted['extracted_at'] = timezone.now().isoformat()

        return fallback_extracted

    def _get_or_create_job(self, job_id: Optional[int] = None) -> ScrapingJob:
        """
        Get existing job or create new one.

        Args:
            job_id (Optional[int]): Existing job ID

        Returns:
            ScrapingJob: Job instance
        """
        if job_id:
            try:
                return ScrapingJob.objects.get(id=job_id)
            except ScrapingJob.DoesNotExist:
                self.logger.warning(f"Job {job_id} not found, creating new job")

        # Create new job
        return ScrapingJob.objects.create(
            platform=self.platform,
            start_page=1,
            end_page=self.config.max_pages,
            max_cars_per_page=self.config.max_cars_per_page
        )

    def _update_platform_statistics(self, success: bool = True):
        """
        Update platform statistics after scraping run.

        Args:
            success (bool): Whether the scraping run was successful
        """
        try:
            duration = self.result.duration
            cars_scraped = self.result.cars_saved

            self.platform.update_statistics(
                run_successful=success,
                duration=duration,
                cars_scraped=cars_scraped
            )

            self.logger.debug("Platform statistics updated")

        except Exception as e:
            self.logger.warning(f"Failed to update platform statistics: {e}")

    def get_scraper_info(self) -> Dict[str, Any]:
        """
        Get information about this scraper.

        Returns:
            Dict[str, Any]: Scraper information
        """
        return {
            'scraper_class': self.__class__.__name__,
            'platform': self.config.platform_name,
            'base_url': self.config.base_url,
            'max_pages': self.config.max_pages,
            'max_cars_per_page': self.config.max_cars_per_page,
            'delay_between_requests': self.config.delay_between_requests,
            'request_timeout': self.config.request_timeout,
            'max_retries': self.config.max_retries,
        }

    def validate_configuration(self) -> Tuple[bool, List[str]]:
        """
        Validate scraper configuration.

        Returns:
            Tuple[bool, List[str]]: (is_valid, error_messages)
        """
        errors = []

        # Validate required fields
        if not self.config.platform_name:
            errors.append("Platform name is required")

        if not self.config.base_url:
            errors.append("Base URL is required")

        # Validate numeric values
        if self.config.max_pages <= 0:
            errors.append("max_pages must be positive")

        if self.config.max_cars_per_page <= 0:
            errors.append("max_cars_per_page must be positive")

        if self.config.delay_between_requests < 0:
            errors.append("delay_between_requests cannot be negative")

        if self.config.request_timeout <= 0:
            errors.append("request_timeout must be positive")

        if self.config.max_retries < 0:
            errors.append("max_retries cannot be negative")

        # Validate URL format
        if not self.config.base_url.startswith(('http://', 'https://')):
            errors.append("base_url must start with http:// or https://")

        is_valid = len(errors) == 0
        return is_valid, errors

    def test_connection(self) -> Tuple[bool, str]:
        """
        Test connection to the target platform.

        Returns:
            Tuple[bool, str]: (success, message)
        """
        try:
            self.logger.info(f"Testing connection to {self.config.base_url}")

            # Initialize scraper
            self.initialize()

            # Try to access the first page
            test_urls = self.extract_listing_urls(1)

            # Cleanup
            self.cleanup()

            if test_urls:
                return True, f"Connection successful. Found {len(test_urls)} listings on first page."
            else:
                return False, "Connection successful but no listings found on first page."

        except Exception as e:
            self.logger.error(f"Connection test failed: {e}", exc_info=True)
            return False, f"Connection failed: {str(e)}"

    def get_performance_metrics(self) -> Dict[str, Any]:
        """
        Get current performance metrics.

        Returns:
            Dict[str, Any]: Performance metrics
        """
        if not self.result.start_time:
            return {'status': 'not_started'}

        current_time = timezone.now()
        elapsed_time = (current_time - self.result.start_time).total_seconds()

        return {
            'status': 'running' if not self.result.end_time else 'completed',
            'elapsed_time_seconds': elapsed_time,
            'pages_scraped': self.result.pages_scraped,
            'cars_found': self.result.cars_found,
            'cars_saved': self.result.cars_saved,
            'success_rate_percent': self.result.success_rate,
            'cars_per_second': self.result.cars_per_second if self.result.end_time else 0,
            'error_count': len(self.result.errors),
            'warning_count': len(self.result.warnings),
        }
