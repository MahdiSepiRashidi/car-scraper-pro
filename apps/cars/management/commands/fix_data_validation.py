# Management command جدید: management/commands/fix_data_validation.py
"""
Django management command to fix data validation issues
"""
from django.core.management.base import BaseCommand
from django.db import transaction,models
from apps.cars.models import Car
from apps.scrapers.models import RawCarData


class Command(BaseCommand):
    help = 'Fix data validation issues in the database'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be fixed without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']

        if dry_run:
            self.stdout.write("DRY RUN - No changes will be made")

        self.fix_empty_numeric_fields(dry_run)
        self.fix_invalid_years(dry_run)
        self.fix_invalid_prices(dry_run)
        self.normalize_text_fields(dry_run)

        if not dry_run:
            self.stdout.write(
                self.style.SUCCESS('Data validation fixes completed!')
            )

    def fix_empty_numeric_fields(self, dry_run):
        """Fix empty string values in numeric fields"""
        self.stdout.write("Checking numeric fields...")

        numeric_fields = ['mileage', 'engine_size', 'power_hp', 'consumption_l_100_km',
                          'number_of_doors', 'number_of_seats']

        for field in numeric_fields:
            # Find cars with empty string in numeric fields
            # Note: We can't use filter with empty string on IntegerField/FloatField
            # So we'll handle this in Python

            problem_cars = []
            for car in Car.objects.all():
                try:
                    value = getattr(car, field)
                    if isinstance(value, str) and value == '':
                        problem_cars.append((car.id, field))
                except:
                    continue

            if problem_cars:
                self.stdout.write(f"Found {len(problem_cars)} cars with empty {field}")

                if not dry_run:
                    for car_id, field_name in problem_cars:
                        car = Car.objects.get(id=car_id)
                        setattr(car, field_name, None)
                        car.save(update_fields=[field_name])

    def fix_invalid_years(self, dry_run):
        """Fix invalid year values"""
        from django.utils import timezone
        current_year = timezone.now().year

        invalid_years = Car.objects.filter(
            models.Q(year__lt=1950) | models.Q(year__gt=current_year + 1)
        )

        if invalid_years.exists():
            self.stdout.write(f"Found {invalid_years.count()} cars with invalid years")

            if not dry_run:
                for car in invalid_years:
                    # Set to reasonable default or extract from title
                    if car.year < 1950:
                        car.year = 2000  # Default old car year
                    elif car.year > current_year + 1:
                        car.year = current_year  # Default to current year
                    car.save(update_fields=['year'])

    def fix_invalid_prices(self, dry_run):
        """Fix invalid price values"""
        invalid_prices = Car.objects.filter(
            models.Q(price__lt=100) | models.Q(price__gt=500000)
        )

        if invalid_prices.exists():
            self.stdout.write(f"Found {invalid_prices.count()} cars with suspicious prices")

            for car in invalid_prices:
                self.stdout.write(f"Car {car.id}: {car.price} {car.currency}")
                # Don't auto-fix prices, just report

    def normalize_text_fields(self, dry_run):
        """Normalize text fields"""
        text_fields = ['fuel_type', 'transmission', 'body_type', 'condition', 'color']

        for field in text_fields:
            if not dry_run:
                # Remove leading/trailing whitespace and normalize case
                for car in Car.objects.exclude(**{f"{field}__isnull": True}):
                    value = getattr(car, field)
                    if isinstance(value, str) and value:
                        normalized = value.strip().lower()
                        if normalized != value:
                            setattr(car, field, normalized)
                            car.save(update_fields=[field])