"""
Dubizzle field mapper for converting Dubizzle-specific data to standardized format.

This module handles the conversion of raw scraped data from Dubizzle to the
standardized internal car data format. Dubizzle uses Selenium + JSON-LD +
dataLayer + HTML extraction methods, so this mapper handles multiple data sources.

Classes:
    DubizzleFieldMapper: Main mapper for Dubizzle car data

Data Sources Supported:
    - JSON-LD structured data
    - JavaScript dataLayer objects
    - HTML element extraction
    - Meta tag information
"""

import re
import json
import logging
from typing import Dict, Any, Optional, List, Tuple, Union

from .base_mapper import BaseFieldMapper
from apps.common.utils import clean_text, safe_int_conversion, safe_float_conversion

logger = logging.getLogger(__name__)


class DubizzleFieldMapper(BaseFieldMapper):
    """
    Field mapper for Dubizzle car listing data.

    This mapper handles Dubizzle's complex data structure which can include:
    - JSON-LD structured data from the page
    - dataLayer objects from Google Analytics
    - Standard HTML element extraction
    - Meta tags and structured markup

    Dubizzle-specific field mappings and data processing logic.
    """

    def __init__(self):
        """Initialize Dubizzle mapper with platform-specific configurations."""
        super().__init__()

        # Dubizzle-specific brand patterns
        self.dubizzle_brand_patterns = {
            'TOYOTA': ['toyota', 'toyata', 'toyoto'],
            'HONDA': ['honda', 'handa'],
            'NISSAN': ['nissan', 'nisan', 'nissaan'],
            'HYUNDAI': ['hyundai', 'hyuandai'],
            'KIA': ['kia', 'kea'],
            'MAZDA': ['mazda', 'mazdaa'],
            'FORD': ['ford', 'foard'],
            'CHEVROLET': ['chevrolet', 'chevy'],
            'BMW': ['bmw', 'b.m.w'],
            'MERCEDES-BENZ': ['mercedes', 'mercedes-benz', 'merc'],
            'AUDI': ['audi', 'awdi'],
            'LEXUS': ['lexus', 'lexas'],
            'MITSUBISHI': ['mitsubishi', 'mitsubushi'],
            'LAND ROVER': ['land rover', 'landrover', 'range rover'],
        }

        # Update common brands with Dubizzle-specific patterns
        self.common_brands.update(self.dubizzle_brand_patterns)

        # Dubizzle-specific field mappings
        self.field_mappings = {
            # Title and description fields
            'title': ['title', 'name', 'listing_title', 'ad_title'],
            'description': ['description', 'details', 'body', 'content'],

            # Price related fields
            'price': ['price', 'asking_price', 'cost', 'amount'],
            'currency': ['currency', 'price_currency'],

            # Car specifications
            'brand': ['brand', 'make', 'manufacturer', 'car_brand'],
            'model': ['model', 'car_model', 'vehicle_model'],
            'year': ['year', 'model_year', 'manufacture_year'],
            'mileage': ['mileage', 'kilometers', 'km', 'odometer'],
            'fuel_type': ['fuel_type', 'fuel', 'engine_type'],
            'transmission': ['transmission', 'gearbox', 'gear_type'],
            'engine_size': ['engine_size', 'engine_capacity', 'displacement'],
            'color': ['color', 'exterior_color', 'paint_color'],
            # body_type removed - now determined from dictionary based on brand+model

            # Contact and location
            'phone_number': ['phone', 'phone_number', 'contact', 'mobile'],
            'location': ['location', 'city', 'area', 'region'],
            'seller_name': ['seller_name', 'owner_name', 'contact_name'],

            # Images and media
            'images': ['images', 'photos', 'image_urls', 'gallery'],
            'main_image': ['main_image', 'primary_image', 'featured_image'],

            # Additional metadata
            'listing_url': ['url', 'listing_url', 'ad_url'],
            'external_id': ['id', 'listing_id', 'ad_id'],
            'posted_date': ['posted_date', 'created_date', 'publish_date'],
        }

    def get_platform_name(self) -> str:
        """Return platform identifier."""
        return 'dubizzle'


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
        # Common JSON-LD types for car listings
        item_type = item.get('@type', '').lower()

        if item_type in ['product', 'car', 'vehicle', 'offer']:
            # Product/Car information
            if 'name' in item:
                mapped_data['title'] = clean_text(item['name'])

            if 'description' in item:
                mapped_data['description'] = clean_text(item['description'])

            # Price information
            if 'offers' in item and isinstance(item['offers'], dict):
                offer = item['offers']
                if 'price' in offer:
                    price, currency = self.extract_price_and_currency(str(offer['price']))
                    if price:
                        mapped_data['price'] = price
                        mapped_data['currency'] = currency

                if 'priceCurrency' in offer:
                    mapped_data['currency'] = offer['priceCurrency']

            # Images
            if 'image' in item:
                images = item['image']
                if isinstance(images, list):
                    mapped_data['images'] = self.process_images(images)
                elif isinstance(images, str):
                    mapped_data['images'] = self.process_images([images])

            # Additional properties
            if 'additionalProperty' in item and isinstance(item['additionalProperty'], list):
                for prop in item['additionalProperty']:
                    if isinstance(prop, dict) and 'name' in prop and 'value' in prop:
                        self._map_additional_property(prop, mapped_data)

    def _map_additional_property(self, prop: Dict[str, Any], mapped_data: Dict[str, Any]):
        """Map additional properties from JSON-LD."""
        name = clean_text(prop['name']).lower()
        value = clean_text(str(prop['value']))

        if not value:
            return

        # Map based on property name
        if 'brand' in name or 'make' in name:
            mapped_data['brand'] = self.normalize_brand_name(value)
        elif 'model' in name:
            mapped_data['model'] = value
        elif 'year' in name:
            year = self.extract_year_from_text(value)
            if year:
                mapped_data['year'] = year
        elif 'mileage' in name or 'kilometer' in name:
            mileage = safe_int_conversion(value)
            if mileage:
                mapped_data['mileage'] = mileage
        elif 'fuel' in name:
            mapped_data['fuel_type'] = self.normalize_fuel_type(value)
        elif 'transmission' in name:
            mapped_data['transmission'] = self.normalize_transmission(value)
        elif 'color' in name:
            mapped_data['color'] = self.normalize_color(value)
        elif 'phone' in name or 'contact' in name:
            phone = self.format_phone_number(value)
            if phone:
                mapped_data['phone_number'] = phone

    def _map_from_data_layer(self, data_layer: Union[Dict, List], mapped_data: Dict[str, Any]):
        """
        Map fields from dataLayer objects.

        Args:
            data_layer: dataLayer data from page
            mapped_data: Dictionary to update with mapped fields
        """
        if not data_layer:
            return

        # Handle list of dataLayer items
        if isinstance(data_layer, list):
            for item in data_layer:
                if isinstance(item, dict):
                    self._process_data_layer_item(item, mapped_data)
        elif isinstance(data_layer, dict):
            self._process_data_layer_item(data_layer, mapped_data)

    def _process_data_layer_item(self, item: Dict[str, Any], mapped_data: Dict[str, Any]):
        """Process individual dataLayer item."""
        # Common dataLayer fields
        field_mappings = {
            'listing_id': 'external_id',
            'listing_title': 'title',
            'listing_price': 'price',
            'car_brand': 'brand',
            'car_model': 'model',
            'car_year': 'year',
            'car_mileage': 'mileage',
            'seller_phone': 'phone_number',
            'listing_location': 'location',
        }

        for source_field, target_field in field_mappings.items():
            if source_field in item and item[source_field]:
                value = item[source_field]

                if target_field == 'brand':
                    mapped_data[target_field] = self.normalize_brand_name(str(value))
                elif target_field == 'price':
                    price, currency = self.extract_price_and_currency(str(value))
                    if price:
                        mapped_data['price'] = price
                        mapped_data['currency'] = currency
                elif target_field == 'phone_number':
                    phone = self.format_phone_number(str(value))
                    if phone:
                        mapped_data[target_field] = phone
                elif target_field == 'year':
                    year = safe_int_conversion(value)
                    if year:
                        mapped_data[target_field] = year
                elif target_field == 'mileage':
                    mileage = safe_int_conversion(value)
                    if mileage:
                        mapped_data[target_field] = mileage
                else:
                    mapped_data[target_field] = clean_text(str(value))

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
                continue  # Skip if already mapped from higher priority source

            for key in possible_keys:
                if key in html_data and html_data[key]:
                    value = html_data[key]

                    # Apply field-specific processing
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
                    else:
                        mapped_data[field] = clean_text(str(value))

                    break  # Found value, move to next field

    def _map_from_meta_data(self, meta_data: Dict[str, Any], mapped_data: Dict[str, Any]):
        """
        Map fields from meta tags and structured data.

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
        Post-process mapped data to ensure consistency and quality.

        Args:
            mapped_data: Dictionary to post-process
        """
        # Extract brand, model, year from title if not already present
        if mapped_data.get('title') and not all([
            mapped_data.get('brand'),
            mapped_data.get('model'),
            mapped_data.get('year')
        ]):
            brand, model, year = self._extract_car_info_from_title(mapped_data['title'])

            if brand and not mapped_data.get('brand'):
                mapped_data['brand'] = brand
            if model and not mapped_data.get('model'):
                mapped_data['model'] = model
            if year and not mapped_data.get('year'):
                mapped_data['year'] = year

        # Ensure price is in OMR
        if mapped_data.get('price') and mapped_data.get('currency'):
            omr_price = self.convert_price_to_omr(
                mapped_data['price'],
                mapped_data['currency']
            )
            mapped_data['price_omr'] = omr_price

        # Process location information
        if mapped_data.get('location'):
            location_info = self.extract_location_info(mapped_data['location'])
            mapped_data.update(location_info)

        # Ensure images is a list
        if mapped_data.get('images') and not isinstance(mapped_data['images'], list):
            mapped_data['images'] = [mapped_data['images']]

        # Add main image from images list if not present
        if not mapped_data.get('main_image') and mapped_data.get('images'):
            mapped_data['main_image'] = mapped_data['images'][0]

    def _extract_car_info_from_title(self, title: str) -> Tuple[Optional[str], Optional[str], Optional[int]]:
        """
        Extract brand, model, and year from car title.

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

        # Extract brand
        brand = None
        for standard_brand, variations in self.common_brands.items():
            for variation in variations:
                if variation.upper() in title_clean:
                    brand = standard_brand
                    break
            if brand:
                break

        # Extract model (this is more complex and may need refinement)
        model = None
        if brand:
            # Remove brand and year from title to get potential model
            title_for_model = title_clean
            title_for_model = re.sub(rf'\b{re.escape(brand)}\b', '', title_for_model)
            if year:
                title_for_model = re.sub(rf'\b{year}\b', '', title_for_model)

            # Clean up and extract potential model
            title_for_model = re.sub(r'\b(FOR|SALE|CARS|AUTO|CAR|VEHICLE)\b', '', title_for_model)
            title_for_model = title_for_model.strip()

            # Take first few words as potential model
            model_words = title_for_model.split()[:2]  # Take first 2 words
            if model_words:
                model = ' '.join(model_words).title()

        return brand, model, year

    def validate_mapped_data(self, mapped_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validate mapped data for Dubizzle-specific requirements.

        Args:
            mapped_data (Dict[str, Any]): Mapped data to validate

        Returns:
            Tuple[bool, List[str]]: (is_valid, error_messages)
        """
        errors = []

        # Required fields validation
        required_fields = ['title', 'price']
        for field in required_fields:
            if not mapped_data.get(field):
                errors.append(f"Missing required field: {field}")

        # Price validation
        if mapped_data.get('price'):
            price = mapped_data['price']
            if not isinstance(price, (int, float)) or price <= 0:
                errors.append(f"Invalid price: {price}")
            elif price > 1000000:  # Very expensive car threshold
                errors.append(f"Price seems unreasonably high: {price}")

        # Year validation
        if mapped_data.get('year'):
            year = mapped_data['year']
            if not isinstance(year, int) or year < 1950 or year > 2025:
                errors.append(f"Invalid year: {year}")

        # Mileage validation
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
            'platform': 'dubizzle',
            'supported_data_sources': ['json_ld', 'data_layer', 'html', 'meta_tags'],
            'field_mappings_count': len(self.field_mappings),
            'brand_patterns_count': len(self.common_brands),
            'supports_multi_source': True,
            'data_quality_scoring': True,
            'handles_currency_conversion': True,
            'handles_location_extraction': True,
        }

    def _extract_id_from_url(self, url: str) -> str:
        """Extract car ID from Dubizzle URL."""
        if not url:
            return ""

        # Dubizzle URLs typically have format: ...ID123456789.html
        id_match = re.search(r'ID(\d+)', url)
        if id_match:
            return id_match.group(1)

        return ""

    def _process_field_value(self, field_name: str, value: Any) -> Any:
        """Apply field-specific processing for Dubizzle data."""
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
        else:
            from apps.common.utils import clean_text
            return clean_text(str(value))

    def _clean_mapped_data(self, mapped_data: Dict[str, Any]) -> Dict[str, Any]:
        """Clean and validate mapped data for Dubizzle."""
        cleaned = {}

        for key, value in mapped_data.items():
            if value is not None:
                if isinstance(value, str) and value.strip():
                    cleaned[key] = value.strip()
                elif not isinstance(value, str):
                    cleaned[key] = value

        return cleaned

    def _extract_numeric_value(self, text: str) -> Optional[float]:
        """
        استخراج مقدار عددی از متن
        مثال: "OMR 12,000" → 12000.0
        """
        if not text:
            return None

        # حذف کاراکترهای غیرعددی (جز نقطه و کاما)
        text = str(text).replace(',', '')

        # پیدا کردن اعداد
        match = re.search(r'[\d.]+', text)
        if match:
            try:
                return float(match.group())
            except ValueError:
                return None

        return None

    def _extract_year(self, text: str) -> Optional[int]:
        """
        استخراج سال از متن
        مثال: "2015" → 2015
        """
        if not text:
            return None

        # پیدا کردن سال (4 رقم بین 1900-2099)
        match = re.search(r'\b(19|20)\d{2}\b', str(text))
        if match:
            try:
                year = int(match.group())
                # بررسی منطقی بودن سال
                if 1900 <= year <= 2099:
                    return year
            except ValueError:
                pass

        return None

    def _extract_brand_model_from_title(self, title: str) -> Tuple[Optional[str], Optional[str]]:
        """
        استخراج brand و model از عنوان
        مثال: "Porsche Macan Turbo 2015" → ("Porsche", "Macan Turbo")
        """
        if not title:
            return None, None

        # لیست brandهای شناخته شده
        known_brands = [
            'Toyota', 'Nissan', 'Honda', 'Mazda', 'Mitsubishi',
            'Mercedes', 'BMW', 'Audi', 'Volkswagen', 'Porsche',
            'Ford', 'Chevrolet', 'GMC', 'Dodge', 'Jeep',
            'Hyundai', 'Kia', 'Suzuki', 'Lexus', 'Infiniti',
            'Land Rover', 'Range Rover', 'Jaguar', 'Volvo',
            'Peugeot', 'Renault', 'Citroen', 'Fiat', 'Alfa Romeo'
        ]

        title_lower = title.lower()

        # پیدا کردن brand
        found_brand = None
        for brand in known_brands:
            if brand.lower() in title_lower:
                found_brand = brand
                break

        if not found_brand:
            # اگه brand پیدا نشد، اولین کلمه رو بگیر
            words = title.split()
            if words:
                found_brand = words[0]

        # پیدا کردن model
        found_model = None
        if found_brand:
            # همه چیز بعد از brand تا اولین عدد 4 رقمی (سال)
            pattern = rf'{re.escape(found_brand)}\s+([A-Za-z0-9\s-]+?)(?:\s+\d{{4}}|$)'
            match = re.search(pattern, title, re.IGNORECASE)
            if match:
                found_model = match.group(1).strip()

        return found_brand, found_model

    def map_fields(self, raw_data: dict) -> dict:
        """
        Map Dubizzle fields با پردازش کامل
        """
        self.logger.info("START: Mapping Dubizzle fields")

        # ابتدا mapping پایه
        mapped_data = super().map_fields(raw_data)

        # پردازش‌های خاص Dubizzle
        self.logger.info("Dubizzle-specific processing...")

        # 1. استخراج brand/model از title
        if 'title' in mapped_data and not mapped_data.get('brand'):
            self.logger.info("Extracting brand/model from title...")
            title = mapped_data['title']
            brand, model = self._extract_brand_model_from_title(title)

            if brand:
                mapped_data['brand'] = brand
                self.logger.info(f"Brand extracted: {brand}")
            if model:
                mapped_data['model'] = model
                self.logger.info(f"Model extracted: {model}")

        # 2. پردازش price
        if 'price' in mapped_data:
            self.logger.info("Processing price...")
            price_str = str(mapped_data['price'])
            price = self._extract_numeric_value(price_str)
            if price:
                mapped_data['price'] = price
                self.logger.info(f"Price processed: {price}")

        # 3. پردازش year
        if 'year' in mapped_data:
            self.logger.info("Processing year...")
            year_str = str(mapped_data['year'])
            year = self._extract_year(year_str)
            if year:
                mapped_data['year'] = year
                self.logger.info(f"Year processed: {year}")

        # 4. پردازش mileage
        if 'mileage' in mapped_data:
            self.logger.info("Processing mileage...")
            mileage_str = str(mapped_data['mileage'])
            mileage = self._extract_numeric_value(mileage_str)
            if mileage:
                mapped_data['mileage'] = int(mileage)
                self.logger.info(f"Mileage processed: {int(mileage)}")

        # 5. اضافه کردن external_id از URL
        if 'listing_url' in mapped_data and not mapped_data.get('external_id'):
            url = mapped_data['listing_url']
            # استخراج ID از URL: .../ID130722831.html
            match = re.search(r'ID(\d+)', url)
            if match:
                external_id = f"dubizzle_{match.group(1)}"
                mapped_data['external_id'] = external_id
                self.logger.info(f"External ID extracted: {external_id}")

        # 6. اضافه کردن platform
        mapped_data['platform'] = 'Dubizzle'

        # 7. اضافه کردن scraped_at
        from django.utils import timezone
        mapped_data['scraped_at'] = timezone.now()

        self.logger.info(f"Dubizzle mapping complete: {len(mapped_data)} fields")

        return mapped_data