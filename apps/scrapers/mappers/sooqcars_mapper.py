"""
SooqCars field mapping and data transformation utilities.

This module provides mapping and transformation functionality specifically for
SooqCars platform data. It handles the conversion of SooqCars API response data
to standardized format used throughout the application.

Based on the SooqCars API scraper analysis, this mapper processes direct API
responses and extracts car information from title and available fields.

Classes:
    SooqCarsFieldMapper: Main mapper class for SooqCars data transformation
"""

import logging
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from django.utils import timezone

from apps.common.utils import (clean_text, normalize_brand_name,
                               parse_year_from_text, safe_float_conversion,
                               safe_int_conversion)
from apps.scrapers.mappers.base_mapper import BaseFieldMapper

logger = logging.getLogger(__name__)


class SooqCarsFieldMapper(BaseFieldMapper):
    def __init__(self):
        # Call parent class constructor to inherit common_brands, currency_rates, etc.
        super().__init__()

        # SooqCars-specific brand patterns for title parsing
        self.brand_patterns = {
            r'\btoyota\b': 'Toyota',
            r'\bnissan\b': 'Nissan',
            r'\bhonda\b': 'Honda',
            r'\bbmw\b': 'BMW',
            r'\bmercedes\b': 'Mercedes-Benz',
            r'\baudi\b': 'Audi',
            r'\bjeep\b': 'Jeep',
            r'\bford\b': 'Ford',
            r'\bhyundai\b': 'Hyundai',
            r'\bkia\b': 'Kia',
            r'\bmazda\b': 'Mazda',
            r'\blexus\b': 'Lexus',
            r'\binfiniti\b': 'Infiniti',
            r'\bporsche\b': 'Porsche',
            r'\bland rover\b': 'Land Rover',
            r'\bjaguar\b': 'Jaguar',
            r'\bvolkswagen\b': 'Volkswagen',
            r'\bvw\b': 'Volkswagen',
            r'\bchevrolet\b': 'Chevrolet',
            r'\bmitsubishi\b': 'Mitsubishi',
            r'\bsubaru\b': 'Subaru',
            r'\bgmc\b': 'GMC',
            r'\bcadillac\b': 'Cadillac',
            r'\blincoln\b': 'Lincoln',
            r'\bdodge\b': 'Dodge',
            r'\bchrysler\b': 'Chrysler',
            r'\bram\b': 'RAM',
            r'\bgeely\b': 'Geely',
            r'\bchery\b': 'Chery',
            r'\bmg\b': 'MG',
            r'\bbyd\b': 'BYD',
        }

        # Currency mappings for SooqCars (primarily Oman market)
        self.currency_map = {
            'omr': 'OMR',
            'rial': 'OMR',
            'omani rial': 'OMR',
            'ر.ع': 'OMR',
            'usd': 'USD',
            '$': 'USD',
            'aed': 'AED',
            'درهم': 'AED',
        }

        # Initialize field mappings with comprehensive coverage
        self.field_mappings = {
            'title': ['title', 'name', 'listing_title', "title_ar", "title_en"],
            'brand': ['brand', 'make', 'manufacturer'],
            'model': ['model', 'car_model', 'vehicle_model'],
            'year': ['year', 'model_year', 'manufacture_year'],
            'price': ['price', 'asking_price', 'cost'],
            'currency': ['currency', 'price_currency'],
            'location': ['location', 'city', 'area'],
            'phone_number': ['phone_number', 'contact_phone', 'phone'],
            'images': ['images', 'photos', 'image_urls'],
            'main_image': ['main_image', 'primary_image', 'featured_image'],
            'external_id': ['external_id', 'id', 'listing_id'],
            'listing_url': ['listing_url', 'url', 'link']
        }

    def map_fields(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Map SooqCars fields with year extraction from title.
        """
        self.logger.info(f"\n🚙 SooqCars-specific mapping starting...")

        mapped_data = super().map_fields(raw_data)

        title_en = raw_data.get("title_en", "")
        mapped_data["brand"] = title_en.split(" ")[0] if title_en else ""
        mapped_data["model"] = " ".join(title_en.split(" ")[:2]) if title_en else ""

        # Extract year from title (e.g., "TOYOTA CAMRY 2020")
        year_match = re.search(r'(19\d{2}|20[0-2]\d)', title_en)
        if year_match:
            extracted_year = int(year_match.group())
            max_year = timezone.now().year + 1
            if 1990 <= extracted_year <= max_year:
                mapped_data["year"] = extracted_year

        self.logger.info(f"\n✅ SooqCars mapping complete")
        return mapped_data

    def get_platform_name(self) -> str:
        """Return platform identifier (lowercase for consistency)."""
        return 'sooqcars'

    def _extract_field_value(self, raw_data: Dict, source_fields: List[str]) -> Any:
        """Extract field value from raw data using priority-ordered source fields."""
        for field_name in source_fields:
            if field_name in raw_data and raw_data[field_name] is not None:
                value = raw_data[field_name]
                if isinstance(value, str) and value.strip():
                    return value.strip()
                elif not isinstance(value, str) and value:
                    return value
        return None

    def _process_field_value(self, field_name: str, value: Any) -> Any:
        """Apply field-specific processing to ensure data quality."""
        if field_name == 'price' and isinstance(value, (str, int, float)):
            return self._normalize_price(value)
        elif field_name == 'year' and isinstance(value, (str, int)):
            return self._normalize_year(value)
        elif field_name == 'phone_number' and isinstance(value, str):
            return self._normalize_phone_number(value)
        elif field_name in ['brand', 'model'] and isinstance(value, str):
            return self._normalize_text_field(value)
        return value

    def _extract_from_title(self, title: str) -> Dict[str, Any]:
        """
        Extract car information from title text.

        Parses titles like 'TOYOTA CAMRY SE 2021' to extract brand, model, and year.
        """
        extracted = {}
        title_clean = title.upper().strip()

        # Extract year (4-digit number, typically at end)
        year_match = re.search(r'\b(19|20)\d{2}\b', title_clean)
        if year_match:
            extracted['year'] = int(year_match.group())

        # Extract brand using known patterns
        brand_patterns = {
            r'\bTOYOTA\b': 'Toyota',
            r'\bNISSAN\b': 'Nissan',
            r'\bHONDA\b': 'Honda',
            r'\bBMW\b': 'BMW',
            r'\bMERCEDES\b': 'Mercedes-Benz',
            r'\bAUDI\b': 'Audi',
            r'\bJEEP\b': 'Jeep',
            r'\bFORD\b': 'Ford',
        }

        for pattern, brand_name in brand_patterns.items():
            if re.search(pattern, title_clean):
                extracted['brand'] = brand_name
                break

        # Extract model (text between brand and year, or after brand)
        if 'brand' in extracted:
            brand_pattern = extracted['brand'].upper()
            model_match = re.search(rf'\b{re.escape(brand_pattern)}\s+([A-Z\s]+?)(?:\s+\d{{4}}|$)', title_clean)
            if model_match:
                model_text = model_match.group(1).strip()
                # Clean up common suffixes and normalize
                model_text = re.sub(r'\s+(SE|LE|EX|LX|LIMITED|SPORT)$', r' \1', model_text)
                extracted['model'] = model_text.title()

        return extracted

    def map_car_data(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Map raw SooqCars API data to standardized car data format.

        This method processes API response data from SooqCars and extracts
        structured car information, primarily from the title field.

        Args:
            raw_data (Dict[str, Any]): Raw data from SooqCars API

        Returns:
            Dict[str, Any]: Mapped and standardized car data
        """
        mapped_data = {}

        try:
            # Basic API field mapping
            mapped_data.update(self._map_basic_api_fields(raw_data))

            # Parse title for detailed information
            title = mapped_data.get('title', '')
            if title:
                title_data = self._parse_title_details(title)
                mapped_data.update(title_data)

            # Process additional fields
            mapped_data.update(self._map_contact_information(raw_data))
            mapped_data.update(self._map_dates_and_metadata(raw_data))
            mapped_data.update(self._map_images(raw_data))

            # Add platform metadata
            mapped_data['platform'] = 'sooqcars'
            mapped_data['data_source'] = 'sooqcars_api'
            mapped_data['mapping_version'] = '1.0'

            # Final cleanup and validation
            mapped_data = self._cleanup_mapped_data(mapped_data)

            logger.debug(f"Successfully mapped SooqCars data for car: {mapped_data.get('title', 'Unknown')}")

        except Exception as e:
            logger.error(f"Error mapping SooqCars data: {e}", exc_info=True)
            mapped_data['mapping_errors'] = [str(e)]

        return mapped_data

    def _map_basic_api_fields(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Map basic fields directly from API response."""
        basic_data = {}

        # Direct field mappings
        field_mappings = {
            'id': 'external_id',
            'title_en': 'title',
            'title_ar': 'title_arabic',
            'price': 'price',
            'currency': 'currency',
            'approved_date': 'approved_date',
            'is_favorite': 'is_favorite'
        }

        for api_field, mapped_field in field_mappings.items():
            value = raw_data.get(api_field)
            if value is not None:
                if mapped_field == 'external_id':
                    basic_data[mapped_field] = str(value)
                elif mapped_field in ['title', 'title_arabic']:
                    basic_data[mapped_field] = clean_text(value)
                elif mapped_field == 'price':
                    price_value = safe_float_conversion(value)
                    if price_value and 100 <= price_value <= 500000:
                        basic_data[mapped_field] = price_value
                elif mapped_field == 'currency':
                    basic_data[mapped_field] = self._normalize_currency(value)
                else:
                    basic_data[mapped_field] = value

        # Set default currency if price exists but currency doesn't
        if 'price' in basic_data and 'currency' not in basic_data:
            basic_data['currency'] = 'OMR'

        return basic_data

    def _parse_title_details(self, title: str) -> Dict[str, Any]:
        """
        Parse car details from title string.

        SooqCars titles typically follow patterns like:
        "TOYOTA CAMRY 2020"
        "Mercedes C Class 2019"
        "BMW X5 2021 Full Option"

        Args:
            title (str): Car title to parse

        Returns:
            Dict[str, Any]: Extracted car details
        """
        title_data = {}

        if not title:
            return title_data

        # Clean and normalize title
        title_clean = clean_text(title).upper()

        # Extract brand using patterns
        brand = self._extract_brand_from_title(title_clean)
        if brand:
            title_data['brand'] = brand

        # Extract year
        year = parse_year_from_text(title_clean)
        if year:
            title_data['year'] = year

        # Extract model (everything between brand and year, or after brand if no year)
        model = self._extract_model_from_title(title_clean, brand, year)
        if model:
            title_data['model'] = model

        # Look for additional features in title
        features = self._extract_features_from_title(title_clean)
        if features:
            title_data['features'] = features
            title_data['description'] = f"Features: {', '.join(features)}"

        return title_data

    def _extract_brand_from_title(self, title: str) -> Optional[str]:
        """Extract brand from title using pattern matching."""
        title_lower = title.lower()

        for pattern, brand_name in self.brand_patterns.items():
            if re.search(pattern, title_lower, re.IGNORECASE):
                return brand_name

        # If no pattern matched, try to get first word as potential brand
        words = title.split()
        if words:
            first_word = words[0].strip()
            if len(first_word) > 2 and first_word.isalpha():
                return normalize_brand_name(first_word)

        return None

    def _extract_model_from_title(self, title: str, brand: Optional[str], year: Optional[int]) -> Optional[str]:
        """Extract model from title after removing brand and year."""
        if not title:
            return None

        # Remove brand from title
        title_without_brand = title
        if brand:
            # Create pattern to remove brand
            brand_pattern = re.escape(brand.upper())
            title_without_brand = re.sub(brand_pattern, '', title, flags=re.IGNORECASE).strip()

        # Remove year from title
        title_without_year = title_without_brand
        if year:
            year_pattern = r'\b' + str(year) + r'\b'
            title_without_year = re.sub(year_pattern, '', title_without_brand).strip()

        # Clean up the remaining text to get model
        model_text = title_without_year.strip()

        # Remove common non-model words
        non_model_words = [
            'for', 'sale', 'car', 'auto', 'vehicle', 'full', 'option', 'options',
            'good', 'condition', 'excellent', 'perfect', 'clean', 'gcc', 'agent',
            'maintained', 'low', 'mileage', 'km', 'kms', 'urgent', 'quick'
        ]

        model_words = []
        for word in model_text.split():
            if word.lower() not in non_model_words and len(word) > 1:
                model_words.append(word)

        if model_words:
            # Take first 3 words as model (most models are 1-3 words)
            model = ' '.join(model_words[:3]).title()
            return model if len(model) > 1 else None

        return None

    def _extract_features_from_title(self, title: str) -> List[str]:
        """Extract features mentioned in title."""
        features = []
        title_lower = title.lower()

        # Common features mentioned in SooqCars titles
        feature_patterns = {
            r'\bfull\s+option\b': 'Full Option',
            r'\bgcc\b': 'GCC Specs',
            r'\bagent\s+maintained\b': 'Agent Maintained',
            r'\blow\s+mileage\b': 'Low Mileage',
            r'\bsingle\s+owner\b': 'Single Owner',
            r'\baccident\s+free\b': 'Accident Free',
            r'\bfull\s+service\s+history\b': 'Full Service History',
            r'\bwarranty\b': 'Warranty',
            r'\binsurance\b': 'Insurance',
            r'\bsunroof\b': 'Sunroof',
            r'\bleather\b': 'Leather Interior',
            r'\bnavigation\b': 'Navigation System',
            r'\bcamera\b': 'Camera',
            r'\bturbo\b': 'Turbo',
            r'\bdiesel\b': 'Diesel Engine',
            r'\bhybrid\b': 'Hybrid',
            r'\belectric\b': 'Electric',
            r'\b4wd\b': '4WD',
            r'\bawd\b': 'AWD',
            r'\bmanual\b': 'Manual Transmission',
            r'\bautomatic\b': 'Automatic Transmission'
        }

        for pattern, feature_name in feature_patterns.items():
            if re.search(pattern, title_lower):
                features.append(feature_name)

        return features

    def _map_contact_information(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Map contact and seller information."""
        contact_data = {}

        # Phone number processing
        phone = raw_data.get('phone_number')
        if phone:
            cleaned_phone = self._format_oman_phone_number(phone)
            if cleaned_phone:
                contact_data['phone_number'] = cleaned_phone

        # Default location for SooqCars (Oman-based)
        contact_data['location'] = 'Oman'
        contact_data['country'] = 'Oman'

        return contact_data

    def _map_dates_and_metadata(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Map date fields and metadata."""
        date_data = {}

        # Approved date (when listing was approved on platform)
        approved_date = raw_data.get('approved_date')
        if approved_date:
            try:
                # SooqCars dates are typically in ISO format
                if isinstance(approved_date, str):
                    # Handle various date formats
                    date_formats = [
                        '%Y-%m-%d %H:%M:%S',
                        '%Y-%m-%d',
                        '%Y-%m-%dT%H:%M:%S',
                        '%Y-%m-%dT%H:%M:%SZ'
                    ]

                    for fmt in date_formats:
                        try:
                            parsed_date = datetime.strptime(approved_date, fmt)
                            date_data['approved_date'] = timezone.make_aware(parsed_date)
                            break
                        except ValueError:
                            continue

                    # If no format worked, try ISO parsing
                    if 'approved_date' not in date_data:
                        try:
                            date_data['approved_date'] = datetime.fromisoformat(
                                approved_date.replace('Z', '+00:00')
                            )
                        except ValueError:
                            logger.warning(f"Could not parse approved_date: {approved_date}")

            except Exception as e:
                logger.warning(f"Error parsing approved_date: {e}")

        # Add current timestamp as scraped_at
        date_data['scraped_at'] = timezone.now()

        # Is favorite flag
        is_favorite = raw_data.get('is_favorite')
        if is_favorite is not None:
            date_data['is_favorite'] = bool(is_favorite)

        return date_data

    def _map_images(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Map image information."""
        image_data = {}

        # Main image
        main_image = raw_data.get('main_image')
        if main_image and isinstance(main_image, str) and main_image.strip():
            image_data['main_image'] = main_image.strip()
            image_data['images'] = [main_image.strip()]

        return image_data

    def _format_oman_phone_number(self, phone: str) -> Optional[str]:
        """
        Format phone number specifically for Oman (SooqCars market).

        Args:
            phone (str): Raw phone number from API

        Returns:
            Optional[str]: Formatted phone number or None if invalid
        """
        if not phone:
            return None

        # Remove all non-digit characters except +
        cleaned = re.sub(r'[^\d+]', '', str(phone))

        # Handle various Oman phone number formats
        if cleaned.startswith('+968'):
            # Already in international format
            if len(cleaned) == 12:  # +968 + 8 digits
                return cleaned
        elif cleaned.startswith('968'):
            # Missing + sign
            if len(cleaned) == 11:  # 968 + 8 digits
                return f"+{cleaned}"
        elif len(cleaned) == 8:
            # Local Oman number (add country code)
            # Oman mobile numbers typically start with 9
            if cleaned.startswith(('9', '7', '2')):
                return f"+968{cleaned}"
        elif cleaned.startswith('+') and len(cleaned) >= 10:
            # Other international format
            return cleaned

        # If we can't determine a valid format, log warning and return None
        logger.warning(f"Could not format SooqCars phone number: {phone}")
        return None

    def _normalize_currency(self, currency: str) -> str:
        """Normalize currency code for SooqCars."""
        if not currency:
            return 'OMR'  # Default for SooqCars

        currency_lower = currency.lower().strip()
        return self.currency_map.get(currency_lower, currency.upper())

    def _cleanup_mapped_data(self, mapped_data: Dict[str, Any]) -> Dict[str, Any]:
        """Final cleanup and validation of mapped data."""
        # Remove empty values
        cleaned_data = {
            key: value for key, value in mapped_data.items()
            if value is not None and value != '' and value != []
        }

        # Ensure essential fields are present
        if 'external_id' not in cleaned_data:
            # Generate a fallback ID if missing
            if 'title' in cleaned_data:
                import hashlib
                title_hash = hashlib.md5(cleaned_data['title'].encode()).hexdigest()[:8]
                cleaned_data['external_id'] = f"sooq_{title_hash}"
            else:
                cleaned_data['external_id'] = f"sooq_{int(timezone.now().timestamp())}"

        # Ensure title exists
        if 'title' not in cleaned_data or len(cleaned_data.get('title', '')) < 5:
            # Try to construct title from available data
            title_parts = []
            if cleaned_data.get('brand'):
                title_parts.append(cleaned_data['brand'])
            if cleaned_data.get('model'):
                title_parts.append(cleaned_data['model'])
            if cleaned_data.get('year'):
                title_parts.append(str(cleaned_data['year']))

            if title_parts:
                cleaned_data['title'] = ' '.join(title_parts)
            else:
                cleaned_data['title'] = f"Car Listing {cleaned_data.get('external_id', 'Unknown')}"

        # Ensure currency is set if price exists
        if 'price' in cleaned_data and 'currency' not in cleaned_data:
            cleaned_data['currency'] = 'OMR'

        # Add default location if missing
        if 'location' not in cleaned_data:
            cleaned_data['location'] = 'Oman'

        # Validate price range
        if 'price' in cleaned_data:
            price = cleaned_data['price']
            if not isinstance(price, (int, float)) or price < 100 or price > 500000:
                logger.warning(f"Removing invalid price: {price}")
                cleaned_data.pop('price', None)
                cleaned_data.pop('currency', None)

        # Validate year range
        if 'year' in cleaned_data:
            year = cleaned_data['year']
            current_year = timezone.now().year
            if not isinstance(year, int) or year < 1950 or year > current_year + 1:
                logger.warning(f"Removing invalid year: {year}")
                cleaned_data.pop('year', None)

        return cleaned_data

    def create_url_from_id(self, external_id: str) -> str:
        """
        Create SooqCars URL from external ID.

        Args:
            external_id (str): Car ID from SooqCars

        Returns:
            str: Constructed URL for the car listing
        """
        if not external_id:
            return ""

        # SooqCars URL pattern (adjust based on actual site structure)
        base_url = "https://sooq-cars.com"
        return f"{base_url}/car/{external_id}"

    def validate_mapped_data(self, mapped_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validate mapped SooqCars data.

        Args:
            mapped_data (Dict[str, Any]): Mapped data to validate

        Returns:
            Tuple[bool, List[str]]: (is_valid, list of error messages)
        """
        errors = []

        if not mapped_data:
            return False, ["No data provided"]

        # Check for essential fields
        if not mapped_data.get('title') and not mapped_data.get('external_id'):
            errors.append("SooqCars data missing both title and ID")

        # Validate price if present
        if 'price' in mapped_data:
            price = mapped_data['price']
            try:
                price_int = int(mapped_data['price'])
                if price_int <= 0 or price_int > 500000:
                    errors.append(f"Invalid price in SooqCars data: {price_int}")
            except (ValueError, TypeError):
                errors.append(f"Invalid price in SooqCars data: {price}")

        # Validate year if present (use dynamic year limit)
        max_year = timezone.now().year + 1
        if 'year' in mapped_data:
            year = mapped_data['year']
            if not isinstance(year, int) or year < 1950 or year > max_year:
                errors.append(f"Invalid year in SooqCars data: {year}")

        is_valid = len(errors) == 0
        if errors:
            for error in errors:
                logger.warning(error)

        return is_valid, errors

    def validate_api_response(self, api_data: Dict[str, Any]) -> bool:
        """
        Validate that API response has expected structure.
        """
        if not isinstance(api_data, dict):
            return False

        # Check for basic required fields
        required_fields = ['id']
        for field in required_fields:
            if field not in api_data:
                return False

        return True

    def extract_brand_model_year_from_title(self, title: str) -> Tuple[Optional[str], Optional[str], Optional[int]]:
        """
        Extract brand, model, and year from title.

        This is a convenience method that combines the individual extraction methods.

        Args:
            title (str): Car title to parse

        Returns:
            Tuple[Optional[str], Optional[str], Optional[int]]: (brand, model, year)
        """
        if not title:
            return None, None, None

        title_clean = clean_text(title).upper()

        brand = self._extract_brand_from_title(title_clean)
        year = parse_year_from_text(title_clean)
        model = self._extract_model_from_title(title_clean, brand, year)

        return brand, model, year

    def get_mapping_stats(self) -> Dict[str, Any]:
        """Get statistics about the mapping capabilities."""
        return {
            'brand_patterns': len(self.brand_patterns),
            'currency_mappings': len(self.currency_map),
            'handles_api_data': True,
            'handles_title_parsing': True,
            'handles_phone_formatting': True,
            'default_country': 'Oman',
            'default_currency': 'OMR',
            'primary_data_source': 'title_parsing'
        }

    def get_supported_brands(self) -> List[str]:
        """Get list of brands that can be extracted from titles."""
        return list(set(self.brand_patterns.values()))

    def test_title_parsing(self, title: str) -> Dict[str, Any]:
        """
        Test title parsing with detailed breakdown.

        This method is useful for debugging and testing the title parsing logic.

        Args:
            title (str): Title to test

        Returns:
            Dict[str, Any]: Detailed parsing results
        """
        if not title:
            return {'error': 'No title provided'}

        results = {
            'original_title': title,
            'cleaned_title': clean_text(title).upper(),
            'extracted_data': {}
        }

        # Test each extraction method
        try:
            brand = self._extract_brand_from_title(results['cleaned_title'])
            year = parse_year_from_text(results['cleaned_title'])
            model = self._extract_model_from_title(results['cleaned_title'], brand, year)
            features = self._extract_features_from_title(results['cleaned_title'])

            results['extracted_data'] = {
                'brand': brand,
                'model': model,
                'year': year,
                'features': features,
                'parsing_successful': bool(brand or model or year)
            }

        except Exception as e:
            results['error'] = str(e)

        return results

    def _normalize_price(self, value: Any) -> Optional[float]:
        """Normalize price values for SooqCars."""
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            # Extract numbers from string
            numbers = re.findall(r'\d+\.?\d*', value.replace(',', ''))
            return float(numbers[0]) if numbers else None
        return None

    def _normalize_year(self, value: Any) -> Optional[int]:
        """Normalize year values for SooqCars."""
        if isinstance(value, int):
            return value if 1950 <= value <= 2030 else None
        if isinstance(value, str):
            year_match = re.search(r'\b(19|20)\d{2}\b', value)
            if year_match:
                year = int(year_match.group())
                return year if 1950 <= year <= 2030 else None
        return None

    def _normalize_phone_number(self, value: str) -> Optional[str]:
        """Normalize phone numbers for Oman format."""
        if not value:
            return None

        # Clean phone number - keep only digits and +
        clean_phone = re.sub(r'[^\d\+]', '', value)

        # Oman phone number patterns
        if clean_phone.startswith('+968'):
            return clean_phone
        elif clean_phone.startswith('968'):
            return '+' + clean_phone
        elif len(clean_phone) == 8 and clean_phone.startswith(('9', '7', '8')):
            return '+968' + clean_phone

        return clean_phone if len(clean_phone) >= 8 else None

    def _normalize_text_field(self, value: str) -> str:
        """Normalize text fields for consistent formatting."""
        if not value:
            return value

        # Clean and title case for brand/model names
        cleaned = re.sub(r'\s+', ' ', value.strip())

        # Handle common abbreviations
        abbreviations = {
            'SE': 'SE', 'LE': 'LE', 'EX': 'EX', 'LX': 'LX',
            'LIMITED': 'Limited', 'SPORT': 'Sport'
        }

        for abbr, replacement in abbreviations.items():
            cleaned = re.sub(rf'\b{abbr}\b', replacement, cleaned, flags=re.IGNORECASE)

        return cleaned.title()

    def _clean_mapped_data(self, mapped_data: Dict[str, Any]) -> Dict[str, Any]:
        """Clean and validate final mapped data."""
        cleaned = {}

        for key, value in mapped_data.items():
            if value is not None:
                if isinstance(value, str):
                    cleaned_value = value.strip()
                    if cleaned_value:
                        cleaned[key] = cleaned_value
                elif isinstance(value, list) and len(value) > 0:
                    cleaned[key] = value
                elif not isinstance(value, str):
                    cleaned[key] = value

        return cleaned


