from datetime import timedelta
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from apps.cars.repositories.inventory_query import (
    apply_car_attribute_filters,
    apply_search_exact_filters,
    normalize_platforms,
)
from apps.cars.repositories.model_resolution import normalize_token
from apps.cars.repositories.name_matching import normalize_for_matching
from apps.cars.models import Brand, Car, CarModel
from apps.cars.management.commands.validate_car_urls import Command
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


class ValidateCarUrlsSooqCarsDetectionTests(SimpleTestCase):
    def test_sooq_cars_hyphen_domain_uses_get_detection(self):
        cmd = Command()

        class MockResponse:
            status_code = 200
            url = 'https://sooq-cars.com/om/en/ready/cars/123'
            text = '<html><body><h1>Valid listing</h1></body></html>'

        with patch('apps.cars.management.commands.validate_car_urls.requests.get', return_value=MockResponse()) as mock_get:
            with patch('apps.cars.management.commands.validate_car_urls.requests.head') as mock_head:
                status = cmd._check_url('https://sooq-cars.com/om/en/ready/cars/123', timeout=5, delay=0)

        self.assertEqual(status, 200)
        mock_get.assert_called_once()
        mock_head.assert_not_called()

    def test_sooq_cars_generic_fallback_is_treated_as_404(self):
        cmd = Command()

        class MockResponse:
            status_code = 200
            url = 'https://sooq-cars.com/om/en/ready/cars/1622707'
            text = '<html><body><meta name="description" content="Find the perfect car at Sooq Cars"></body></html>'

        with patch('apps.cars.management.commands.validate_car_urls.requests.get', return_value=MockResponse()):
            status = cmd._check_url('https://sooq-cars.com/om/en/ready/cars/1622707', timeout=5, delay=0)

        self.assertEqual(status, 404)


class SharedRepositoryHelperTests(SimpleTestCase):
    def test_normalize_platforms_defaults_to_sooqcars(self):
        self.assertEqual(normalize_platforms(None), ["sooqcars"])
        self.assertEqual(normalize_platforms(""), ["sooqcars"])
        self.assertEqual(normalize_platforms([]), ["sooqcars"])

    def test_normalize_platforms_cleans_values(self):
        self.assertEqual(
            normalize_platforms(" sooqcars, OpenSooq , ,dubizzle "),
            ["sooqcars", "opensooq", "dubizzle"],
        )
        self.assertEqual(
            normalize_platforms([" SooqCars ", "OPENSOOQ"]),
            ["sooqcars", "opensooq"],
        )

    def test_normalize_helpers(self):
        self.assertEqual(normalize_token(" S-Class "), "sclass")
        self.assertEqual(normalize_for_matching("Land Cruiser"), "landcruiser")

    def test_apply_car_attribute_filters_calls_filter_for_each_input(self):
        class DummyQS:
            def __init__(self):
                self.calls = []

            def filter(self, *args, **kwargs):
                self.calls.append((args, kwargs))
                return self

        qs = DummyQS()
        result = apply_car_attribute_filters(
            qs,
            brand_ids=[1, 2],
            model_text="Camry",
            body_type_text="Sedan",
            year=2020,
            years=[2020, 2021],
            platforms=["sooqcars"],
            min_price=1000,
            max_price=5000,
            min_mileage=10,
            max_mileage=100,
            fuel_type="gasoline",
            transmission="automatic",
            color_text="white",
        )

        self.assertIs(result, qs)
        self.assertGreaterEqual(len(qs.calls), 10)

    def test_apply_search_exact_filters_calls_filter_for_inputs(self):
        class DummyQS:
            def __init__(self):
                self.calls = []

            def filter(self, *args, **kwargs):
                self.calls.append((args, kwargs))
                return self

        qs = DummyQS()
        result = apply_search_exact_filters(
            qs,
            brand="toyota",
            model="camry",
            body_type="Sedan",
            color="White",
            city="Muscat",
            location_state="Muscat",
            platform="sooqcars",
        )

        self.assertIs(result, qs)
        self.assertEqual(len(qs.calls), 7)
