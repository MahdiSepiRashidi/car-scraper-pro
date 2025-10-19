"""
Management command to test individual scrapers.
Usage: python manage.py test_scraper dubizzle --pages 2
"""
from django.core.management.base import BaseCommand, CommandError
from apps.scrapers.services.dubizzle_scraper import DubizzleScraper
from apps.scrapers.services.opensooq_scraper import OpenSooqScraper
from apps.scrapers.services.sooqcars_scraper import SooqCarsScraper
from apps.scrapers.services.base_scraper import ScrapingConfig
from apps.scrapers.models import Platform


class Command(BaseCommand):
    help = 'Test individual scrapers for debugging and validation'

    def add_arguments(self, parser):
        parser.add_argument(
            'platform',
            type=str,
            help='Platform to test (dubizzle, opensooq, sooqcars)'
        )
        parser.add_argument(
            '--pages',
            type=int,
            default=1,
            help='Number of pages to scrape (default: 1)'
        )
        parser.add_argument(
            '--cars-per-page',
            type=int,
            default=5,
            help='Maximum cars per page (default: 5)'
        )
        parser.add_argument(
            '--save',
            action='store_true',
            help='Save scraped data to database'
        )

    def handle(self, *args, **options):
        platform_name = options['platform'].lower()
        max_pages = options['pages']
        max_cars_per_page = options['cars_per_page']
        save_data = options['save']

        self.stdout.write(
            self.style.SUCCESS(f'Testing {platform_name} scraper...')
        )

        try:
            # Create scraper based on platform
            scraper = self._create_scraper(platform_name, max_pages, max_cars_per_page)

            # Run scraping
            result = scraper.run_scraping() if save_data else self._test_scraper_without_saving(scraper)

            # Display results
            self._display_results(result, platform_name, save_data)

        except Exception as e:
            raise CommandError(f'Scraper test failed: {e}')

    def _create_scraper(self, platform_name: str, max_pages: int, max_cars_per_page: int):
        """Create scraper instance based on platform name."""

        # Platform configurations
        configs = {
            'dubizzle': ScrapingConfig(
                platform_name='Dubizzle',
                base_url='https://www.dubizzle.com.om/en/vehicles/cars-for-sale/',
                max_pages=max_pages,
                max_cars_per_page=max_cars_per_page,
                delay_between_requests=1.0,  # Faster for testing
            ),
            'opensooq': ScrapingConfig(
                platform_name='OpenSooq',
                base_url='https://om.opensooq.com/en/cars/cars-for-sale',
                max_pages=max_pages,
                max_cars_per_page=max_cars_per_page,
                delay_between_requests=1.0,
            ),
            'sooqcars': ScrapingConfig(
                platform_name='SooqCars',
                base_url='https://app.sooq-cars.com/api/v2/ready-car/filters',
                max_pages=max_pages,
                max_cars_per_page=max_cars_per_page,
                delay_between_requests=0.5,  # API can be faster
            ),
        }

        if platform_name not in configs:
            raise CommandError(f'Unknown platform: {platform_name}. Available: {list(configs.keys())}')

        config = configs[platform_name]

        # Create appropriate scraper
        if platform_name == 'dubizzle':
            return DubizzleScraper(config)
        elif platform_name == 'opensooq':
            return OpenSooqScraper(config)
        elif platform_name == 'sooqcars':
            return SooqCarsScraper(config)

    def _test_scraper_without_saving(self, scraper):
        """Test scraper without saving to database."""
        from apps.scrapers.services.base_scraper import ScrapingResult

        result = ScrapingResult()

        try:
            scraper.initialize()
            self.stdout.write('Extracting listing URLs...')

            for page_num in range(1, scraper.config.max_pages + 1):
                self.stdout.write(f'  Page {page_num}:')

                listing_urls = scraper.extract_listing_urls(page_num)
                result.cars_found += len(listing_urls)

                self.stdout.write(f'    Found {len(listing_urls)} listings')

                test_cars = listing_urls[:scraper.config.max_cars_per_page]

                for i, url in enumerate(test_cars):
                    self.stdout.write(f'    Testing car {i + 1}/{len(test_cars)}...')

                    car_data = scraper.extract_car_data(url)
                    if car_data:
                        result.cars_processed += 1
                        self._display_car_data(car_data, i + 1)
                    else:
                        result.errors.append(f'Failed to extract data from {url}')
                        self.stdout.write(self.style.ERROR(f'      Failed to extract data'))

                if page_num < scraper.config.max_pages:
                    import time
                    time.sleep(1)

        finally:
            scraper.cleanup()

        return result

    def _display_car_data(self, car_data: dict, car_num: int):
        """Display extracted car data."""
        self.stdout.write(f'      Car {car_num}: {car_data.get("title", "No title")[:50]}')

        # Show key fields
        key_fields = ['brand', 'model', 'year', 'price', 'currency', 'mileage', 'fuel_type']
        for field in key_fields:
            value = car_data.get(field)
            if value:
                self.stdout.write(f'        {field}: {value}')

    def _display_results(self, result, platform_name: str, saved: bool):
        """Display scraping results."""
        self.stdout.write('=' * 50)
        self.stdout.write(f'{platform_name.upper()} SCRAPER TEST RESULTS')
        self.stdout.write('=' * 50)
        self.stdout.write(f'Cars found: {result.cars_found}')

        # Fix: Show correct metric based on mode
        if saved:
            self.stdout.write(f'Cars saved: {result.cars_saved}')
            success_rate = (result.cars_saved / result.cars_found * 100) if result.cars_found > 0 else 0
        else:
            self.stdout.write(f'Cars processed: {result.cars_processed}')
            success_rate = (result.cars_processed / result.cars_found * 100) if result.cars_found > 0 else 0

        if result.errors:
            self.stdout.write(f'\nErrors ({len(result.errors)}):')
            for error in result.errors[:5]:  # Show first 5 errors
                self.stdout.write(f'  - {error}')

        self.stdout.write(f'\nSuccess rate: {success_rate:.1f}%')
        self.stdout.write('Test completed!')