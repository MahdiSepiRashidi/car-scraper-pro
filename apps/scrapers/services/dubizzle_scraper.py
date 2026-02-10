"""
Dubizzle scraper implementation based on your production scraper.
Uses requests + BeautifulSoup + JSON-LD + dataLayer + HTML parsing.
(No Selenium/ChromeDriver needed)
"""
import logging
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from django.conf import settings
from django.utils import timezone

from apps.common.exceptions import ScrapingError, ScrapingTimeoutError
from apps.common.utils import clean_text, parse_relative_time

from ..extractors.base_extractor import (DataLayerExtractor, HTMLExtractor,
                                         JSONLDExtractor)
from ..mappers.dubizzle_mapper import DubizzleFieldMapper
from .base_scraper import BaseScraper, ScrapingConfig


class DubizzleScraper(BaseScraper):
    """
    Dubizzle scraper using requests + BeautifulSoup.
    Implements the comprehensive extraction logic from your production scraper.
    """

    def __init__(self, config: ScrapingConfig = None):
        if config is None:
            config = ScrapingConfig(
                platform_name='Dubizzle',
                base_url='https://dubizzle.oman.com/en/motors/cars-for-sale/',
                max_pages=600,
                max_cars_per_page=20,
                delay_between_requests=2.0,
                request_timeout=30,
                max_retries=3
            )

        super().__init__(config)

        # Initialize extractors
        self.json_ld_extractor = JSONLDExtractor()
        self.datalayer_extractor = DataLayerExtractor()
        self.html_extractor = HTMLExtractor(self._get_html_selectors())

        # Initialize field mapper
        self.field_mapper = DubizzleFieldMapper()

        # Tracking
        self.seen_urls = set()

    def initialize(self) -> None:
        """Initialize requests session."""
        try:
            self.session = requests.Session()
            self.session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
            })
            self.logger.info("Dubizzle scraper initialized successfully (using requests)")
        except Exception as e:
            raise ScrapingError(f"Failed to initialize Dubizzle scraper: {e}")

    def cleanup(self) -> None:
        """Cleanup session resources."""
        if hasattr(self, 'session') and self.session:
            try:
                self.session.close()
                self.logger.info("Dubizzle scraper cleaned up successfully")
            except Exception as e:
                self.logger.warning(f"Error during cleanup: {e}")
            finally:
                self.session = None

    def extract_listing_urls(self, page_num: int) -> List[str]:
        """
        Extract car listing URLs from search results page.

        Args:
            page_num: Page number to scrape

        Returns:
            List of car listing URLs
        """
        try:
            # Build page URL
            if page_num == 1:
                page_url = self.config.base_url
            else:
                separator = '&' if '?' in self.config.base_url else '?'
                page_url = f"{self.config.base_url}{separator}page={page_num}"

            self.logger.info(f"Extracting listings from page {page_num}: {page_url}")

            # Use requests instead of Selenium
            response = self.session.get(page_url, timeout=self.config.request_timeout)
            if response.status_code in (403, 429):
                self.logger.error(
                    f"Blocked by Dubizzle (HTTP {response.status_code}) while loading {page_url}. "
                    "Likely needs JS/cookies or anti-bot mitigation."
                )
                return []
            response.raise_for_status()

            # Parse page with BeautifulSoup
            soup = BeautifulSoup(response.text, 'html.parser')

            # Extract listing URLs
            listing_urls = self._extract_listings_from_soup(soup, base_url=response.url)

            self.logger.info(f"Found {len(listing_urls)} listings on page {page_num}")
            return listing_urls

        except requests.exceptions.Timeout:
            self.logger.error(f"Timeout loading page {page_num}")
            return []
        except requests.exceptions.HTTPError as e:
            status = getattr(getattr(e, "response", None), "status_code", None)
            self.logger.error(f"HTTP error loading page {page_num} (status={status}): {e}")
            return []
        except Exception as e:
            self.logger.error(f"Error extracting listings from page {page_num}: {e}")
            return []

    def extract_car_data(self, listing_url: str) -> Optional[Dict[str, Any]]:
        """
        Extract complete car data from listing page.
        """
        try:
            self.logger.debug(f"Extracting car data from: {listing_url}")

            # Fetch page with retry mechanism
            max_retries = 2
            response = None

            for attempt in range(max_retries):
                try:
                    self.logger.debug(f"Loading page (attempt {attempt + 1}/{max_retries})...")
                    response = self.session.get(listing_url, timeout=self.config.request_timeout)
                    response.raise_for_status()
                    break
                except requests.exceptions.Timeout:
                    if attempt < max_retries - 1:
                        self.logger.warning(
                            f"Page load timeout, retrying in 5 seconds... "
                            f"(attempt {attempt + 1}/{max_retries})"
                        )
                        time.sleep(5)
                    else:
                        self.logger.error(
                            f"Failed to load page after {max_retries} attempts"
                        )
                        return None
                except requests.exceptions.RequestException as e:
                    self.logger.error(f"Request error: {e}")
                    return None

            if not response:
                return None

            # Parse with BeautifulSoup
            soup = BeautifulSoup(response.text, 'html.parser')

            # Initialize car data
            car_data = {}

            # Method 1: Extract from JSON-LD (primary method)
            json_ld_data = self.json_ld_extractor.extract(soup)
            if json_ld_data:
                car_data.update(json_ld_data)
                self.logger.debug(f"Extracted {len(json_ld_data)} fields from JSON-LD")

            # Method 2: Extract from dataLayer (for coded fields)
            datalayer_data = self.datalayer_extractor.extract(soup)
            if datalayer_data:
                car_data.update(datalayer_data)
                self.logger.debug(f"Extracted {len(datalayer_data)} fields from dataLayer")

            # Method 3: Extract from HTML (fallback and additional fields)
            html_data = self.html_extractor.extract(soup)
            if html_data:
                car_data.update(html_data)
                self.logger.debug(f"Extracted {len(html_data)} fields from HTML")

            # Method 4: Extract images from page (without loading them)
            if 'images' not in car_data or not car_data['images']:
                images = self._extract_images_from_html(soup)
                if images:
                    car_data['images'] = images
                    self.logger.debug(f"Extracted {len(images)} images from HTML")

            # لاگ داده خام
            self.logger.info(f"RAW DATA keys before mapping: {list(car_data.keys())}")

            # اگه هیچ داده‌ای نگرفتیم
            if not car_data or len(car_data) < 3:
                self.logger.error(f"No sufficient data extracted! Only {len(car_data)} fields")
                return None

            # Apply Dubizzle-specific field mappings
            mapped_data = self.field_mapper.map_fields(car_data)

            self.logger.info(f"MAPPED DATA keys after mapping: {list(mapped_data.keys())}")

            # اضافه کردن metadata
            mapped_data['url'] = listing_url
            mapped_data['listing_url'] = listing_url
            mapped_data['scraped_at'] = timezone.now()
            mapped_data['platform'] = 'Dubizzle'

            # استخراج external_id از URL
            if not mapped_data.get('external_id') and not mapped_data.get('id'):
                extracted_id = self._extract_id_from_url(listing_url)
                mapped_data['id'] = extracted_id
                mapped_data['external_id'] = extracted_id
            elif mapped_data.get('id') and not mapped_data.get('external_id'):
                mapped_data['external_id'] = mapped_data['id']
            elif mapped_data.get('external_id') and not mapped_data.get('id'):
                mapped_data['id'] = mapped_data['external_id']

            # Body type is now determined from dictionary, not scraped
            # See apps.scrapers.utils.body_type_lookup for implementation
            
            # لاگ نهایی
            self.logger.info(f"FINAL DATA: {len(mapped_data)} fields")
            self.logger.info(f"Has title: {bool(mapped_data.get('title'))}")
            self.logger.info(f"Has brand: {bool(mapped_data.get('brand'))}")
            self.logger.info(f"Has price: {bool(mapped_data.get('price'))}")
            self.logger.info(f"External ID: {mapped_data.get('external_id')}")

            # چک نهایی
            if not mapped_data.get('title') and not mapped_data.get('brand'):
                self.logger.error("No title or brand found! Data quality too low")
                self.logger.error(f"Final data: {mapped_data}")
                return None

            return mapped_data

        except Exception as e:
            self.logger.error(f"Failed to extract car data from {listing_url}: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return None

    def _extract_listings_from_soup(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """Extract listing URLs from soup object."""
        import re

        listing_urls: List[str] = []

        try:
            # Find listing blocks using aria-label
            listing_blocks = soup.find_all("li", {"aria-label": "Listing"})

            for block in listing_blocks:
                try:
                    # Find link within the block
                    link = block.find("a")
                    if not link or not link.get("href"):
                        continue

                    relative_url = link["href"]

                    # Convert to absolute URL
                    full_url = urljoin(base_url, relative_url)

                    # Check if we've seen this URL before
                    if full_url in self.seen_urls:
                        continue

                    listing_urls.append(full_url)
                    self.seen_urls.add(full_url)

                except Exception as e:
                    self.logger.warning(f"Error extracting listing URL: {e}")
                    continue

            # Fallback: if Dubizzle changed markup, scan anchors for listing-like URLs.
            if not listing_urls:
                hrefs = []
                for a in soup.find_all("a"):
                    href = a.get("href")
                    if not href:
                        continue
                    hrefs.append(href)

                # Most stable heuristic: listing pages tend to include an ID number.
                id_re = re.compile(r"(?:^|/|-)ID\\d+", re.IGNORECASE)
                for href in hrefs:
                    if not id_re.search(href):
                        continue
                    full_url = urljoin(base_url, href)

                    if full_url in self.seen_urls:
                        continue

                    listing_urls.append(full_url)
                    self.seen_urls.add(full_url)

        except Exception as e:
            self.logger.error(f"Error parsing listing blocks: {e}")

        return listing_urls

    def _extract_id_from_url(self, url: str) -> str:
        """Extract car ID from Dubizzle URL."""
        import re

        # Dubizzle URLs typically have format: .../cars/cars-for-sale/BRAND-MODEL-ID12345.html
        patterns = [
            r'ID(\d+)',
            r'/(\d+)/?$',
            r'id=(\d+)',
        ]

        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return f"dubizzle_{match.group(1)}"

        # Fallback: use hash of URL
        import hashlib
        return f"dubizzle_{hashlib.md5(url.encode()).hexdigest()[:12]}"

    def _get_html_selectors(self) -> Dict[str, str]:
        """Get CSS selectors for HTML extraction."""
        return {
            'price': 'span[aria-label="Price"]',
            'location': 'span[aria-label="Location"]',
            'description': 'div[aria-label="Description"] span',
            'image': 'img[aria-label="Image"]',
        }

    def _extract_images_from_html(self, soup: BeautifulSoup) -> List[str]:
        """Extract image URLs from page HTML without loading images."""
        images = []

        # Try multiple selectors for car images
        image_selectors = [
            'img[data-testid*="image"]',
            'img[alt*="car" i]',
            'picture img',
            'div[class*="gallery"] img',
            'div[class*="image"] img',
            '.swiper-slide img',
        ]

        for selector in image_selectors:
            img_tags = soup.select(selector)
            for img in img_tags:
                # Try different attribute names
                src = (img.get('src') or
                      img.get('data-src') or
                      img.get('data-lazy-src') or
                      img.get('srcset', '').split(',')[0].split()[0])

                if src and src.startswith('http') and src not in images:
                    images.append(src)

            if images:
                break

        return images[:20]  # Limit to first 20 images
