import logging
from django.core.management.base import BaseCommand
from django.db import transaction,models
from django.utils import timezone
from apps.cars.models import Car
from apps.scrapers.models import RawCarData

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Fix data validation issues in the car database'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be fixed without making changes',
        )
        parser.add_argument(
            '--fix-years',
            action='store_true',
            help='Fix invalid year values',
        )
        parser.add_argument(
            '--fix-prices',
            action='store_true',
            help='Report suspicious price values',
        )
        parser.add_argument(
            '--normalize-text',
            action='store_true',
            help='Normalize text field values',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']

        if dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN MODE - No changes will be made"))

        total_fixes = 0

        if options.get('fix_years') or not any(
                [options.get('fix_years'), options.get('fix_prices'), options.get('normalize_text')]):
            total_fixes += self.fix_invalid_years(dry_run)

        if options.get('fix_prices') or not any(
                [options.get('fix_years'), options.get('fix_prices'), options.get('normalize_text')]):
            total_fixes += self.check_suspicious_prices(dry_run)

        if options.get('normalize_text') or not any(
                [options.get('fix_years'), options.get('fix_prices'), options.get('normalize_text')]):
            total_fixes += self.normalize_text_fields(dry_run)

        if not dry_run and total_fixes > 0:
            self.stdout.write(
                self.style.SUCCESS(f'Fixed {total_fixes} validation issues!')
            )

    def fix_invalid_years(self, dry_run):
        """Fix invalid year values"""
        current_year = timezone.now().year

        # Find cars with invalid years
        invalid_years = Car.objects.filter(
            models.Q(year__lt=1950) | models.Q(year__gt=current_year + 1)
        )

        if not invalid_years.exists():
            self.stdout.write("✓ No invalid years found")
            return 0

        self.stdout.write(f"Found {invalid_years.count()} cars with invalid years:")

        fixes = 0
        for car in invalid_years:
            old_year = car.year

            if car.year < 1950:
                new_year = self._extract_year_from_title(car.title) or 2000
            elif car.year > current_year + 1:
                new_year = current_year
            else:
                continue

            self.stdout.write(f"  Car {car.id}: {old_year} → {new_year} ({car.title})")

            if not dry_run:
                car.year = new_year
                car.save(update_fields=['year'])

            fixes += 1

        return fixes

    def _extract_year_from_title(self, title):
        """Try to extract year from car title"""
        if not title:
            return None

        import re
        # Look for 4-digit years in title
        matches = re.findall(r'\b(19[5-9]\d|20[0-4]\d)\b', title)
        if matches:
            return int(matches[-1])  # Take the last (most likely correct) year
        return None

    def check_suspicious_prices(self, dry_run):
        """Check for suspicious price values"""
        # Very cheap cars (< 500 OMR)
        cheap_cars = Car.objects.filter(price__lt=500)

        # Very expensive cars (> 100,000 OMR)
        expensive_cars = Car.objects.filter(price__gt=100000)

        if cheap_cars.exists():
            self.stdout.write(f"⚠️  Found {cheap_cars.count()} very cheap cars (< 500 OMR):")
            for car in cheap_cars[:10]:  # Show first 10
                self.stdout.write(f"  Car {car.id}: {car.price} OMR - {car.title}")

        if expensive_cars.exists():
            self.stdout.write(f"⚠️  Found {expensive_cars.count()} very expensive cars (> 100k OMR):")
            for car in expensive_cars[:10]:  # Show first 10
                self.stdout.write(f"  Car {car.id}: {car.price} OMR - {car.title}")

        return 0  # We don't auto-fix prices, just report

    def normalize_text_fields(self, dry_run):
        """Normalize text field values"""
        text_fields = ['fuel_type', 'transmission', 'body_type', 'condition', 'color']
        fixes = 0

        for field_name in text_fields:
            field_fixes = 0

            # Get all cars with non-null values for this field
            cars_with_field = Car.objects.exclude(**{f"{field_name}__isnull": True}).exclude(
                **{f"{field_name}__exact": ""})

            for car in cars_with_field:
                value = getattr(car, field_name)
                if isinstance(value, str) and value:
                    # Normalize: strip whitespace, convert to lowercase
                    normalized = value.strip().lower()

                    if normalized != value:
                        self.stdout.write(f"  Car {car.id} {field_name}: '{value}' → '{normalized}'")

                        if not dry_run:
                            setattr(car, field_name, normalized)
                            car.save(update_fields=[field_name])

                        field_fixes += 1

            if field_fixes > 0:
                self.stdout.write(f"✓ Normalized {field_fixes} {field_name} values")
                fixes += field_fixes
            else:
                self.stdout.write(f"✓ No normalization needed for {field_name}")

        return fixes