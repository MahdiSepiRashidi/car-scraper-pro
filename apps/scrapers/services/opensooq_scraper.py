"""
OpenSooq scraper implementation with complete JSON-LD and HTML extraction.
Uses requests + BeautifulSoup approach (no Selenium/ChromeDriver needed).
"""
import json
import logging
import re
import time
from typing import Any, Dict, List, Optional

import requests
from bs4 import BeautifulSoup
from django.conf import settings
from django.utils import timezone

from apps.common.exceptions import ScrapingError
from apps.common.utils import clean_text

from ..extractors.base_extractor import JSONLDExtractor
from ..mappers.opensooq_mapper import OpenSooqFieldMapper
from .base_scraper import BaseScraper, ScrapingConfig


class OpenSooqScraper(BaseScraper):
    """
    OpenSooq scraper using requests + BeautifulSoup and JSON-LD extraction.
    """

    def __init__(self, config: ScrapingConfig = None):
        if config is None:
            config = ScrapingConfig(
                platform_name='OpenSooq',
                base_url='https://om.opensooq.com/en/cars/cars-for-sale',
                max_pages=600,
                max_cars_per_page=20,
                delay_between_requests=2.0,
                request_timeout=30,
                max_retries=3
            )

        super().__init__(config)

        # Initialize extractors
        self.json_ld_extractor = JSONLDExtractor()

        # Initialize field mapper
        self.field_mapper = OpenSooqFieldMapper()

        # Tracking
        self.seen_urls = set()
        self.current_page_cars = []

    def initialize(self) -> None:
        """Initialize requests session."""
        try:
            self.session = requests.Session()
            self.session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
            })
            self.logger.info("OpenSooq scraper initialized successfully (using requests)")
        except Exception as e:
            raise ScrapingError(f"Failed to initialize OpenSooq scraper: {e}")

    def cleanup(self) -> None:
        """Cleanup session resources."""
        if hasattr(self, 'session') and self.session:
            try:
                self.session.close()
                self.logger.info("OpenSooq scraper cleaned up successfully")
            except Exception as e:
                self.logger.warning(f"Error during cleanup: {e}")
            finally:
                self.session = None

    def extract_listing_urls(self, page_num: int) -> List[str]:
        """Extract cars from page using JSON-LD."""
        try:
            if page_num == 1:
                page_url = self.config.base_url
            else:
                separator = '&' if '?' in self.config.base_url else '?'
                page_url = f"{self.config.base_url}{separator}page={page_num}"

            self.logger.info(f"Processing OpenSooq page {page_num}: {page_url}")

            # Use requests instead of Selenium
            response = self.session.get(page_url, timeout=self.config.request_timeout)
            response.raise_for_status()

            self.current_page_cars = self._extract_cars_from_current_page(response.text)
            dummy_urls = [f"opensooq_car_{i}" for i in range(len(self.current_page_cars))]

            self.logger.info(f"Found {len(self.current_page_cars)} cars on page {page_num}")
            return dummy_urls

        except Exception as e:
            self.logger.error(f"Error processing OpenSooq page {page_num}: {e}")
            return []

    def extract_car_data(self, listing_url: str) -> Optional[Dict[str, Any]]:
        """
        Extract car data from OpenSooq using pre-extracted data from listing page.
        """
        try:
            # Validate URL format
            if "opensooq_car_" not in listing_url:
                self.logger.error(f"Invalid OpenSooq URL format: {listing_url}")
                return None

            # Extract index from dummy URL
            try:
                index = int(listing_url.split("_")[-1])
            except (ValueError, IndexError) as e:
                self.logger.error(f"Failed to extract index from URL '{listing_url}': {e}")
                return None

            # Validate index bounds
            if not (0 <= index < len(self.current_page_cars)):
                self.logger.error(
                    f"Index {index} out of range. Available cars: {len(self.current_page_cars)}"
                )
                return None

            # Get pre-extracted car data
            car_data = self.current_page_cars[index]

            # Normalize detail URL if present
            if car_data.get('url') and not car_data['url'].startswith('http'):
                car_data['url'] = f"https://om.opensooq.com{car_data['url']}"

            # If key fields are missing, try to enrich from detail page JSON-LD
            if not car_data.get('price') or not car_data.get('brand'):
                detail_url = car_data.get('url')
                if detail_url and detail_url.startswith('http'):
                    detail_data = self._fetch_detail_page_data(detail_url)
                    if detail_data:
                        # Merge detail data without overwriting existing values
                        for key, value in detail_data.items():
                            if not car_data.get(key) and value:
                                car_data[key] = value

            # Apply field mapping
            try:
                mapped_data = self.field_mapper.map_fields(car_data)
            except Exception as e:
                self.logger.error(f"Field mapping failed for car {index}: {e}")
                return None

            # Validate mapped data
            is_valid, validation_errors = self.field_mapper.validate_mapped_data(mapped_data)
            if not is_valid:
                self.logger.warning(
                    f"Data validation failed for car {index}: {', '.join(validation_errors)}"
                )
                return None

            # Check for minimum required fields
            # body_type removed from required fields - now determined from dictionary
            required_fields = ['title', 'brand', 'price']
            missing_fields = [field for field in required_fields if not mapped_data.get(field)]

            if missing_fields:
                self.logger.warning(
                    f"Missing required fields for car {index}: {', '.join(missing_fields)}. "
                    f"Available fields: {list(mapped_data.keys())}"
                )
                return None

            # Clean final data
            final_data = self.clean_car_data(mapped_data)

            # Fetch additional images from detail page if available
            detail_url = car_data.get('url') or mapped_data.get('listing_url')
            if detail_url and detail_url.startswith('http'):
                detail_images = self._fetch_detail_page_images(detail_url)
                if detail_images:
                    # Merge images (detail page images typically more complete)
                    existing_images = final_data.get('images', []) or []
                    # Combine unique images, prioritizing detail page images
                    all_images = list(dict.fromkeys(detail_images + existing_images))
                    final_data['images'] = all_images[:10]  # Limit to 10 images
                    if all_images:
                        final_data['main_image'] = all_images[0]
                    self.logger.info(f"Enhanced car {index} with {len(detail_images)} images from detail page")

            self.logger.debug(
                f"Successfully processed OpenSooq car {index}: "
                f"{final_data.get('brand', 'Unknown')} {final_data.get('model', 'Unknown')} - "
                f"{final_data.get('title', 'No title')}"
            )

            return final_data

        except Exception as e:
            self.logger.error(f"Unexpected error extracting OpenSooq car data: {e}")
            import traceback
            self.logger.debug(traceback.format_exc())
            return None

    def _fetch_detail_page_data(self, detail_url: str) -> Dict[str, Any]:
        """
        Fetch and parse JSON-LD data from a detail page to enrich car data.

        Args:
            detail_url: URL of the car detail page

        Returns:
            Dictionary of extracted fields, or empty dict if none found
        """
        try:
            time.sleep(0.5)
            response = self.session.get(detail_url, timeout=self.config.request_timeout)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'html.parser')
            json_ld_scripts = soup.find_all('script', type='application/ld+json')

            for script in json_ld_scripts:
                try:
                    data = json.loads(script.string)
                except (json.JSONDecodeError, AttributeError):
                    continue

                # Handle dict or list JSON-LD payloads
                if isinstance(data, dict):
                    if self._is_vehicle_item(data):
                        parsed = self._parse_json_ld_item(data)
                        if parsed:
                            return parsed
                    # Some pages wrap items in @graph
                    graph = data.get('@graph')
                    if isinstance(graph, list):
                        for item in graph:
                            if isinstance(item, dict) and self._is_vehicle_item(item):
                                parsed = self._parse_json_ld_item(item)
                                if parsed:
                                    return parsed
                elif isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and self._is_vehicle_item(item):
                            parsed = self._parse_json_ld_item(item)
                            if parsed:
                                return parsed

            return {}

        except requests.RequestException as e:
            self.logger.warning(f"Failed to fetch detail page data from {detail_url}: {e}")
            return {}
        except Exception as e:
            self.logger.warning(f"Error parsing detail page data from {detail_url}: {e}")
            return {}

    def _fetch_detail_page_images(self, detail_url: str) -> List[str]:
        """
        Fetch images from OpenSooq car detail page.

        Extracts all car images from the detail page gallery/carousel.

        Args:
            detail_url: URL of the car detail page

        Returns:
            List of image URLs found on the detail page
        """
        images = []

        try:
            # Add small delay to avoid rate limiting
            time.sleep(0.5)

            response = self.session.get(detail_url, timeout=self.config.request_timeout)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'html.parser')

            # Strategy 1: Extract from JSON-LD on detail page (most reliable)
            json_ld_scripts = soup.find_all('script', type='application/ld+json')
            for script in json_ld_scripts:
                try:
                    data = json.loads(script.string)
                    if isinstance(data, dict):
                        # Check for image field
                        img_data = data.get('image', [])
                        if isinstance(img_data, str):
                            images.append(img_data)
                        elif isinstance(img_data, list):
                            images.extend([img for img in img_data if isinstance(img, str)])
                except (json.JSONDecodeError, AttributeError):
                    continue

            # Strategy 2: Extract from Open Graph meta tags
            og_images = soup.find_all('meta', property='og:image')
            for meta in og_images:
                img_url = meta.get('content')
                if img_url and img_url.startswith('http'):
                    images.append(img_url)

            # Strategy 3: Extract from image gallery/carousel elements
            # Common OpenSooq gallery selectors
            gallery_selectors = [
                'img[data-src]',  # Lazy-loaded images
                '.gallery img',
                '.swiper-slide img',
                '.slider img',
                '.carousel img',
                '.post-media img',
                '.listing-gallery img',
                '[class*="gallery"] img',
                '[class*="slider"] img',
            ]

            for selector in gallery_selectors:
                found_imgs = soup.select(selector)
                for img in found_imgs:
                    # Try data-src first (lazy loading), then src
                    img_url = img.get('data-src') or img.get('src')
                    if img_url and img_url.startswith('http'):
                        # Filter out tiny thumbnails and icons
                        if 'thumbnail' not in img_url.lower() and 'icon' not in img_url.lower():
                            images.append(img_url)

            # Strategy 4: Look for image URLs in JavaScript data
            scripts = soup.find_all('script')
            for script in scripts:
                if script.string:
                    # Look for image arrays in JavaScript
                    img_matches = re.findall(
                        r'https?://[^\s"\'\]]+\.(?:jpg|jpeg|png|webp)',
                        script.string,
                        re.IGNORECASE
                    )
                    for img_url in img_matches:
                        if 'opensooq' in img_url.lower() or 'cloudinary' in img_url.lower():
                            images.append(img_url)

            # Remove duplicates while preserving order
            unique_images = list(dict.fromkeys(images))

            # Filter to only high-quality images (skip very small ones based on URL patterns)
            quality_images = [
                img for img in unique_images
                if not any(x in img.lower() for x in ['_xs.', '_thumb.', 'w_50', 'h_50', 'w=50', 'h=50'])
            ]

            self.logger.debug(f"Found {len(quality_images)} images on detail page: {detail_url}")
            return quality_images[:10]  # Return max 10 images

        except requests.RequestException as e:
            self.logger.warning(f"Failed to fetch detail page images from {detail_url}: {e}")
            return []
        except Exception as e:
            self.logger.warning(f"Error extracting images from detail page: {e}")
            return []

    def _extract_cars_from_current_page(self, html_text: str) -> List[Dict[str, Any]]:
        """
        Extract all cars from OpenSooq page HTML using JSON-LD structured data.

        Args:
            html_text: Raw HTML content from the page
        """
        try:
            soup = BeautifulSoup(html_text, 'html.parser')

            # Try JSON-LD extraction first (most reliable)
            cars_from_json_ld = self._parse_json_ld_cars(soup)

            if cars_from_json_ld:
                self.logger.info(f"Extracted {len(cars_from_json_ld)} cars from JSON-LD")
                return cars_from_json_ld

            # Fallback to HTML extraction if JSON-LD fails
            self.logger.warning("JSON-LD extraction failed, trying HTML fallback")
            cars_from_html = self._extract_cars_from_html(soup)

            if cars_from_html:
                self.logger.info(f"Extracted {len(cars_from_html)} cars from HTML")
                return cars_from_html

            self.logger.warning("No cars extracted from page")
            return []

        except Exception as e:
            self.logger.error(f"Error extracting cars from page: {e}")
            return []

    def _parse_json_ld_cars(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Parse car listings from JSON-LD structured data on page."""
        cars = []

        try:
            # Find all JSON-LD script tags
            json_ld_scripts = soup.find_all('script', type='application/ld+json')

            for script in json_ld_scripts:
                try:
                    data = json.loads(script.string)

                    # Handle different JSON-LD structures
                    if isinstance(data, dict):
                        # Check for ItemList (listing page)
                        if data.get('@type') == 'ItemList':
                            items = data.get('itemListElement', [])
                            for item in items:
                                car = self._parse_json_ld_item(item)
                                if car and self._is_valid_car_data(car):
                                    cars.append(car)

                        # Check for single Vehicle/Product
                        elif self._is_vehicle_item(data):
                            car = self._parse_json_ld_item(data)
                            if car and self._is_valid_car_data(car):
                                cars.append(car)

                    elif isinstance(data, list):
                        # Handle array of items
                        for item in data:
                            if self._is_vehicle_item(item):
                                car = self._parse_json_ld_item(item)
                                if car and self._is_valid_car_data(car):
                                    cars.append(car)

                        # Removed debug code that was making extra requests



                except (json.JSONDecodeError, AttributeError, KeyError) as e:
                    self.logger.debug(f"Failed to parse JSON-LD script: {e}")
                    continue

            return cars

        except Exception as e:
            self.logger.error(f"Error in _parse_json_ld_cars: {e}")
            return []


    def _parse_json_ld_item(self, item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Parse individual JSON-LD item into car data.

        Improvements:
        - Better mileage extraction from ranges
        - Fallback mileage extraction from description
        - Location fallback from title
        - Fuel type inference from description

        Args:
            item: JSON-LD item dictionary

        Returns:
            Dictionary with car data or None if parsing fails
        """
        try:
            car_data = {
                'scraped_at': timezone.now().isoformat(),
                'platform': 'opensooq',
            }

            # Extract basic fields
            car_data['title'] = clean_text(item.get('name', ''))
            car_data['description'] = clean_text(item.get('description', ''))
            car_data['url'] = item.get('url', '')

            # Extract ID from URL
            if car_data['url']:
                url_parts = car_data['url'].split('/')
                for part in url_parts:
                    if part.isdigit():
                        car_data['id'] = part
                        break

            # Extract brand
            brand_info = item.get('brand', {})
            if isinstance(brand_info, dict):
                car_data['brand'] = clean_text(brand_info.get('name', ''))
            elif isinstance(brand_info, str):
                car_data['brand'] = clean_text(brand_info)

            # Extract model
            car_data['model'] = clean_text(item.get('model', ''))

            # Extract year
            year_field = item.get('vehicleModelDate', item.get('modelDate', ''))
            if year_field:
                year_match = re.search(r'\b(19|20)\d{2}\b', str(year_field))
                if year_match:
                    car_data['year'] = int(year_match.group())

            # Extract price
            offers = item.get('offers', {})
            if isinstance(offers, list) and offers:
                offers = offers[0]

            if isinstance(offers, dict):
                price = offers.get('price')
                currency = offers.get('priceCurrency', 'OMR')
                if price:
                    try:
                        car_data['price'] = float(price)
                        car_data['currency'] = currency
                    except (ValueError, TypeError):
                        pass

            # ========================================
            # NEW: Enhanced mileage extraction
            # ========================================
            mileage = item.get('mileageFromOdometer')
            if mileage:
                mileage_str = str(mileage).strip()
                # Extract first number from range: "70000-79999" → 70000
                mileage_match = re.search(r'(\d{1,6})', mileage_str)
                if mileage_match:
                    try:
                        mileage_value = int(mileage_match.group(1))
                        # Validate range
                        if 0 <= mileage_value <= 999999:
                            car_data['mileage'] = mileage_value
                            self.logger.debug(f"Extracted mileage from JSON-LD: {mileage_value}")
                    except (ValueError, AttributeError):
                        pass

            # NEW: Fallback - extract mileage from description
            if not car_data.get('mileage') and car_data.get('description'):
                desc = car_data['description']

                # Pattern 1: "المسافة: 80000" or "المسافه: 80000"
                # Pattern 2: "80,000 km" or "80000 km"
                # Pattern 3: "80000كم"
                mileage_patterns = [
                    r'(?:المسافة|المسافه|مسافة|mileage)[\s:]*(\d{1,3}(?:[,،]\d{3})*)',
                    r'(\d{1,3}(?:[,،]\d{3})*)\s*(?:km|كم|كيلو)',
                ]

                for pattern in mileage_patterns:
                    match = re.search(pattern, desc, re.IGNORECASE)
                    if match:
                        try:
                            # Remove commas (both English and Arabic)
                            mileage_str = match.group(1).replace(',', '').replace('،', '')
                            mileage_value = int(mileage_str)

                            # Validate range
                            if 0 <= mileage_value <= 999999:
                                car_data['mileage'] = mileage_value
                                self.logger.debug(
                                    f"Extracted mileage from description: {mileage_value}"
                                )
                                break
                        except (ValueError, AttributeError):
                            continue

            # Extract other fields
            car_data['fuel_type'] = clean_text(item.get('fuelType', ''))
            car_data['transmission'] = clean_text(item.get('vehicleTransmission', ''))
            car_data['color'] = clean_text(item.get('color', ''))

            # Extract images
            images = item.get('image', [])
            if isinstance(images, str):
                car_data['images'] = [images]
            elif isinstance(images, list):
                car_data['images'] = images

            if car_data.get('images'):
                car_data['main_image'] = car_data['images'][0]

            # ========================================
            # NEW: Enhanced location extraction
            # ========================================
            location = item.get('availableAtOrFrom', {})
            if isinstance(location, dict):
                car_data['location'] = clean_text(location.get('name', ''))

            # NEW: Fallback - extract location from title
            if not car_data.get('location') and car_data.get('title'):
                # Pattern: "Used Toyota in Muscat" → "Muscat"
                # Pattern: "Land Rover in Al Batinah" → "Al Batinah"
                location_match = re.search(
                    r'\bin\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
                    car_data['title']
                )
                if location_match:
                    car_data['location'] = location_match.group(1).strip()
                    self.logger.debug(
                        f"Extracted location from title: {car_data['location']}"
                    )

            # ========================================
            # NEW: Fuel type inference from description
            # ========================================
            if not car_data.get('fuel_type') and car_data.get('description'):
                desc_lower = car_data['description'].lower()

                # Check Arabic and English keywords
                fuel_keywords = {
                    'Diesel': ['diesel', 'ديزل'],
                    'Hybrid': ['hybrid', 'هايبرد', 'هجين'],
                    'Electric': ['electric', 'كهربائي', 'كهرباء'],
                    'LPG': ['lpg', 'غاز'],
                }

                for fuel_type, keywords in fuel_keywords.items():
                    if any(keyword in desc_lower for keyword in keywords):
                        car_data['fuel_type'] = fuel_type
                        self.logger.debug(
                            f"Inferred fuel type from description: {fuel_type}"
                        )
                        break

                # Default to Gasoline if no match
                if not car_data.get('fuel_type'):
                    car_data['fuel_type'] = 'Gasoline'

            return car_data if car_data.get('title') else None

        except Exception as e:
            self.logger.warning(f"Error parsing JSON-LD item: {e}")
            return None

    def _extract_mileage_from_text(self, text: str) -> Optional[int]:
        """
        Extract mileage from Arabic/English text.

        Handles multiple formats:
        - "المسافة: 85000" or "المسافة:85,000"
        - "85000 km" or "85,000 kilometers"
        - "Mileage: 85000"

        Args:
            text: Text containing mileage information

        Returns:
            Mileage value in kilometers, or None if not found
        """
        if not text:
            return None

        # Arabic patterns: المسافة or المسافه or المسافة المقطوعة
        arabic_patterns = [
            r'(?:المسافة|المسافه|المسافة\s+المقطوعة)[:\s]*(\d{1,3}(?:[,،]\d{3})*)',
            r'(?:كيلومتر|كم)[:\s]*(\d{1,3}(?:[,،]\d{3})*)',
        ]

        # English patterns
        english_patterns = [
            r'(?:mileage|odometer|kilometers?|km)[:\s]*(\d{1,3}(?:,\d{3})*)',
            r'(\d{1,3}(?:,\d{3})*)\s*(?:km|kilometers?|كم|كيلومتر)',
        ]

        all_patterns = arabic_patterns + english_patterns

        for pattern in all_patterns:
            match = re.search(pattern, text, re.IGNORECASE | re.UNICODE)
            if match:
                # Extract and clean the number
                mileage_str = match.group(1).replace(',', '').replace('،', '')
                try:
                    mileage = int(mileage_str)
                    # Validate reasonable range
                    if 0 <= mileage <= 999999:
                        return mileage
                except ValueError:
                    continue

        return None

    def _infer_fuel_type_from_text(self, text: str) -> str:
        """
        Infer fuel type from description text.

        Checks for fuel-related keywords in multiple languages.

        Args:
            text: Description text

        Returns:
            Fuel type string (defaults to 'Gasoline')
        """
        if not text:
            return 'Gasoline'

        text_lower = text.lower()

        # Fuel type keywords (English and Arabic)
        fuel_keywords = {
            'Diesel': ['diesel', 'turbo diesel', 'ديزل', 'ديسل', 'توربو ديزل'],
            'Hybrid': ['hybrid', 'electric motor', 'هايبرد', 'هجين', 'كهربائي هجين'],
            'Electric': ['electric', 'ev', 'battery', 'كهربائي', 'كهرباء', 'بطارية'],
            'LPG': ['lpg', 'gas converted', 'غاز', 'غاز طبيعي']
        }

        for fuel_type, keywords in fuel_keywords.items():
            if any(keyword in text_lower for keyword in keywords):
                return fuel_type

        # Default to gasoline
        return 'Gasoline'

    def _is_vehicle_item(self, item: Dict[str, Any]) -> bool:
        """Check if JSON-LD item represents a vehicle."""
        item_type = item.get('@type', '')
        if isinstance(item_type, str):
            return 'Vehicle' in item_type or 'Car' in item_type
        elif isinstance(item_type, list):
            return any('Vehicle' in t or 'Car' in t for t in item_type)
        return False

    def _is_valid_car_data(self, car_data: Dict[str, Any]) -> bool:
        """Check if extracted car data has minimum required fields."""
        # Must have at least title AND (brand OR price)
        has_title = bool(car_data.get('title'))
        has_brand = bool(car_data.get('brand'))
        has_price = car_data.get('price') is not None

        # Filter out navigation/filter items
        invalid_titles = [
            'condition', 'car make', 'model', 'trim', 'year',
            'mileage', 'price range', 'location'
        ]

        title_lower = str(car_data.get('title', '')).lower().strip()
        is_nav_item = title_lower in invalid_titles

        is_valid = has_title and (has_brand or has_price) and not is_nav_item

        if not is_valid:
            self.logger.debug(
                f"Invalid car data: title='{car_data.get('title')}', "
                f"brand={has_brand}, price={has_price}"
            )

        return is_valid

    def _extract_cars_from_html(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Fallback method to extract cars from HTML."""
        cars = []

        try:
            # Look for car listing elements
            car_elements = soup.find_all(
                ['article', 'div'],
                {'class': re.compile(r'.*listing.*|.*card.*|.*item.*', re.I)}
            )

            for element in car_elements[:30]:  # Limit to 30 cars
                car_data = {
                    'scraped_at': timezone.now().isoformat(),
                    'platform': 'opensooq',
                }

                # Extract title
                title_elem = element.find(
                    ['h1', 'h2', 'h3', 'h4'],
                    {'class': re.compile(r'.*title.*', re.I)}
                )
                if title_elem:
                    car_data['title'] = clean_text(title_elem.get_text())

                # Extract price
                price_elem = element.find(
                    ['span', 'div'],
                    {'class': re.compile(r'.*price.*', re.I)}
                )
                if price_elem:
                    price_text = price_elem.get_text()
                    price_match = re.search(r'(\d+(?:,\d+)*)', price_text)
                    if price_match:
                        car_data['price'] = float(price_match.group(1).replace(',', ''))
                        car_data['currency'] = 'OMR'

                # Extract URL
                link_elem = element.find('a', href=True)

                if link_elem:
                    href = link_elem['href']
                    if not href.startswith('https://'):
                        car_data['url'] = f"https://om.opensooq.com{href}"
                    else:
                        car_data['url'] = href

                    # Removed debug code that was resetting car_data and making extra requests


                if car_data.get('title'):
                    cars.append(car_data)

            return cars

        except Exception as e:
            self.logger.warning(f"Error extracting cars from HTML: {e}")
            return []
