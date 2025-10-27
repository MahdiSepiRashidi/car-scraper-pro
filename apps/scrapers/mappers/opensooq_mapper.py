"""
OpenSooq field mapper for converting OpenSooq-specific data to standardized format.

This module handles the conversion of raw scraped data from OpenSooq to the
standardized internal car data format. OpenSooq uses Selenium + JSON-LD parsing
with simpler extraction methods compared to Dubizzle.

Classes:
    OpenSooqFieldMapper: Main mapper for OpenSooq car data

Data Sources Supported:
    - JSON-LD structured data
    - Basic HTML element extraction
    - Standard meta tags
"""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple, Union

from django.db import models

from apps.common.utils import (clean_text, safe_float_conversion,
                               safe_int_conversion)

from .base_mapper import BaseFieldMapper

logger = logging.getLogger(__name__)


class OpenSooqFieldMapper(BaseFieldMapper):
    """
    Field mapper for OpenSooq car listing data.

    This mapper handles OpenSooq's data structure which primarily includes:
    - JSON-LD structured data from the page
    - Basic HTML element extraction
    - Standard meta tag information

    OpenSooq typically has simpler data structure compared to Dubizzle.
    """

    def __init__(self):
        """Initialize OpenSooq mapper with platform-specific configurations."""
        super().__init__()

        # OpenSooq-specific brand patterns (Arabic and English)
        self.opensooq_brand_patterns = {
            'TOYOTA': ['toyota', 'تويوتا', 'تايوتا'],
            'HONDA': ['honda', 'هوندا', 'هونداي'],
            'NISSAN': ['nissan', 'نيسان', 'نيسسان'],
            'HYUNDAI': ['hyundai', 'هيونداي', 'هندي'],
            'KIA': ['kia', 'كيا'],
            'MAZDA': ['mazda', 'مازدا'],
            'FORD': ['ford', 'فورد'],
            'CHEVROLET': ['chevrolet', 'شيفروليه', 'شفروليت'],
            'BMW': ['bmw', 'بي ام دبليو', 'بمبليو'],
            'MERCEDES-BENZ': ['mercedes', 'مرسيدس', 'مرسيدس بنز'],
            'AUDI': ['audi', 'اودي'],
            'VOLKSWAGEN': ['volkswagen', 'فولكس فاجن', 'فولكس'],
            'LEXUS': ['lexus', 'لكزس'],
            'MITSUBISHI': ['mitsubishi', 'ميتسوبيشي'],
            'LAND ROVER': ['land rover', 'لاند روفر', 'رينج روفر'],
            'JEEP': ['jeep', 'جيب'],
            'PEUGEOT': ['peugeot', 'بيجو'],
            'RENAULT': ['renault', 'رينو'],
        }

        # Update common brands with OpenSooq-specific patterns
        self.common_brands.update(self.opensooq_brand_patterns)

        # OpenSooq-specific fuel types (Arabic support)
        self.opensooq_fuel_mapping = {
            'PETROL': ['petrol', 'gasoline', 'بنزين', 'بترول'],
            'DIESEL': ['diesel', 'ديزل', 'مازوت'],
            'HYBRID': ['hybrid', 'هايبرد', 'هجين'],
            'ELECTRIC': ['electric', 'كهربائي', 'كهرباء'],
            'LPG': ['lpg', 'غاز'],
        }

        # Update fuel mapping
        self.fuel_type_mapping.update(self.opensooq_fuel_mapping)

        # OpenSooq-specific field mappings
        self.field_mappings = {
            # Basic information
            'title': ['title', 'name', 'listing_title', 'ad_title', 'العنوان'],
            'description': ['description', 'details', 'body', 'الوصف'],
            'price': ['price', 'asking_price', 'السعر'],
            'currency': ['currency', 'price_currency', 'العملة'],

            # Car specifications
            'brand': ['brand', 'make', 'manufacturer', 'الماركة'],
            'model': ['model', 'car_model', 'الموديل'],
            'year': ['year', 'model_year', 'السنة'],
            'mileage': ['mileage', 'kilometers', 'km', 'المسافة'],
            'fuel_type': ['fuel_type', 'fuel', 'نوع الوقود'],
            'transmission': ['transmission', 'gearbox', 'ناقل الحركة'],
            'color': ['color', 'exterior_color', 'اللون'],
            # body_type removed - now determined from dictionary based on brand+model
            'engine_size': ['engine_size', 'engine_capacity', 'حجم المحرك'],

            # Contact information
            'phone_number': ['phone', 'phone_number', 'contact', 'رقم الهاتف'],
            'seller_name': ['seller_name', 'owner_name', 'اسم البائع'],
            'location': ['location', 'city', 'area', 'المنطقة'],

            # Media
            'images': ['images', 'photos', 'image_urls', 'الصور'],
            'main_image': ['main_image', 'primary_image', 'الصورة الرئيسية'],

            # Metadata
            'listing_url': ['url', 'listing_url', 'ad_url'],
            'external_id': ['id', 'listing_id', 'ad_id'],
            'posted_date': ['posted_date', 'created_date', 'تاريخ النشر'],
        }

    def get_platform_name(self) -> str:
        """Return platform identifier."""
        return 'opensooq'

    def map_fields(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Map OpenSooq-specific fields to standardized format.

        Args:
            raw_data: Raw scraped data from OpenSooq

        Returns:
            Dict containing mapped and standardized fields
        """
        self.logger.info("Starting OpenSooq field mapping...")

        mapped_data = super().map_fields(raw_data)

        # Process JSON-LD structured data if present
        if '@graph' in raw_data or 'Product' in str(raw_data):
            self.logger.info("Processing JSON-LD structured data...")
            # JSON-LD processing handled by parent mapper

        self.logger.info("OpenSooq field mapping completed successfully")
        return mapped_data



    def _map_from_json_ld(self, json_ld_data: Union[Dict, List], mapped_data: Dict[str, Any]):
        """
        Map fields from JSON-LD structured data.

        Args:
            json_ld_data: JSON-LD data structure
            mapped_data: Dictionary to update with mapped fields
        """
        if not json_ld_data:
            return

        # Handle list of JSON-LD objects
        if isinstance(json_ld_data, list):
            for item in json_ld_data:
                if isinstance(item, dict):
                    self._process_json_ld_item(item, mapped_data)
        elif isinstance(json_ld_data, dict):
            self._process_json_ld_item(json_ld_data, mapped_data)

    def _process_json_ld_item(self, item: Dict[str, Any], mapped_data: Dict[str, Any]):
        """Process individual JSON-LD item."""
        item_type = item.get('@type', '').lower()

        if item_type in ['product', 'car', 'vehicle', 'offer', 'classified']:
            # Basic information
            if 'name' in item:
                mapped_data['title'] = clean_text(item['name'])

            if 'description' in item:
                mapped_data['description'] = clean_text(item['description'])

            # Price information from offers
            if 'offers' in item:
                if isinstance(item['offers'], dict):
                    offer = item['offers']
                    self._process_offer_data(offer, mapped_data)
                elif isinstance(item['offers'], list) and item['offers']:
                    # Take first offer
                    offer = item['offers'][0]
                    self._process_offer_data(offer, mapped_data)

            # Images
            if 'image' in item:
                mapped_data['images'] = self.process_images(item['image'])

            # Additional properties (car specifications)
            if 'additionalProperty' in item and isinstance(item['additionalProperty'], list):
                for prop in item['additionalProperty']:
                    if isinstance(prop, dict):
                        self._map_json_ld_property(prop, mapped_data)

            # Location information
            if 'location' in item:
                if isinstance(item['location'], dict):
                    location = item['location'].get('name') or item['location'].get('address')
                    if location:
                        mapped_data['location'] = clean_text(str(location))
                else:
                    mapped_data['location'] = clean_text(str(item['location']))

    def _process_offer_data(self, offer: Dict[str, Any], mapped_data: Dict[str, Any]):
        """Process offer data from JSON-LD."""
        if 'price' in offer:
            price_text = str(offer['price'])
            price, currency = self.extract_price_and_currency(price_text)
            if price:
                mapped_data['price'] = price
                mapped_data['currency'] = currency

        if 'priceCurrency' in offer:
            mapped_data['currency'] = offer['priceCurrency']

        # Seller information
        if 'seller' in offer and isinstance(offer['seller'], dict):
            seller = offer['seller']
            if 'name' in seller:
                mapped_data['seller_name'] = clean_text(seller['name'])
            if 'telephone' in seller:
                phone = self.format_phone_number(seller['telephone'])
                if phone:
                    mapped_data['phone_number'] = phone

    def _map_json_ld_property(self, prop: Dict[str, Any], mapped_data: Dict[str, Any]):
        """Map additional properties from JSON-LD."""
        if 'name' not in prop or 'value' not in prop:
            return

        name = clean_text(prop['name']).lower()
        value = clean_text(str(prop['value']))

        if not value:
            return

        # Map based on property name (support both English and Arabic)
        if any(term in name for term in ['brand', 'make', 'ماركة', 'الماركة']):
            mapped_data['brand'] = self.normalize_brand_name(value)
        elif any(term in name for term in ['model', 'موديل', 'الموديل']):
            mapped_data['model'] = value
        elif any(term in name for term in ['year', 'سنة', 'السنة']):
            year = self.extract_year_from_text(value)
            if year:
                mapped_data['year'] = year
        elif any(term in name for term in ['mileage', 'kilometer', 'مسافة', 'كيلو']):
            mileage = safe_int_conversion(value)
            if mileage:
                mapped_data['mileage'] = mileage
        elif any(term in name for term in ['fuel', 'وقود']):
            mapped_data['fuel_type'] = self.normalize_fuel_type(value)
        elif any(term in name for term in ['transmission', 'ناقل']):
            mapped_data['transmission'] = self.normalize_transmission(value)
        elif any(term in name for term in ['color', 'لون']):
            mapped_data['color'] = self.normalize_color(value)
        elif any(term in name for term in ['phone', 'telephone', 'هاتف']):
            phone = self.format_phone_number(value)
            if phone:
                mapped_data['phone_number'] = phone
        elif any(term in name for term in ['engine', 'محرك']):
            mapped_data['engine_size'] = value

    def _map_from_html(self, html_data: Dict[str, Any], mapped_data: Dict[str, Any]):
        """
        Map fields from HTML extracted data.

        Args:
            html_data: Data extracted from HTML elements
            mapped_data: Dictionary to update with mapped fields
        """
        if not html_data:
            return

        # Direct field mappings from HTML data
        for field, possible_keys in self.field_mappings.items():
            if field in mapped_data and mapped_data[field]:
                continue  # Skip if already mapped

            for key in possible_keys:
                if key in html_data and html_data[key]:
                    value = html_data[key]

                    # Apply field-specific processing
                    self._process_html_field(field, value, mapped_data)
                    break

    def _process_html_field(self, field: str, value: Any, mapped_data: Dict[str, Any]):
        """Process individual HTML field value."""
        if field == 'price':
            price, currency = self.extract_price_and_currency(str(value))
            if price:
                mapped_data['price'] = price
                mapped_data['currency'] = currency or 'OMR'
        elif field == 'brand':
            mapped_data[field] = self.normalize_brand_name(str(value))
        elif field == 'year':
            year = self.extract_year_from_text(str(value))
            if year:
                mapped_data[field] = year
        elif field == 'mileage':
            mileage = safe_int_conversion(value)
            if mileage:
                mapped_data[field] = mileage
        elif field == 'phone_number':
            phone = self.format_phone_number(str(value))
            if phone:
                mapped_data[field] = phone
        elif field == 'fuel_type':
            mapped_data[field] = self.normalize_fuel_type(str(value))
        elif field == 'transmission':
            mapped_data[field] = self.normalize_transmission(str(value))
        elif field == 'color':
            mapped_data[field] = self.normalize_color(str(value))
        elif field == 'images':
            mapped_data[field] = self.process_images(value)
        elif field == 'external_id':
            # Extract numeric ID from string if needed
            id_match = re.search(r'\d+', str(value))
            if id_match:
                mapped_data[field] = id_match.group()
            else:
                mapped_data[field] = clean_text(str(value))
        else:
            mapped_data[field] = clean_text(str(value))

    def _map_from_meta_data(self, meta_data: Dict[str, Any], mapped_data: Dict[str, Any]):
        """
        Map fields from meta tags.

        Args:
            meta_data: Meta tag data
            mapped_data: Dictionary to update with mapped fields
        """
        if not meta_data:
            return

        # Common meta tag mappings
        meta_mappings = {
            'og:title': 'title',
            'og:description': 'description',
            'og:image': 'main_image',
            'og:url': 'listing_url',
            'twitter:title': 'title',
            'twitter:description': 'description',
            'twitter:image': 'main_image',
            'description': 'description',
        }

        for meta_key, field in meta_mappings.items():
            if meta_key in meta_data and meta_data[meta_key]:
                if field not in mapped_data or not mapped_data[field]:
                    value = clean_text(meta_data[meta_key])
                    if field == 'main_image':
                        clean_url = self.validate_and_clean_url(value)
                        if clean_url:
                            mapped_data[field] = clean_url
                    else:
                        mapped_data[field] = value

    def _post_process_mapped_data(self, mapped_data: Dict[str, Any]):
        """
        Post-process mapped data for OpenSooq-specific requirements.
        """
        # Extract car information from title if missing
        if mapped_data.get('title'):
            brand, model, year = self._extract_car_info_from_title(mapped_data['title'])

            if brand and not mapped_data.get('brand'):
                mapped_data['brand'] = brand
            if model and not mapped_data.get('model'):
                mapped_data['model'] = model
            if year and not mapped_data.get('year'):
                mapped_data['year'] = year

        # Handle Arabic numerals in year and mileage
        if mapped_data.get('year'):
            mapped_data['year'] = self._convert_arabic_numerals(str(mapped_data['year']))

        if mapped_data.get('mileage'):
            mapped_data['mileage'] = self._convert_arabic_numerals(str(mapped_data['mileage']))

        # Ensure images is a list
        if mapped_data.get('images') and not isinstance(mapped_data['images'], list):
            mapped_data['images'] = [mapped_data['images']]

        # Add main image from images list if not present
        if not mapped_data.get('main_image') and mapped_data.get('images'):
            mapped_data['main_image'] = mapped_data['images'][0]

        # Clean up empty fields
        mapped_data_clean = {k: v for k, v in mapped_data.items() if v is not None and v != ''}
        mapped_data.clear()
        mapped_data.update(mapped_data_clean)

    def _extract_car_info_from_title(self, title: str) -> Tuple[Optional[str], Optional[str], Optional[int]]:
        """
        Extract brand, model, and year from OpenSooq car title.

        OpenSooq titles often include Arabic text and different formats.

        Args:
            title (str): Car title text

        Returns:
            Tuple[Optional[str], Optional[str], Optional[int]]: (brand, model, year)
        """
        if not title:
            return None, None, None

        title_clean = clean_text(title).upper()

        # Extract year first
        year = self.extract_year_from_text(title_clean)

        # Extract brand (check both English and Arabic patterns)
        brand = None
        for standard_brand, variations in self.common_brands.items():
            for variation in variations:
                if variation.upper() in title_clean:
                    brand = standard_brand
                    break
            if brand:
                break

        # Extract model
        model = None
        if brand:
            # Remove brand and year from title to isolate model
            title_for_model = title_clean
            for variation in self.common_brands.get(brand, []):
                title_for_model = re.sub(rf'\b{re.escape(variation.upper())}\b', '', title_for_model)

            if year:
                title_for_model = re.sub(rf'\b{year}\b', '', title_for_model)

            # Clean up common words
            title_for_model = re.sub(r'\b(FOR|SALE|CARS|AUTO|CAR|VEHICLE|للبيع|سيارة)\b', '', title_for_model)
            title_for_model = title_for_model.strip()

            # Extract potential model (first 1-2 words)
            model_words = [word for word in title_for_model.split()[:2] if len(word) > 1]
            if model_words:
                model = ' '.join(model_words).title()

        return brand, model, year

    def _convert_arabic_numerals(self, text: str) -> Optional[int]:
        """
        Convert Arabic numerals to English numerals and extract integer.

        Args:
            text (str): Text containing numerals

        Returns:
            Optional[int]: Converted number or None
        """
        if not text:
            return None

        # Arabic to English numeral mapping
        arabic_to_english = {
            '٠': '0', '١': '1', '٢': '2', '٣': '3', '٤': '4',
            '٥': '5', '٦': '6', '٧': '7', '٨': '8', '٩': '9'
        }

        # Convert Arabic numerals to English
        english_text = text
        for arabic, english in arabic_to_english.items():
            english_text = english_text.replace(arabic, english)

        # Extract numeric value
        number_match = re.search(r'\d+', english_text)
        if number_match:
            try:
                return int(number_match.group())
            except ValueError:
                return None

        return None

    def validate_mapped_data(self, mapped_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validate mapped data for OpenSooq-specific requirements.

        Args:
            mapped_data (Dict[str, Any]): Mapped data to validate

        Returns:
            Tuple[bool, List[str]]: (is_valid, error_messages)
        """
        errors = []

        # Required fields validation
        required_fields = ['title']
        for field in required_fields:
            if not mapped_data.get(field):
                errors.append(f"Missing required field: {field}")

        # Price validation (if present)
        if mapped_data.get('price'):
            price = mapped_data['price']
            if not isinstance(price, (int, float)) or price <= 0:
                errors.append(f"Invalid price: {price}")
            elif price > 1000000:  # Very expensive car threshold
                errors.append(f"Price seems unreasonably high: {price}")

        # Year validation (if present)
        if mapped_data.get('year'):
            year = mapped_data['year']
            if not isinstance(year, int) or year < 1950 or year > 2025:
                errors.append(f"Invalid year: {year}")

        # Mileage validation (if present)
        if mapped_data.get('mileage'):
            mileage = mapped_data['mileage']
            if not isinstance(mileage, (int, float)) or mileage < 0 or mileage > 1000000:
                errors.append(f"Invalid mileage: {mileage}")

        # URL validation
        if mapped_data.get('listing_url'):
            if not mapped_data['listing_url'].startswith(('http://', 'https://')):
                errors.append("Invalid listing URL")

        # Phone number validation (basic)
        if mapped_data.get('phone_number'):
            phone = mapped_data['phone_number']
            if not re.match(r'^[\+\d\s\-\(\)]+$', phone):
                errors.append(f"Invalid phone number format: {phone}")

        is_valid = len(errors) == 0
        return is_valid, errors

    def get_mapping_stats(self) -> Dict[str, Any]:
        """Get mapping statistics and capabilities."""
        return {
            'platform': 'opensooq',
            'supported_data_sources': ['json_ld', 'html', 'meta_tags'],
            'field_mappings_count': len(self.field_mappings),
            'brand_patterns_count': len(self.common_brands),
            'supports_arabic_content': True,
            'supports_arabic_numerals': True,
            'data_quality_scoring': True,
            'handles_currency_conversion': True,
            'handles_location_extraction': True,
        }

    def _process_field_value(self, field_name: str, value: Any) -> Any:
        """Apply field-specific processing for OpenSooq data."""
        if field_name == 'price':
            price, currency = self.extract_price_and_currency(str(value))
            return price if price else value
        elif field_name == 'brand':
            return self.normalize_brand_name(str(value))
        elif field_name == 'year':
            year = self.extract_year_from_text(str(value))
            return year if year else value
        elif field_name == 'mileage':
            from apps.common.utils import safe_int_conversion
            mileage = safe_int_conversion(value)
            return mileage if mileage else value
        elif field_name == 'phone_number':
            return self.format_phone_number(str(value))
        elif field_name == 'images':
            return self.process_images(value)
        else:
            from apps.common.utils import clean_text
            return clean_text(str(value))

    def _clean_mapped_data(self, mapped_data: Dict[str, Any]) -> Dict[str, Any]:
        """Clean and validate mapped data for OpenSooq."""
        cleaned = {}

        for key, value in mapped_data.items():
            if value is not None:
                if isinstance(value, str) and value.strip():
                    cleaned[key] = value.strip()
                elif not isinstance(value, str):
                    cleaned[key] = value

        return cleaned

    def _extract_id_from_url(self, url: str) -> Optional[str]:
        """Extract external ID from OpenSooq URL patterns."""
        if not url:
            return None

        # Pattern for OpenSooq URLs: /search/269896843
        id_match = re.search(r'/search/(\d+)', url)
        if id_match:
            return id_match.group(1)

        # Alternative patterns
        id_match = re.search(r'/(\d+)(?:\?|$)', url)
        if id_match:
            return id_match.group(1)

        return None
