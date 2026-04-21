from datetime import timedelta
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.cars.models import Brand, Car, CarModel
from apps.scrapers.models import Platform


@override_settings(
    CACHES={
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'cars-tests',
        }
    }
)
class ValidateCarUrlsCommandTests(TestCase):
    def setUp(self):
        self.platform = Platform.objects.create(
            name='TestPlatform',
            base_url='https://example.com',
            scraping_method='requests',
        )
        self.brand = Brand.objects.create(name='Toyota')
        self.model = CarModel.objects.create(brand=self.brand, name='Camry')

    def _create_car(self, external_id: str, listing_url: str) -> Car:
        now = timezone.now()
        return Car.objects.create(
            platform=self.platform,
            external_id=external_id,
            listing_url=listing_url,
            title=f'Car {external_id}',
            brand=self.brand,
            model=self.model,
            year=2020,
            price=5000,
            posted_at=now - timedelta(days=1),
        )

    def test_validate_car_urls_rotates_checked_subset(self):
        self._create_car('c1', 'https://example.com/c1')
        self._create_car('c2', 'https://example.com/c2')
        self._create_car('c3', 'https://example.com/c3')

        with patch(
            'apps.cars.management.commands.validate_car_urls.Command._check_url',
            return_value=200,
        ) as check_mock:
            call_command('validate_car_urls', limit=2, workers=1, timeout=1, delay=0)
            call_command('validate_car_urls', limit=2, workers=1, timeout=1, delay=0)

        checked_urls = [call.args[0] for call in check_mock.call_args_list]
        self.assertEqual(
            checked_urls,
            [
                'https://example.com/c1',
                'https://example.com/c2',
                'https://example.com/c3',
                'https://example.com/c1',
            ],
        )

    def test_validate_car_urls_marks_404_as_unavailable(self):
        car = self._create_car('dead1', 'https://example.com/dead1')

        with patch(
            'apps.cars.management.commands.validate_car_urls.Command._check_url',
            return_value=404,
        ):
            call_command('validate_car_urls', limit=1, workers=1, timeout=1, delay=0)

        car.refresh_from_db()
        self.assertFalse(car.is_available)
