"""
Car data processing service for converting raw scraped data into Car models.

This module handles the processing of raw car data from scrapers into structured
Car model instances. It includes data validation, normalization, brand/model
matching, image processing, and duplicate detection.

Classes:
    CarDataProcessor: Main processor for converting raw data to Car models
    BrandManager: Manages car brand creation and normalization
    ModelManager: Manages car model creation and matching
    ImageProcessor: Processes car images and metadata
    PriceTracker: Tracks price changes and history
"""

import logging
import re
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from django.core.exceptions import ValidationError
from django.db import IntegrityError, models, transaction
from django.db.models import F, Q
from django.utils import timezone
from django.utils.text import slugify

from apps.common.utils import (clean_text, normalize_brand_name,
                               parse_year_from_text, safe_float_conversion,
                               safe_int_conversion)
from apps.common.validators import CarDataValidator
from apps.scrapers.models import RawCarData

from ..models import (BodyType, Brand, Car, CarFeature, CarImage, CarModel,
                      PriceHistory)

logger = logging.getLogger(__name__)


class CarDataProcessor:
    """
    Main processor for converting raw scraped data into Car model instances.

    This class orchestrates the complete processing pipeline from raw scraped
    data to validated and normalized Car objects stored in the database.

    Processing steps:
    1. Data validation and cleaning
    2. Brand and model matching/creation
    3. Price and numeric field processing
    4. Image processing and storage
    5. Feature extraction and storage
    6. Duplicate detection and handling
    7. Quality score calculation
    """

    def __init__(self):
        """Initialize the processor with required managers and validators."""
        self.validator = CarDataValidator()
        self.brand_manager = BrandManager()
        self.model_manager = ModelManager()
        self.image_processor = ImageProcessor()
        self.price_tracker = PriceTracker()

        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    def process_raw_data(self, raw_data: RawCarData) -> Optional[Car]:
        """
        Process a single RawCarData record into a Car model.

        Args:
            raw_data (RawCarData): Raw data record to process

        Returns:
            Optional[Car]: Created or updated Car instance, or None if processing failed
        """
        try:
            self.logger.info(f"Processing raw data ID: {raw_data.id} from {raw_data.platform.name}")

            with transaction.atomic():
                # Extract and validate car data
                car_data = self._extract_car_data(raw_data)
                if not car_data:
                    self.logger.warning(f"Could not extract valid car data from raw data {raw_data.id}")
                    raw_data.mark_processing_failed(["Failed to extract valid car data"])
                    return None

                # Validate the extracted data
                validation_result = self.validator.validate(car_data)
                if not validation_result.is_valid:
                    self.logger.warning(f"Validation failed for raw data {raw_data.id}: {validation_result.errors}")
                    raw_data.mark_processing_failed(validation_result.errors)
                    return None

                # Use cleaned data from validation
                cleaned_data = validation_result.cleaned_data

                # Validate images presence (but don't reject - mark unavailable instead)
                images = cleaned_data.get('images', []) or [cleaned_data.get('main_image')]
                images = [img for img in images if img]  # Filter out None/empty values
                
                has_images = len(images) > 0
                if not has_images:
                    self.logger.warning(f"Car {raw_data.id} has no images - will mark as unavailable")

                # Get or create brand and model
                brand = self.brand_manager.get_or_create_brand(cleaned_data.get('brand', ''))
                if not brand:
                    error_msg = f"Could not create or find brand: {cleaned_data.get('brand', 'Unknown')}"
                    self.logger.error(error_msg)
                    raw_data.mark_processing_failed([error_msg])
                    return None

                # Normalize and get body type with model-based inference fallback
                raw_body_type = cleaned_data.get("body_type", "")
                model_name = cleaned_data.get("model", "")
                brand_name = cleaned_data.get("brand", "")

                normalized_body_type = self._normalize_body_type(
                    raw_body_type,
                    model_name=model_name,
                    brand_name=brand_name
                )

                if normalized_body_type and normalized_body_type != 'other':
                    body_type, _ = BodyType.objects.get_or_create(name=normalized_body_type)
                else:
                    body_type, _ = BodyType.objects.get_or_create(name="unknown")

                if not body_type:
                    # Should not happen given the fallback above, but good for safety
                    error_msg = f"Could not create or find body type: {raw_body_type}"
                    self.logger.error(error_msg)
                    raw_data.mark_processing_failed([error_msg])
                    return None


                model = self.model_manager.get_or_create_model(brand, cleaned_data.get('model', ''))
                if not model:
                    error_msg = f"Could not create or find model: {cleaned_data.get('model', 'Unknown')}"
                    self.logger.error(error_msg)
                    raw_data.mark_processing_failed([error_msg])
                    return None

                # Check for existing car (duplicate detection)
                existing_car = self._find_existing_car(raw_data.platform, raw_data.external_id)

                if existing_car:
                    # Update existing car
                    car = self._update_existing_car(existing_car, cleaned_data, raw_data, has_images)
                    self.logger.info(f"Updated existing car ID: {car.id}")
                else:
                    # Create new car
                    car = self._create_new_car(cleaned_data, brand, model,body_type, raw_data, has_images)
                    self.logger.info(f"Created new car ID: {car.id}")

                # Process images
                images = cleaned_data.get('images', []) or [cleaned_data.get('main_image')]
                images = [img for img in images if img]  # Filter out None/empty values

                if images:
                    self.image_processor.process_car_images(car, images)

                # Process features
                features = cleaned_data.get('features', [])
                if features:
                    self._process_car_features(car, features)

                # Track price history
                if car.price:
                    self.price_tracker.record_price(car)

                # Calculate and update quality scores
                car.data_quality_score = self.validator.get_data_quality_score(cleaned_data)
                car.save(update_fields=['data_quality_score'])

                # Mark raw data as processed
                raw_data.mark_as_processed()

                return car

        except Exception as e:
            self.logger.error(f"Error processing raw data {raw_data.id}: {e}", exc_info=True)
            raw_data.mark_processing_failed([str(e)])
            return None

    def _extract_car_data(self, raw_data: RawCarData) -> Optional[Dict[str, Any]]:
        """Extract and normalize car data from raw data record."""
        if not raw_data.raw_data:
            return None

        # Start with the raw data
        car_data = dict(raw_data.raw_data)

        # Use extracted fields if available (these are pre-processed)
        if raw_data.extracted_fields:
            car_data.update(raw_data.extracted_fields)

        # Add metadata from raw data record
        car_data.update({
            'platform': raw_data.platform.name,
            'external_id': raw_data.external_id,
            'listing_url': raw_data.listing_url,
            'scraped_at': raw_data.created_at,
            'raw_data_source_id': raw_data.id
        })

        # Log images data for debugging
        images_in_data = car_data.get('images', [])
        self.logger.info(f"Images in extracted data: {len(images_in_data) if isinstance(images_in_data, list) else 'not a list'}")

        return car_data

    def _find_existing_car(self, platform, external_id) -> Optional[Car]:
        """Find existing car by platform and external ID."""
        try:
            return Car.objects.get(platform=platform, external_id=external_id)
        except Car.DoesNotExist:
            return None

    @transaction.atomic
    def _create_new_car(self, data: Dict[str, Any], brand: Brand, model: CarModel,body_type:BodyType,
                        raw_data: RawCarData, has_images: bool = True) -> Car:
        """Create a new Car instance from processed data with PostgreSQL optimization."""
        car_fields = self._prepare_car_fields(data, brand, model,body_type, raw_data, has_images)

        # Use bulk_create for better performance when creating multiple cars
        car = Car(**car_fields)
        car.full_clean()  # Validate before saving
        car.save()

        # Handle images separately with bulk operations
        images_data = data.get('images')
        self.logger.info(f"Processing images for car {car.id}: {images_data}")
        self._handle_images(car, images_data)

        # Calculate data quality score
        car.calculate_data_quality_score()
        car.save(update_fields=['data_quality_score'])

        self.logger.info(f"Created new car: {car}")
        return car

    def _update_existing_car(self, car: Car, data: Dict[str, Any], raw_data: RawCarData, has_images: bool = True) -> Car:
        updated_fields = []

        for field_name, new_value in data.items():
            if hasattr(car, field_name) and new_value is not None:
                current_value = getattr(car, field_name)

                if current_value != new_value:
                    setattr(car, field_name, new_value)
                    updated_fields.append(field_name)

        # Update availability based on images
        if car.is_available != has_images:
            car.is_available = has_images
            updated_fields.append('is_available')

        car.last_seen_at = timezone.now()
        car.scraped_at = raw_data.created_at
        car.raw_data_source = raw_data
        updated_fields.extend(['last_seen_at', 'scraped_at', 'raw_data_source'])

        if updated_fields:
            car.save(update_fields=updated_fields)
            self.logger.info(f"Updated car fields: {updated_fields}")

        return car

    def _prepare_car_fields(self, data: Dict[str, Any], brand: Brand, model: CarModel,body_type:BodyType, raw_data: RawCarData, has_images: bool = True) -> Dict[
        str, Any]:
        car_fields = {
            'platform': raw_data.platform,
            'raw_data_source': raw_data,
            'external_id': raw_data.external_id,
            'listing_url': raw_data.listing_url or data.get('listing_url', ''),  # اصلاح
            'brand': brand,
            "body_type":body_type,
            'model': model,
            'title': data.get('title', f"{brand.name} {model.name}"),
            'year': data.get('year', timezone.now().year),
            'price': data.get('price', 0),
            'currency': data.get('currency', 'OMR'),
            'posted_at': data.get('posted_at') or timezone.now(),
            'scraped_at': timezone.now(),
            'last_seen_at': timezone.now(),
            'is_available': True,  # Cars available by default; deprecator handles removal
        }

        # Fuel type mapping - بهبود شده
        fuel_mapping = {
            'electric': 'electric',
            'gasoline': 'gasoline',
            'diesel': 'diesel',
            'hybrid': 'hybrid',
            'petrol': 'gasoline',
            'gas': 'gasoline',
            'benzin': 'gasoline',
            'بنزين': 'gasoline',
            'ديزل': 'diesel',
            'كهربائي': 'electric',
            'هايبرد': 'hybrid'
        }

        # Transmission mapping
        transmission_mapping = {
            'manual': 'manual',
            'automatic': 'automatic',
            'auto': 'automatic',
            'cvt': 'cvt',
            'semi-automatic': 'semi_automatic',
            'semi automatic': 'semi_automatic',
            'يدوي': 'manual',
            'اوتوماتيك': 'automatic'
        }

        optional_fields = {
            'description': 'description',
            'mileage': 'mileage',
            'fuel_type': 'fuel_type',
            'transmission': 'transmission',
            'engine_size': 'engine_size',
            'power_hp': 'power_hp',
            'consumption_l_100_km': 'consumption_l_100_km',
            'color': 'color',
            'number_of_doors': 'number_of_doors',
            'number_of_seats': 'number_of_seats',
            'condition': 'condition',
            'location': 'location',
            'city': 'city',
            'seller_name': 'seller_name',
            'phone_number': 'phone_number',
            'is_negotiable': 'is_negotiable',
            'images': 'images',
            'main_image_url': 'main_image_url',
        }

        for data_key, model_field in optional_fields.items():
            value = data.get(data_key)
            if value is not None and value != '':
                if model_field == 'mileage' and isinstance(value, (int, float)) and value > 10000000:
                    continue
                elif model_field == 'fuel_type' and isinstance(value, str):
                    normalized_fuel = fuel_mapping.get(value.lower(), value.lower())
                    car_fields[model_field] = normalized_fuel
                elif model_field == 'transmission' and isinstance(value, str):
                    normalized_transmission = transmission_mapping.get(value.lower(), value.lower())
                    car_fields[model_field] = normalized_transmission
                else:
                    car_fields[model_field] = value

        return car_fields

    def _handle_images(self, car: Car, images_data: Any):
        """Process and save car images."""
        if not images_data:
            return

        # Handle different image data formats
        if isinstance(images_data, str):
            # Single image URL
            car.images = [images_data]
            car.main_image_url = images_data
        elif isinstance(images_data, list):
            # List of image URLs
            car.images = [img for img in images_data if img and isinstance(img, str)]
            if car.images:
                car.main_image_url = car.images[0]

        car.save(update_fields=['images', 'main_image_url'])

    def _process_car_features(self, car: Car, features: List[str]):
        """Process and save car features."""
        # Clear existing features
        car.features.all().delete()

        for feature_name in features:
            if feature_name and len(feature_name.strip()) > 2:
                # Categorize feature (simple categorization)
                category = self._categorize_feature(feature_name)

                CarFeature.objects.create(
                    car=car,
                    category=category,
                    name=clean_text(feature_name),
                    description=f"Feature: {feature_name}"
                )

    def _categorize_feature(self, feature_name: str) -> str:
        """Categorize a feature based on its name."""
        feature_lower = feature_name.lower()

        # Safety features
        if any(word in feature_lower for word in ['abs', 'airbag', 'brake', 'safety', 'alarm']):
            return 'safety'

        # Technology features
        elif any(word in feature_lower for word in ['navigation', 'gps', 'bluetooth', 'usb', 'camera']):
            return 'technology'

        # Comfort features
        elif any(word in feature_lower for word in ['ac', 'air', 'seat', 'leather', 'climate']):
            return 'comfort'

        # Performance features
        elif any(word in feature_lower for word in ['turbo', 'sport', 'performance', '4wd', 'awd']):
            return 'performance'

        # Exterior features
        elif any(word in feature_lower for word in ['sunroof', 'roof', 'alloy', 'wheels']):
            return 'exterior'

        # Entertainment features
        elif any(word in feature_lower for word in ['audio', 'radio', 'speaker', 'music', 'sound']):
            return 'entertainment'

        else:
            return 'other'

    def process_batch(self, raw_data_queryset, batch_size: int = 50) -> Dict[str, int]:
        """
        Process multiple raw data records in batches.

            raw_data_queryset: Queryset of RawCarData to process
            batch_size: Number of records to process in each batch

        Returns:
            Dict[str, int]: Statistics about processing results
        """
        stats = {
            'total_processed': 0,
            'successful': 0,
            'failed': 0,
            'updated': 0,
            'created': 0
        }

        total_count = raw_data_queryset.count()
        self.logger.info(f"Starting batch processing of {total_count} raw data records")

        for i in range(0, total_count, batch_size):
            batch = raw_data_queryset[i:i + batch_size]

            for raw_data in batch:
                stats['total_processed'] += 1

                # Check if car already exists
                existing_car = self._find_existing_car(raw_data.platform, raw_data.external_id)

                car = self.process_raw_data(raw_data)

                if car:
                    stats['successful'] += 1
                    if existing_car:
                        stats['updated'] += 1
                    else:
                        stats['created'] += 1
                else:
                    stats['failed'] += 1

            # Log progress
            processed_so_far = min(i + batch_size, total_count)
            self.logger.info(f"Processed batch {i // batch_size + 1}: {processed_so_far}/{total_count} records")

        self.logger.info(f"Batch processing completed: {stats}")
        return stats

    def _normalize_body_type(
        self,
        body_type: str,
        model_name: str = None,
        brand_name: str = None
    ) -> Optional[str]:
        """
        Normalize body type string to standard categories with model-based inference.

        Strategy:
        1. Try to normalize the raw body_type string
        2. If that fails, infer from model name using 630+ model mappings
        3. Return None if no match found
        """
        # Step 1: Try raw body_type normalization
        if body_type:
            body_type_lower = body_type.lower().strip()

            mapping = {
                'Sedan': ['sedan', 'saloon'],
                'SUV': ['suv', '4x4', 'jeep', 'crossover', 'off-road'],
                'Coupe': ['coupe', 'coupé', 'sports'],
                'Convertible': ['convertible', 'cabriolet', 'soft top', 'hard top', 'spider', 'spyder'],
                'Hatchback': ['hatchback', 'hatch'],
                'Pickup': ['pickup', 'pick-up', 'truck', 'bakkie'],
                'Van': ['van', 'minivan', 'bus', 'mpv'],
                'Wagon': ['wagon', 'station wagon', 'estate'],
            }

            for standard, variants in mapping.items():
                if body_type_lower in variants or any(v in body_type_lower for v in variants):
                    return standard

        # Step 2: Infer from model name using comprehensive mappings (630+ entries)
        if model_name:
            try:
                from apps.common.model_intelligence import infer_body_type_from_model
                inferred = infer_body_type_from_model(model_name, brand_name)
                if inferred:
                    self.logger.debug(
                        f"Inferred body type '{inferred}' from model '{model_name}'"
                    )
                    return inferred
            except ImportError:
                self.logger.warning("model_intelligence module not available")

        # Step 3: Return None to signal no match
        return None


class BrandManager:
    """Manages car brand creation and normalization."""

    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    def get_or_create_brand(self, brand_name: str) -> Optional[Brand]:
        """Get existing brand or create new one."""
        if not brand_name:
            return None

        normalized_name = normalize_brand_name(brand_name)
        if not normalized_name:
            return None

        try:
            brand = Brand.objects.filter(name__iexact=normalized_name).first()

            if brand:
                return brand

            # Create new brand without is_active (let model defaults handle it)
            brand = Brand.objects.create(
                name=normalized_name,
                display_name=normalized_name,
                slug=slugify(normalized_name)
            )

            self.logger.info(f"Created new brand: {normalized_name}")
            return brand

        except IntegrityError:
            return Brand.objects.filter(name__iexact=normalized_name).first()
        except Exception as e:
            self.logger.error(f"Error creating brand '{normalized_name}': {e}")
            return None


class ModelManager:
    """Manages car model creation and retrieval."""

    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    # apps/cars/services/car_data_processor.py - Line ~95

    def get_or_create_model(self, brand: Brand, model_name: str) -> Optional[CarModel]:
        """
        Get existing car model or create new one with improved validation.

        Handles edge cases like single-digit model names (e.g., BMW 3, Mazda 6).
        Also strips brand name prefix to prevent duplicates like "Toyota Camry" vs "Camry".
        """
        if not model_name or not brand:
            return None

        normalized_name = clean_text(model_name)

        # Strip brand name prefix if present (e.g., "Toyota Camry" -> "Camry")
        brand_lower = brand.name.lower()
        if normalized_name.lower().startswith(brand_lower):
            normalized_name = normalized_name[len(brand_lower):].strip()
            # Handle cases like "Toyota-Camry" or "Toyota_Camry"
            normalized_name = normalized_name.lstrip('-_').strip()

        # Apply title case after stripping brand
        normalized_name = normalized_name.title() if normalized_name else ""

        # Enhanced validation for short model names
        if not normalized_name:
            return None

        # Allow single character/digit if it's alphanumeric (e.g., "6", "3", "X")
        if len(normalized_name) == 1:
            if not normalized_name.isalnum():
                return None
            # Prepend brand name for better clarity
            normalized_name = f"{brand.name} {normalized_name}"
            self.logger.info(
                f"Enhanced short model name: '{model_name}' -> '{normalized_name}'"
            )

        try:
            # Search for existing model (case-insensitive)
            model = CarModel.objects.filter(
                brand=brand,
                name__iexact=normalized_name
            ).first()

            if model:
                return model

            # Create new model
            model = CarModel.objects.create(
                brand=brand,
                name=normalized_name,
                display_name=normalized_name,
                slug=slugify(f"{brand.name}-{normalized_name}")
            )

            self.logger.info(f"Created new model: {brand.name} {normalized_name}")
            return model

        except IntegrityError:
            # Handle race condition
            return CarModel.objects.filter(
                brand=brand,
                name__iexact=normalized_name
            ).first()
        except Exception as e:
            self.logger.error(
                f"Error creating model '{normalized_name}' for brand '{brand.name}': {e}"
            )
            return None


class ImageProcessor:
    """Processes car images."""

    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    def process_car_images(self, car: Car, image_urls: List[str]) -> None:
        """Process and save car images."""
        if not image_urls:
            return

        # Clean and validate image URLs
        valid_urls = []
        for url in image_urls:
            if isinstance(url, str) and url.strip():
                clean_url = url.strip()
                if clean_url.startswith(('http://', 'https://')):
                    valid_urls.append(clean_url)

        if not valid_urls:
            return

        # Car.images is a JSONField, not a RelatedManager
        # Simply update the JSONField
        car.images = valid_urls[:10]  # Limit to 10 images
        if valid_urls:
            car.main_image_url = valid_urls[0]  # Set first as main

        car.save(update_fields=['images', 'main_image_url'])

from datetime import datetime, timedelta


class PriceTracker:
    """Tracks price changes for cars."""

    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    def record_price(self, car: Car) -> None:
        """Record current price in price history."""
        if not car.price:
            return

        try:
            from datetime import timedelta

            # Check if we already have a recent price record
            recent_price = car.price_history.filter(
                recorded_at__gte=timezone.now() - timedelta(hours=24),
                price=car.price,
                currency=car.currency
            ).first()

            if recent_price:
                return

            # Get previous price for change calculation
            previous_price = car.price_history.order_by('-recorded_at').first()

            price_change = None
            change_percentage = None

            if previous_price and previous_price.price != car.price:
                price_change = car.price - previous_price.price
                if previous_price.price > 0:
                    change_percentage = float(price_change) / float(previous_price.price) * 100

            # Record new price - فقط فیلدهای موجود
            PriceHistory.objects.create(
                car=car,
                price=car.price,
                currency=car.currency,
                price_change=price_change,
                change_percentage=change_percentage
            )

        except Exception as e:
            self.logger.warning(f"Failed to record price for car {car.id}: {e}")


def process_pending_raw_data(max_records: int = 100) -> Dict[str, int]:
    """
    Process pending raw data records that haven't been processed yet.

    This function is typically called by Celery tasks or management commands
    to process raw scraped data into Car models.

    Args:
        max_records (int): Maximum number of records to process

    Returns:
        Dict[str, int]: Processing statistics
    """
    processor = CarDataProcessor().process_raw_data

    # Get unprocessed raw data, prioritized by quality and recency
    pending_data = RawCarData.objects.filter(
        is_processed=False,
        processing_attempts__lt=5  # Don't keep retrying failed records
    ).order_by('-completeness_score', '-created_at')[:max_records]

    if not pending_data:
        logger.info("No pending raw data to process")
        return {'total_processed': 0, 'successful': 0, 'failed': 0, 'created': 0, 'updated': 0}

    logger.info(f"Processing {len(pending_data)} pending raw data records")

    return processor.process_batch(pending_data)


def reprocess_failed_data(max_records: int = 50) -> Dict[str, int]:
    """
    Reprocess raw data records that previously failed processing.

    This function retries processing of records that failed before,
    which might succeed now due to improvements in processing logic.

    Args:
        max_records (int): Maximum number of records to reprocess

    Returns:
        Dict[str, int]: Processing statistics
    """
    processor = CarDataProcessor()

    # Get failed raw data that hasn't been retried too many times
    failed_data = RawCarData.objects.filter(
        is_processed=False,
        processing_attempts__gte=1,
        processing_attempts__lt=3,
        last_processing_attempt__lt=timezone.now() - timezone.timedelta(hours=6)
    ).order_by('-completeness_score', 'processing_attempts')[:max_records]

    if not failed_data:
        logger.info("No failed raw data to reprocess")
        return {'total_processed': 0, 'successful': 0, 'failed': 0, 'created': 0, 'updated': 0}

    logger.info(f"Reprocessing {len(failed_data)} failed raw data records")

    return processor.process_batch(failed_data)


def cleanup_old_raw_data(days_old: int = 30) -> int:
    """
    Clean up old processed raw data records.

    Args:
        days_old (int): Number of days after which to clean up processed records

    Returns:
        int: Number of records cleaned up
    """
    cutoff_date = timezone.now() - timezone.timedelta(days=days_old)

    old_processed_data = RawCarData.objects.filter(
        is_processed=True,
        processed_at__lt=cutoff_date
    )

    count = old_processed_data.count()

    if count > 0:
        old_processed_data.delete()
        logger.info(f"Cleaned up {count} old processed raw data records")

    return count


def get_processing_stats() -> Dict[str, Any]:
    """
    Get statistics about raw data processing.

    Returns:
        Dict[str, Any]: Processing statistics and metrics
    """
    total_raw_data = RawCarData.objects.count()
    processed_data = RawCarData.objects.filter(is_processed=True).count()
    pending_data = RawCarData.objects.filter(is_processed=False).count()
    failed_data = RawCarData.objects.filter(
        is_processed=False,
        processing_attempts__gte=1
    ).count()

    # Processing rate calculation
    processing_rate = (processed_data / max(total_raw_data, 1)) * 100

    # Quality metrics
    avg_completeness = RawCarData.objects.filter(
        is_processed=True
    ).aggregate(
        avg_completeness=models.Avg('completeness_score')
    )['avg_completeness'] or 0

    # Recent processing activity
    recent_processed = RawCarData.objects.filter(
        is_processed=True,
        processed_at__gte=timezone.now() - timezone.timedelta(hours=24)
    ).count()

    return {
        'total_raw_data': total_raw_data,
        'processed_data': processed_data,
        'pending_data': pending_data,
        'failed_data': failed_data,
        'processing_rate_percent': round(processing_rate, 2),
        'average_completeness_score': round(avg_completeness, 2),
        'processed_last_24h': recent_processed,
        'processing_backlog': pending_data + failed_data
    }
