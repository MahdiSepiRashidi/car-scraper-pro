"""
Management command to backfill city data for cars by scraping detail pages.
"""
import time
import logging
from django.core.management.base import BaseCommand
from django.db.models import Q
from apps.cars.models import Car
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Backfill city data for cars with NULL/empty city by fetching detail pages'

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=None, help='Limit number of cars to process')
        parser.add_argument('--platform', type=str, help='Only process specific platform')

    def handle(self, *args, **options):
        # Get cars with NULL/empty city
        queryset = Car.objects.filter(Q(city__isnull=True) | Q(city=''))

        if options['platform']:
            queryset = queryset.filter(platform__name=options['platform'])

        if options['limit']:
            queryset = queryset[:options['limit']]

        total = queryset.count()
        self.stdout.write(f"Processing {total} cars with NULL city...")

        # Setup Selenium
        driver = self._setup_driver()

        updated = 0
        failed = 0

        try:
            for i, car in enumerate(queryset, 1):
                try:
                    self.stdout.write(f"[{i}/{total}] Processing car {car.id}: {car.listing_url}")

                    city = self._extract_city(driver, car.listing_url)

                    if city:
                        car.city = city
                        car.save(update_fields=['city'])
                        updated += 1
                        self.stdout.write(self.style.SUCCESS(f"  ✓ Updated city: {city}"))
                    else:
                        failed += 1
                        self.stdout.write(self.style.WARNING(f"  ✗ No city found"))

                    # Rate limiting
                    time.sleep(1)

                except Exception as e:
                    failed += 1
                    logger.error(f"Error processing car {car.id}: {e}")
                    self.stdout.write(self.style.ERROR(f"  ✗ Error: {e}"))

        finally:
            driver.quit()

        self.stdout.write(self.style.SUCCESS(f"\nCompleted: {updated} updated, {failed} failed"))

    def _setup_driver(self):
        """Setup headless Chrome"""
        options = Options()
        options.add_argument('--headless')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')

        service = Service(ChromeDriverManager().install())
        return webdriver.Chrome(service=service, options=options)

    def _extract_city(self, driver, url):
        """Extract city from car detail page"""
        try:
            driver.get(url)
            time.sleep(3)  # Wait for JS

            # Try extracting from JavaScript dataLayer (Dubizzle)
            script = driver.execute_script("return window.dataLayer ? JSON.stringify(window.dataLayer) : null;")
            if script:
                import json
                import re
                # Extract loc_name or loc_2_name from dataLayer
                match = re.search(r'"loc_(?:2_)?name":"([^"]+)"', script)
                if match:
                    city_text = match.group(1)
                    city = self._parse_city_from_text(city_text)
                    if city:
                        return city

            # Fallback: parse HTML
            soup = BeautifulSoup(driver.page_source, 'html.parser')
            text = soup.get_text()
            return self._parse_city_from_text(text)

        except Exception as e:
            logger.error(f"Error extracting city from {url}: {e}")
            return None

    def _parse_city_from_text(self, text):
        """Extract Oman city from text"""
        oman_cities = {
            'Muscat': ['muscat', 'مسقط'],
            'Salalah': ['salalah', 'صلالة'],
            'Sohar': ['sohar', 'صحار'],
            'Nizwa': ['nizwa', 'نزوى'],
            'Sur': ['sur', 'صور'],
            'Ibri': ['ibri', 'عبري'],
            'Buraimi': ['buraimi', 'البريمي'],
        }

        text_lower = text.lower()
        for city, variations in oman_cities.items():
            if any(var in text_lower for var in variations):
                return city

        return None
