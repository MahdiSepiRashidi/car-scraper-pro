"""
Base field mapper class for converting platform-specific data to standardized format.

This module provides the abstract base class and common functionality for all
platform-specific field mappers. It defines the interface and shared utilities
that all mappers must implement or can use.

Classes:
    BaseFieldMapper: Abstract base class for all platform mappers

The base mapper provides:
- Common field mapping patterns
- Data validation and cleaning utilities
- Brand/model normalization functions
- Price and currency handling
- Phone number formatting
- Image URL processing
"""

import re
import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List, Tuple, Union
from decimal import Decimal
from datetime import datetime

from django.utils import timezone
from apps.common.utils import (
    clean_text, normalize_brand_name, safe_int_conversion,
    safe_float_conversion, parse_year_from_text, normalize_phone_number
)
from apps.common.validators import validate_price_range, validate_year_range

logger = logging.getLogger(__name__)


class BaseFieldMapper(ABC):
    """
    Abstract base class for platform-specific field mappers.

    This class defines the interface that all platform mappers must implement
    and provides common utilities for data mapping and validation.

    Subclasses must implement:
    - map_fields(): Main mapping method
    - get_platform_name(): Return platform identifier
    - validate_mapped_data(): Platform-specific validation

    Common functionality provided:
    - Brand name normalization
    - Price extraction and conversion
    - Year parsing from text
    - Phone number formatting
    - URL validation and construction
    - Image processing
    """

    def __init__(self):
        """Initialize the mapper with common configurations."""
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

        # Common brand patterns for normalization
        self.common_brands = {
            'TOYOTA': ['toyota', 'toyata', 'toyoto'],
            'HONDA': ['honda', 'handa'],
            'NISSAN': ['nissan', 'nisan', 'nissaan'],
            'HYUNDAI': ['hyundai', 'hyuandai', 'hundai'],
            'KIA': ['kia', 'kea'],
            'MAZDA': ['mazda', 'mazdaa'],
            'FORD': ['ford', 'foard'],
            'CHEVROLET': ['chevrolet', 'chevy', 'chevrolat'],
            'BMW': ['bmw', 'b.m.w', 'beamer'],
            'MERCEDES-BENZ': ['mercedes', 'mercedes-benz', 'merc', 'mb'],
            'AUDI': ['audi', 'awdi'],
            'VOLKSWAGEN': ['volkswagen', 'vw', 'volks'],
            'LEXUS': ['lexus', 'lexas'],
            'INFINITI': ['infiniti', 'infinity'],
            'ACURA': ['acura', 'acira'],
            'MITSUBISHI': ['mitsubishi', 'mitsubushi'],
            'SUBARU': ['subaru', 'subary'],
            'JEEP': ['jeep', 'jep'],
            'LAND ROVER': ['land rover', 'landrover', 'range rover'],
            'PORSCHE': ['porsche', 'porsh'],
            'JAGUAR': ['jaguar', 'jaguaar'],
        }

        # Common fuel type mappings
        self.fuel_type_mapping = {
            'PETROL': ['petrol', 'gasoline', 'gas', 'benzin', 'بنزين'],
            'DIESEL': ['diesel', 'gasoil', 'ديزل'],
            'HYBRID': ['hybrid', 'هايبرد'],
            'ELECTRIC': ['electric', 'ev', 'كهربائي'],
            'LPG': ['lpg', 'gas lpg'],
            'CNG': ['cng', 'compressed natural gas'],
        }

        # Common transmission mappings
        self.transmission_mapping = {
            'AUTOMATIC': ['automatic', 'auto', 'اوتوماتيك'],
            'MANUAL': ['manual', 'stick', 'يدوي'],
            'CVT': ['cvt', 'continuously variable'],
            'SEMI_AUTOMATIC': ['semi-automatic', 'semi automatic'],
        }

        # Common color mappings
        self.color_mapping = {
            'WHITE': ['white', 'أبيض'],
            'BLACK': ['black', 'أسود'],
            'SILVER': ['silver', 'فضي'],
            'GRAY': ['gray', 'grey', 'رمادي'],
            'BLUE': ['blue', 'أزرق'],
            'RED': ['red', 'أحمر'],
            'GREEN': ['green', 'أخضر'],
            'YELLOW': ['yellow', 'أصفر'],
            'BROWN': ['brown', 'بني'],
            'GOLD': ['gold', 'ذهبي'],
            'BEIGE': ['beige', 'بيج'],
            'MAROON': ['maroon', 'عنابي'],
        }

        # Common currencies and their conversions to OMR
        self.currency_rates = {
            'OMR': 1.0,  # Base currency
            'USD': 0.385,  # 1 USD = 0.385 OMR (approximate)
            'EUR': 0.415,  # 1 EUR = 0.415 OMR (approximate)
            'AED': 0.105,  # 1 AED = 0.105 OMR (approximate)
            'SAR': 0.103,  # 1 SAR = 0.103 OMR (approximate)
            'KWD': 1.27,  # 1 KWD = 1.27 OMR (approximate)
            'QAR': 0.106,  # 1 QAR = 0.106 OMR (approximate)
        }
        self.preserve_unmapped_fields = True  # Enable preservation of unmapped fields
        self.important_fields = {
            'id', 'external_id', 'listing_url', 'title', 'brand', 'model',
            'year', 'price', 'currency', 'mileage', 'location', 'phone_number',
            'images', 'main_image', 'description', 'fuel_type', 'transmission'
        }

    def map_fields(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Map fields با لاگ کامل
        """
        self.logger.info("=" * 80)
        self.logger.info(f"START: Mapping fields - {self.__class__.__name__}")
        self.logger.info("=" * 80)

        self.logger.info(f"\n Input raw_data:")
        self.logger.info(f"   - Type: {type(raw_data)}")
        self.logger.info(f"   - Keys: {list(raw_data.keys()) if raw_data else 'None'}")
        self.logger.info(f"   - Length: {len(raw_data) if raw_data else 0}")

        if not raw_data:
            self.logger.error(" raw_data is empty or None!")
            return {}

        mapped_data = {}

        # Map هر فیلد
        for target_field, possible_sources in self.field_mappings.items():
            self.logger.debug(f"\n   Mapping '{target_field}'...")
            self.logger.debug(f"      Possible sources: {possible_sources}")

            value = None
            source_used = None

            # پیدا کردن اولین source موجود
            for source in possible_sources:
                if source in raw_data and raw_data[source]:
                    value = raw_data[source]
                    source_used = source
                    break

            if value is not None:
                mapped_data[target_field] = value
                self.logger.debug(f"    Mapped from '{source_used}': {str(value)[:50]}")
            else:
                self.logger.debug(f"     Not found in any source")

        self.logger.info(f"\n Output mapped_data:")
        self.logger.info(f"   - Mapped fields: {len(mapped_data)}")
        self.logger.info(f"   - Keys: {list(mapped_data.keys())}")

        # مقایسه
        input_keys = set(raw_data.keys())
        output_keys = set(mapped_data.keys())
        lost_keys = input_keys - output_keys

        if lost_keys:
            self.logger.warning(f"\n  Keys lost during mapping:")
            for key in list(lost_keys)[:10]:
                self.logger.warning(f"      - {key}")

        self.logger.info("=" * 80)
        self.logger.info(f" END: Mapping complete")
        self.logger.info("=" * 80)

        return mapped_data

    @abstractmethod
    def get_platform_name(self) -> str:
        """
        Return the platform identifier.

        Returns:
            str: Platform name (e.g., 'dubizzle', 'opensooq')
        """
        pass

    @abstractmethod
    def validate_mapped_data(self, mapped_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validate mapped data for platform-specific requirements.

        Args:
            mapped_data (Dict[str, Any]): Mapped data to validate

        Returns:
            Tuple[bool, List[str]]: (is_valid, error_messages)
        """
        pass

    def normalize_brand_name(self, brand_text: str) -> Optional[str]:
        """
        Normalize brand name to standard format.

        Args:
            brand_text (str): Raw brand text from scraper

        Returns:
            Optional[str]: Normalized brand name or None
        """
        if not brand_text:
            return None

        cleaned_brand = clean_text(brand_text).upper()

        # Direct mapping check
        for standard_brand, variations in self.common_brands.items():
            if cleaned_brand in [v.upper() for v in variations]:
                return standard_brand

            # Partial match for brands like "MERCEDES-BENZ"
            if any(variation.upper() in cleaned_brand for variation in variations):
                return standard_brand

        # If no mapping found, return cleaned version
        return cleaned_brand.title()

    def extract_price_and_currency(self, price_text: str) -> Tuple[Optional[float], Optional[str]]:
        """
        Extract price value and currency from text.

        Args:
            price_text (str): Raw price text

        Returns:
            Tuple[Optional[float], Optional[str]]: (price_value, currency_code)
        """
        if not price_text:
            return None, None

        # Clean and normalize price text
        price_text = clean_text(price_text).upper()

        # Remove common words
        price_text = re.sub(r'\b(PRICE|ASKING|COST|FOR|SALE)\b', '', price_text)

        # Extract currency
        currency = None
        currency_patterns = {
            'OMR': [r'OMR', r'R\.O', r'RIAL'],
            'USD': [r'USD', r'\$', r'DOLLAR'],
            'EUR': [r'EUR', r'€', r'EURO'],
            'AED': [r'AED', r'DIRHAM'],
            'SAR': [r'SAR', r'RIYAL'],
            'KWD': [r'KWD', r'DINAR'],
            'QAR': [r'QAR', r'QATARI'],
        }

        for curr_code, patterns in currency_patterns.items():
            for pattern in patterns:
                if re.search(pattern, price_text):
                    currency = curr_code
                    break
            if currency:
                break

        # Extract numeric value
        price_match = re.search(r'[\d,]+\.?\d*', price_text)
        if price_match:
            price_str = price_match.group().replace(',', '')
            try:
                price_value = float(price_str)
                return price_value, currency or 'OMR'  # Default to OMR
            except ValueError:
                return None, None

        return None, None

    def convert_price_to_omr(self, price: float, currency: str) -> float:
        """
        Convert price to OMR using exchange rates.

        Args:
            price (float): Price value
            currency (str): Source currency code

        Returns:
            float: Price in OMR
        """
        if currency == 'OMR':
            return price

        rate = self.currency_rates.get(currency, 1.0)
        return price * rate

    def normalize_fuel_type(self, fuel_text: str) -> Optional[str]:
        """
        Normalize fuel type to standard format.

        Args:
            fuel_text (str): Raw fuel type text

        Returns:
            Optional[str]: Normalized fuel type
        """
        if not fuel_text:
            return None

        cleaned_fuel = clean_text(fuel_text).lower()

        for standard_fuel, variations in self.fuel_type_mapping.items():
            if any(variation.lower() in cleaned_fuel for variation in variations):
                return standard_fuel

        return cleaned_fuel.upper()

    def normalize_transmission(self, transmission_text: str) -> Optional[str]:
        """
        Normalize transmission type to standard format.

        Args:
            transmission_text (str): Raw transmission text

        Returns:
            Optional[str]: Normalized transmission type
        """
        if not transmission_text:
            return None

        cleaned_transmission = clean_text(transmission_text).lower()

        for standard_transmission, variations in self.transmission_mapping.items():
            if any(variation.lower() in cleaned_transmission for variation in variations):
                return standard_transmission

        return cleaned_transmission.upper()

    def normalize_color(self, color_text: str) -> Optional[str]:
        """
        Normalize color to standard format.

        Args:
            color_text (str): Raw color text

        Returns:
            Optional[str]: Normalized color
        """
        if not color_text:
            return None

        cleaned_color = clean_text(color_text).lower()

        for standard_color, variations in self.color_mapping.items():
            if any(variation.lower() in cleaned_color for variation in variations):
                return standard_color

        return cleaned_color.upper()

    def extract_year_from_text(self, text: str) -> Optional[int]:
        """
        Extract year from text using common patterns.

        Args:
            text (str): Text to extract year from

        Returns:
            Optional[int]: Extracted year or None
        """
        return parse_year_from_text(text)

    def format_phone_number(self, phone_text: str, country_code: str = 'OM') -> Optional[str]:
        """
        Format phone number to standard format.

        Args:
            phone_text (str): Raw phone number text
            country_code (str): Country code (default: OM for Oman)

        Returns:
            Optional[str]: Formatted phone number
        """
        return normalize_phone_number(phone_text, country_code)

    def validate_and_clean_url(self, url: str) -> Optional[str]:
        """
        Validate and clean URL.

        Args:
            url (str): URL to validate and clean

        Returns:
            Optional[str]: Clean URL or None if invalid
        """
        if not url:
            return None

        # Basic URL cleaning
        url = url.strip()

        # Add https if no protocol specified
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url

        # Basic URL validation
        url_pattern = re.compile(
            r'^https?://'  # http:// or https://
            r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain...
            r'localhost|'  # localhost...
            r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
            r'(?::\d+)?'  # optional port
            r'(?:/?|[/?]\S+)$', re.IGNORECASE)

        if url_pattern.match(url):
            return url

        return None

    def process_images(self, images_data: Union[str, List[str], Dict]) -> List[str]:
        """
        Process and validate image URLs.

        Args:
            images_data: Raw images data (string, list, or dict)

        Returns:
            List[str]: List of valid image URLs
        """
        image_urls = []

        if isinstance(images_data, str):
            # Single image URL or comma-separated URLs
            urls = [url.strip() for url in images_data.split(',')]
            image_urls.extend(urls)
        elif isinstance(images_data, list):
            # List of URLs
            image_urls.extend([str(url) for url in images_data])
        elif isinstance(images_data, dict):
            # Dictionary with image information
            for key, value in images_data.items():
                if isinstance(value, str) and ('http' in value or 'www' in value):
                    image_urls.append(value)
                elif isinstance(value, list):
                    image_urls.extend([str(url) for url in value])

        # Validate and clean URLs
        valid_urls = []
        for url in image_urls:
            clean_url = self.validate_and_clean_url(url)
            if clean_url and self._is_image_url(clean_url):
                valid_urls.append(clean_url)

        return valid_urls

    def _is_image_url(self, url: str) -> bool:
        """
        Check if URL appears to be an image.

        Args:
            url (str): URL to check

        Returns:
            bool: True if URL appears to be an image
        """
        image_extensions = ('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp')
        return any(url.lower().endswith(ext) for ext in image_extensions)

    def extract_location_info(self, location_text: str) -> Dict[str, Optional[str]]:
        """
        Extract location information from text.

        Args:
            location_text (str): Raw location text

        Returns:
            Dict[str, Optional[str]]: Location information
        """
        if not location_text:
            return {'city': None, 'area': None, 'country': 'Oman'}

        location_text = clean_text(location_text)

        # Common Oman cities and areas
        oman_locations = {
            'MUSCAT': ['muscat', 'مسقط'],
            'SALALAH': ['salalah', 'صلالة'],
            'SOHAR': ['sohar', 'صحار'],
            'NIZWA': ['nizwa', 'نزوى'],
            'SUR': ['sur', 'صور'],
            'RUSTAQ': ['rustaq', 'الرستاق'],
            'BARKA': ['barka', 'البركة'],
            'IBRI': ['ibri', 'عبري'],
        }

        city = None
        for standard_city, variations in oman_locations.items():
            if any(var.lower() in location_text.lower() for var in variations):
                city = standard_city
                break

        return {
            'city': city,
            'area': location_text if not city else None,
            'country': 'Oman'
        }

    def calculate_data_completeness_score(self, mapped_data: Dict[str, Any]) -> float:
        """
        Calculate completeness score for mapped data.

        Args:
            mapped_data (Dict[str, Any]): Mapped car data

        Returns:
            float: Completeness score (0-100)
        """
        # Define field weights
        field_weights = {
            'title': 15,
            'price': 15,
            'brand': 10,
            'model': 10,
            'year': 8,
            'mileage': 8,
            'fuel_type': 5,
            'transmission': 5,
            'color': 5,
            'description': 7,
            'phone_number': 5,
            'location': 4,
            'images': 3,
        }

        total_score = 0
        max_possible_score = sum(field_weights.values())

        for field, weight in field_weights.items():
            if mapped_data.get(field):
                total_score += weight

        return (total_score / max_possible_score) * 100

    def map_raw_data(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Map raw data to standardized format with comprehensive field preservation.

        This method ensures maximum data retention while applying necessary transformations.
        """
        if not isinstance(raw_data, dict):
            return {}

        # Primary mapping through subclass implementation
        mapped_data = self.map_fields(raw_data)

        # Preserve important unmapped fields if enabled
        if self.preserve_unmapped_fields:
            mapped_data = self._preserve_important_fields(mapped_data, raw_data)

        # Final validation and cleanup
        return self._validate_and_clean(mapped_data)

    def _preserve_important_fields(self, mapped_data: Dict, raw_data: Dict) -> Dict:
        """
        Preserve important fields that weren't mapped by the main mapping logic.

        This ensures critical data isn't lost during the mapping process.
        """
        for field_name, field_value in raw_data.items():
            # Skip if field already mapped or is not valuable
            if field_name in mapped_data or not self._is_field_valuable(field_name, field_value):
                continue

            # Preserve important fields that are missing
            if (field_name in self.important_fields or
                    any(keyword in field_name.lower() for keyword in
                        ['id', 'url', 'phone', 'image', 'location'])):
                mapped_data[field_name] = field_value

        return mapped_data

    def _is_field_valuable(self, field_name: str, field_value: Any) -> bool:
        """
        Determine if a field contains valuable information worth preserving.

        Filters out null, empty, or meaningless values while preserving useful data.
        """
        if field_value is None:
            return False

        if isinstance(field_value, str):
            clean_value = field_value.strip().lower()
            if not clean_value or clean_value in {'null', 'undefined', 'none', 'n/a', ''}:
                return False
            return len(clean_value) > 1

        if isinstance(field_value, (list, dict)):
            return len(field_value) > 0

        if isinstance(field_value, (int, float)):
            return field_value != 0 or field_name in {'price', 'year', 'mileage'}

        return True

    def get_mapping_statistics(self, raw_data: Dict, mapped_data: Dict) -> Dict:
        """
        Generate comprehensive statistics about the mapping process.

        Useful for monitoring data quality and identifying mapping issues.
        """
        stats = {
            'total_raw_fields': len(raw_data),
            'total_mapped_fields': len(mapped_data),
            'field_retention_rate': len(mapped_data) / len(raw_data) if raw_data else 0,
            'preserved_important_fields': [],
            'lost_important_fields': [],
            'data_quality_score': 0
        }

        # Identify preserved and lost important fields
        for important_field in self.important_fields:
            if important_field in raw_data:
                if important_field in mapped_data:
                    stats['preserved_important_fields'].append(important_field)
                else:
                    stats['lost_important_fields'].append(important_field)

        # Calculate data quality score based on important field preservation
        if stats['preserved_important_fields'] or stats['lost_important_fields']:
            preserved_count = len(stats['preserved_important_fields'])
            total_important = preserved_count + len(stats['lost_important_fields'])
            stats['data_quality_score'] = preserved_count / total_important

        return stats