from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.cars.models import Brand, Car, CarModel
from apps.scrapers.models import Platform
from apps.wizard.serializers import MakeOptionSerializer
from apps.wizard.views import normalize_platforms, scope_active_inventory


class WizardInventoryScopeTests(TestCase):
    def setUp(self):
        self.sooqcars = Platform.objects.create(
            name="sooqcars",
            base_url="https://sooqcars.com",
            scraping_method=Platform.ScrapingMethod.API_DIRECT,
        )
        self.opensooq = Platform.objects.create(
            name="opensooq",
            base_url="https://opensooq.com",
            scraping_method=Platform.ScrapingMethod.REQUESTS,
        )
        self.brand = Brand.objects.create(name="Toyota")
        self.model = CarModel.objects.create(brand=self.brand, name="Camry")

    def create_car(self, platform, external_id, *, stale=False):
        car = Car.objects.create(
            platform=platform,
            external_id=external_id,
            listing_url=f"https://example.com/{external_id}",
            title=f"Car {external_id}",
            brand=self.brand,
            model=self.model,
            year=2022,
            price=10000,
            posted_at=timezone.now(),
        )
        if stale:
            Car.objects.filter(id=car.id).update(
                last_seen_at=timezone.now() - timedelta(days=8)
            )
            car.refresh_from_db()
        return car

    def test_normalize_platforms_defaults_to_sooqcars(self):
        self.assertEqual(normalize_platforms(None), ["sooqcars"])
        self.assertEqual(normalize_platforms(""), ["sooqcars"])

    def test_scope_active_inventory_defaults_to_recent_sooqcars_only(self):
        fresh_sooqcars = self.create_car(self.sooqcars, "fresh-sooqcars")
        self.create_car(self.opensooq, "fresh-opensooq")
        self.create_car(self.sooqcars, "stale-sooqcars", stale=True)

        scoped_ids = set(scope_active_inventory(Car.objects.all()).values_list("id", flat=True))

        self.assertEqual(scoped_ids, {fresh_sooqcars.id})


class WizardLogoSerializerTests(TestCase):
    def test_logo_url_points_to_local_static_asset(self):
        serializer = MakeOptionSerializer()
        logo_url = serializer.get_logo_url({"name": "Toyota"})

        self.assertEqual(logo_url, "/static/toyota.png")

    def test_logo_aliases_resolve_existing_assets(self):
        serializer = MakeOptionSerializer()
        self.assertEqual(serializer.get_logo_url({"name": "Land"}), "/static/land-rover.png")
        self.assertEqual(serializer.get_logo_url({"name": "Great"}), "/static/great-wall.png")
        self.assertEqual(serializer.get_logo_url({"name": "Ashok"}), "/static/ashok-leyland.png")
        self.assertEqual(serializer.get_logo_url({"name": "Alfa"}), "/static/alfa-romeo.png")
        self.assertEqual(serializer.get_logo_url({"name": "Aston"}), "/static/aston-martin.png")

    def test_logo_lookup_uses_available_extension(self):
        serializer = MakeOptionSerializer()
        self.assertEqual(serializer.get_logo_url({"name": "Man"}), "/static/man.jpg")

    def test_missing_logo_falls_back_to_avatar(self):
        serializer = MakeOptionSerializer()
        self.assertEqual(serializer.get_logo_url({"name": "Sharmax"}), "/static/avatar.png")
