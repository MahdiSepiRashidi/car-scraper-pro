"""
Base extractor classes for different data extraction methods.
"""
import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup

from apps.common.utils import clean_text, extract_number, extract_year


class BaseExtractor(ABC):
    """Abstract base class for data extractors."""

    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    @abstractmethod
    def extract(self, source: Any) -> Dict[str, Any]:
        """
        Extract data from source.

        Args:
            source: Data source (HTML, JSON, etc.)

        Returns:
            Extracted data dictionary
        """
        pass

    def clean_extracted_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Clean and normalize extracted data."""
        cleaned = {}

        for key, value in data.items():
            if isinstance(value, str):
                cleaned_value = clean_text(value)
                if cleaned_value:
                    cleaned[key] = cleaned_value
            elif value is not None:
                cleaned[key] = value

        return cleaned


class JSONLDExtractor(BaseExtractor):
    """Extractor for JSON-LD structured data."""

    def extract(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """
        Extract car data from JSON-LD scripts.

        Args:
            soup: BeautifulSoup object of the page

        Returns:
            Extracted car data
        """
        car_data = {}

        # Find all JSON-LD scripts
        json_ld_scripts = soup.find_all('script', type='application/ld+json')

        for script in json_ld_scripts:
            if not script.string:
                continue

            try:
                json_data = json.loads(script.string)

                # Handle both single objects and arrays
                if isinstance(json_data, list):
                    for item in json_data:
                        if self._is_vehicle_data(item):
                            car_data.update(self._extract_from_json_object(item))
                            break
                else:
                    if self._is_vehicle_data(json_data):
                        car_data.update(self._extract_from_json_object(json_data))

            except json.JSONDecodeError as e:
                self.logger.warning(f"Failed to parse JSON-LD: {e}")
                continue

        return self.clean_extracted_data(car_data)

    def _is_vehicle_data(self, data: Dict[str, Any]) -> bool:
        """Check if JSON object contains vehicle data."""
        if not isinstance(data, dict):
            return False

        type_field = data.get('@type', [])
        if isinstance(type_field, str):
            type_field = [type_field]

        # Check for vehicle-related types
        vehicle_types = ['Vehicle', 'Car', 'Product', 'ItemList']
        return any(vtype in type_field for vtype in vehicle_types)

    def _extract_from_json_object(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract relevant fields from JSON object."""
        extracted = {}

        # Basic car information
        if 'name' in data:
            extracted['title'] = str(data['name'])

        # Brand information
        if 'brand' in data:
            brand_info = data['brand']
            if isinstance(brand_info, dict):
                extracted['brand'] = str(brand_info.get('name', ''))
            else:
                extracted['brand'] = str(brand_info)

        # Model information
        if 'model' in data:
            extracted['model'] = str(data['model'])

        # Year information
        year_fields = ['vehicleModelDate', 'modelDate', 'productionDate']
        for field in year_fields:
            if field in data and data[field]:
                year_match = re.search(r'\b(19|20)\d{2}\b', str(data[field]))
                if year_match:
                    extracted['year'] = int(year_match.group())
                    break

        # Price information
        if 'offers' in data:
            offers = data['offers']
            if isinstance(offers, dict):
                if 'price' in offers:
                    extracted['price'] = str(offers['price'])
                if 'priceCurrency' in offers:
                    extracted['currency'] = str(offers['priceCurrency'])
            elif isinstance(offers, list) and offers:
                offer = offers[0]
                if 'price' in offer:
                    extracted['price'] = str(offer['price'])
                if 'priceCurrency' in offer:
                    extracted['currency'] = str(offer['priceCurrency'])

        # URL information
        if 'url' in data:
            extracted['url'] = str(data['url'])

        # Description
        if 'description' in data:
            extracted['description'] = str(data['description'])

        # Images
        if 'image' in data:
            images = data['image']
            if isinstance(images, list):
                extracted['images'] = [str(img) for img in images if img]
            elif images:
                extracted['images'] = [str(images)]

        # Mileage
        if 'mileageFromOdometer' in data:
            mileage_data = data['mileageFromOdometer']
            if isinstance(mileage_data, dict) and 'value' in mileage_data:
                extracted['mileage'] = str(mileage_data['value'])
            elif mileage_data:
                extracted['mileage'] = str(mileage_data)

        # Fuel type
        if 'fuelType' in data:
            extracted['fuel_type'] = str(data['fuelType'])

        # Other vehicle specs
        if 'vehicleTransmission' in data:
            extracted['transmission'] = str(data['vehicleTransmission'])

        if 'color' in data:
            extracted['color'] = str(data['color'])

        if 'itemCondition' in data:
            extracted['condition'] = str(data['itemCondition'])

        return extracted


class HTMLExtractor(BaseExtractor):
    """Extractor for HTML content using CSS selectors."""

    def __init__(self, selectors_config: Dict[str, str] = None):
        super().__init__()
        self.selectors = selectors_config or {}

    def extract(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """
        Extract data using CSS selectors.

        Args:
            soup: BeautifulSoup object

        Returns:
            Extracted data
        """
        extracted = {}

        for field, selector in self.selectors.items():
            try:
                element = soup.select_one(selector)
                if element:
                    # Get text content
                    text = element.get_text(strip=True)
                    if text:
                        extracted[field] = text

                    # For images, get src attribute
                    if field == 'image' and element.name == 'img':
                        src = element.get('src')
                        if src:
                            extracted[field] = src


            except Exception as e:
                self.logger.warning(f"Failed to extract {field} with selector {selector}: {e}")

        return self.clean_extracted_data(extracted)

    def extract_multiple(self, soup: BeautifulSoup, field: str, selector: str) -> List[str]:
        """Extract multiple values using selector."""
        values = []
        elements = soup.select(selector)

        for element in elements:
            text = element.get_text(strip=True)
            if text:
                values.append(text)

        return values


class DataLayerExtractor(BaseExtractor):
    """Extractor for JavaScript dataLayer objects."""

    def extract(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """
        Extract data from JavaScript dataLayer.

        Args:
            soup: BeautifulSoup object

        Returns:
            Extracted data
        """
        extracted = {}

        # Find script tags containing dataLayer
        scripts = soup.find_all('script')

        for script in scripts:
            if not script.string:
                continue

            content = script.string
            if 'dataLayer' not in content:
                continue

            try:
                # Extract dataLayer content using regex
                datalayer_match = re.search(r'dataLayer\s*=\s*(\[.*?\]);', content, re.DOTALL)
                if datalayer_match:
                    datalayer_str = datalayer_match.group(1)
                    datalayer_data = json.loads(datalayer_str)

                    if isinstance(datalayer_data, list) and datalayer_data:
                        # Usually the car data is in the first or last object
                        for data_obj in datalayer_data:
                            if isinstance(data_obj, dict):
                                extracted.update(self._extract_from_datalayer_object(data_obj))

                # Also look for individual dataLayer.push calls
                push_matches = re.findall(r'dataLayer\.push\s*\(\s*({.*?})\s*\)', content, re.DOTALL)
                for match in push_matches:
                    try:
                        push_data = json.loads(match)
                        if isinstance(push_data, dict):
                            extracted.update(self._extract_from_datalayer_object(push_data))
                    except json.JSONDecodeError:
                        continue

            except (json.JSONDecodeError, AttributeError) as e:
                self.logger.warning(f"Failed to parse dataLayer: {e}")
                continue

        return self.clean_extracted_data(extracted)

    def _extract_from_datalayer_object(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract relevant fields from dataLayer object."""
        extracted = {}

        # Common dataLayer field mappings
        field_mappings = {
            'page_title': 'title',
            'car_make': 'brand',
            'car_model': 'model',
            'car_year': 'year',
            'car_price': 'price',
            'car_mileage': 'mileage',
            'fuel_type': 'fuel_type',
            'transmission': 'transmission',
            'condition': 'condition',
            'location': 'location',
        }

        for dl_field, car_field in field_mappings.items():
            if dl_field in data:
                extracted[car_field] = str(data[dl_field])

        # Direct field mapping for common names
        direct_fields = ['brand', 'model', 'year', 'price', 'color', 'make', 'petrol']
        for field in direct_fields:
            if field in data:
                value = data[field]
                if value and str(value).lower() not in ['null', 'undefined', '']:
                    extracted[field] = str(value)

        return extracted
