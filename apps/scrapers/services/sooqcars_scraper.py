"""
SooqCars scraper implementation using direct API access.
Based on your sooq_scrapper.py which uses direct API calls.
"""
import logging
import time
from typing import Any, Dict, List, Optional

import requests
from bs4 import BeautifulSoup
from django.utils import timezone
from requests.sessions import Session

from apps.common.exceptions import RateLimitExceededError, ScrapingError
from apps.common.utils import get_random_delay

from ..mappers.sooqcars_mapper import SooqCarsFieldMapper
from .base_scraper import BaseScraper, ScrapingConfig


class SooqCarsScraper(BaseScraper):
    """
    SooqCars scraper using direct API access.
    This is the most efficient scraper since it uses the API directly.
    """

    def __init__(self, config: ScrapingConfig|None = None):
        if config is None:
            config = ScrapingConfig(
                platform_name='SooqCars',
                base_url='https://app.sooq-cars.com/api/v2/ready-car/filters',
                max_pages=600,
                max_cars_per_page=50,  # API can handle more cars per page
                delay_between_requests=1.0,  # Faster since it's API
                request_timeout=30,
                max_retries=3
            )

        super().__init__(config)

        self.field_mapper = SooqCarsFieldMapper()
        self.session :Session = requests.Session()

        self._setup_session_headers()

        self.current_page_cars = []

    def initialize(self) -> None:
        """
        Initialize HTTP session with connection testing and URL fallback.

        Raises:
            ScrapingError: If connection fails to all available URLs
        """
        try:
            self.session = requests.Session()
            self.session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'application/json',
                'Accept-Language': 'en-US,en;q=0.9',
            })

            possible_urls = [
                self.config.base_url,
                'https://sooq-cars.com/en/oman/used-cars', #TODO: ask if these urls seem reliable which they most certainly are not
                'https://www.sooq-cars.com/en/oman/used-cars',
                'https://app.sooq-cars.com/api/v2/ready-car/filters',
            ]

            connection_successful = False
            last_error = None

            for url in possible_urls:
                try:
                    self.logger.info(f"Testing connection to: {url}")

                    test_response = self.session.get(
                        url,
                        params={'page': 1, 'country': 'om'} if 'api' in url else {},
                        timeout=15,
                        allow_redirects=True
                    )

                    if test_response.status_code == 200:
                        self.config.base_url = url
                        self.logger.info(f"Successfully connected to: {url}")
                        connection_successful = True
                        break
                    else:
                        self.logger.debug(f"URL returned status {test_response.status_code}: {url}")

                except requests.exceptions.RequestException as e:
                    last_error = e
                    self.logger.debug(f"Connection failed for {url}: {str(e)}")
                    continue

            if not connection_successful:
                error_msg = (
                    f"Failed to connect to SooqCars. All URLs failed. "
                    f"Last error: {last_error}"
                )
                raise ScrapingError(error_msg)

            self.logger.info("SooqCars scraper initialized successfully")

        except ScrapingError:
            raise
        except Exception as e:
            raise ScrapingError(f"Unexpected error initializing SooqCars scraper: {e}")

    def cleanup(self) -> None:
        """Cleanup session resources."""
        if self.session:
            try:
                self.session.close()
                self.logger.info("SooqCars scraper cleaned up successfully")
            except Exception as e:
                self.logger.warning(f"Error during cleanup: {e}")
            finally:
                self.session = None

    def extract_listing_urls(self, page_num: int) -> List[str]:
        """
        For API-based scraper, we fetch data directly and return dummy URLs.
        """
        try:
            self.logger.info(f"Fetching SooqCars API page {page_num}")

            api_cars = self._fetch_api_page(page_num)

            if not api_cars:
                self.logger.warning(f"No cars found on API page {page_num}")
                return []

            self.current_page_cars = []
            for api_car in api_cars:
                car_data = self._convert_api_car_data(api_car)
                if car_data:
                    self.current_page_cars.append(car_data)

            # Return dummy URLs (we already have the data)
            dummy_urls = [f"sooqcars_car_{i}" for i in range(len(self.current_page_cars))]

            self.logger.info(f"Processed {len(self.current_page_cars)} cars from API page {page_num}")
            return dummy_urls

        except Exception as e:
            self.logger.error(f"Error fetching SooqCars API page {page_num}: {e}")
            return []


    def fetch_car_page(self, car_id: int):
        url = f"https://sooq-cars.com/om/en/ready/cars/{car_id}"
        r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        return r.text

    def get_car_detailed_data(self, car_id:int):
        html = self.fetch_car_page(car_id)

        soup = BeautifulSoup(html, "html.parser")
        h2 = soup.find("h2", string="Vehicle Information")

        if not h2:
            raise ValueError("Vehicle Information heading not found")

        ul = h2.find_next_sibling("ul")
        if not ul:
            raise ValueError("<ul> after Vehicle Information not found")

        car_details = {}
        for li in ul.find_all("li"):
            spans = li.find_all("span")
            if len(spans) >= 2:
                title = spans[0].get_text(strip=True)
                value = spans[1].get_text(strip=True)
                car_details[title] = value
        return car_details



    def extract_car_data(self, listing_url: str) -> Optional[Dict[str, Any]]:
        try:
            if "sooqcars_car_" in listing_url:
                index = int(listing_url.split("_")[-1])
                if 0 <= index < len(self.current_page_cars):
                    car_data = self.current_page_cars[index]
                    try:
                        detailed_data = self.get_car_detailed_data(car_data["id"])
                        car_data.update(detailed_data)
                    except Exception as e:
                        self.logger.warning(f"Failed to fetch detailed data for car {car_data.get('id')}: {e}")
                        # Continue with API data only

                    mapped_data = self.field_mapper.map_fields(car_data)

                    if not self.field_mapper.validate_mapped_data(mapped_data):
                        self.logger.warning(f"Data validation failed for SooqCars car {index}")
                        return None

                    final_data = self.clean_car_data(mapped_data)

                    # Add missing URL using external_id
                    if final_data.get('external_id') or final_data.get('id'):
                        external_id = final_data.get('external_id') or final_data.get('id')
                        final_data['listing_url'] = f"https://sooq-cars.com/om/en/ready/cars/{external_id}"

                    self.logger.debug(f"Successfully processed SooqCars car: {final_data.get('title', 'No title')}")
                    return final_data

            return None

        except Exception as e:
            self.logger.error(f"Error extracting SooqCars car data: {e}")
            return None

    def _setup_session_headers(self) -> None:
        """Setup HTTP headers based on your working scraper."""
        headers = {
            'accept': 'application/json',
            'accept-encoding': 'gzip, deflate, br, zstd',
            'accept-language': 'en-US,en;q=0.9,fa-IR;q=0.8,fa;q=0.7',
            'cache-control': 'no-cache',
            'origin': 'https://sooq-cars.com',
            'pragma': 'no-cache',
            'priority': 'u=1, i',
            'referer': 'https://sooq-cars.com/',
            'sec-ch-ua': '"Not;A=Brand";v="99", "Google Chrome";v="139", "Chromium";v="139"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"Windows"',
            'sec-fetch-dest': 'empty',
            'sec-fetch-mode': 'cors',
            'sec-fetch-site': 'same-site',
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36'
        }

        self.session.headers.update(headers)

    def _fetch_api_page(self, page_num: int, country: str = 'om') -> List[Dict[str, Any]]:
        """Fetch a page of data from SooqCars API."""
        try:
            params = {
                'page': page_num,
                'country': country
            }

            self.logger.debug(f"API request to page {page_num}")

            response = self.session.get(
                self.config.base_url,
                params=params,
                timeout=self.config.request_timeout
            )

            # Handle rate limiting
            if response.status_code == 429:
                retry_after = int(response.headers.get('Retry-After', 60))
                self.logger.warning(f"Rate limited. Waiting {retry_after} seconds...")
                time.sleep(retry_after)
                raise RateLimitExceededError(f"Rate limit exceeded, waited {retry_after}s")

            response.raise_for_status()
            data = response.json()

            # Check API response status
            if data.get('status') != 'success':
                error_msg = data.get('message', 'Unknown API error')
                self.logger.error(f"API error: {error_msg}")
                return []

            cars_data = data.get('data', [])
            self.logger.debug(f"API returned {len(cars_data)} cars for page {page_num}")

            return cars_data

        except requests.exceptions.RequestException as e:
            self.logger.error(f"API request failed for page {page_num}: {e}")
            return []
        except ValueError as e:
            self.logger.error(f"Invalid JSON response for page {page_num}: {e}")
            return []
        except Exception as e:
            self.logger.error(f"Unexpected error fetching page {page_num}: {e}")
            return []

    def _convert_api_car_data(self, api_car: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Convert API car data to our standard format."""
        try:
            # Basic conversion using the mapper
            car_data = {
                'id': str(api_car.get('id', '')),
                'title_en': api_car.get('title_en', ''),
                'title_ar': api_car.get('title_ar', ''),
                'price': str(api_car.get('price', '')),
                'currency': api_car.get('currency', 'OMR'),
                'phone_number': api_car.get('phone_number', ''),
                'main_image': api_car.get('main_image', ''),
                'approved_date': api_car.get('approved_date', ''),
                'is_favorite': api_car.get('is_favorite', False),
                'platform': 'sooqcars',
                'scraped_at': timezone.now().isoformat(),
                # SooqCars API doesn't provide location, default to Muscat, Oman
                'location': 'Muscat, Oman',
            }

            # Only return if we have essential data
            if car_data.get('title_en') and car_data.get('id'):
                return car_data

        except Exception as e:
            self.logger.warning(f"Error converting API car data: {e}")

        return None

    def get_total_pages_available(self, country: str = 'om') -> int:
        """
        Get total number of pages available from API.
        This can be used for dynamic page calculation.
        """
        try:
            # Fetch first page to get metadata
            response = self.session.get(
                self.config.base_url,
                params={'page': 1, 'country': country},
                timeout=10
            )
            response.raise_for_status()
            data = response.json()

            # Look for pagination info in response
            # This depends on API structure - adjust based on actual response
            pagination = data.get('pagination', {})
            total_pages = pagination.get('last_page', 10)  # Default to 10 if not found

            return min(total_pages, 50)  # Cap at 50 pages for safety

        except Exception as e:
            self.logger.warning(f"Could not determine total pages: {e}")
            return self.config.max_pages

    def validate_api_response(self, response_data: Dict[str, Any]) -> bool:
        """Validate API response structure."""
        if not isinstance(response_data, dict):
            return False

        if response_data.get('status') != 'success':
            return False

        data = response_data.get('data')
        if not isinstance(data, list):
            return False

        return True


