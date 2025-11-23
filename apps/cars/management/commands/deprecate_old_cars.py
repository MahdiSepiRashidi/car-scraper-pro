"""
Management command to run car deprecation immediately.
Usage: python manage.py deprecate_old_cars
"""
from django.core.management.base import BaseCommand
from apps.cars.tasks import cleanup_old_cars


class Command(BaseCommand):
    help = 'Mark old cars as deprecated immediately'

    def add_arguments(self, parser):
        parser.add_argument(
            '--hours',
            type=int,
            default=168,
            help='Number of hours threshold (default: 168 = 7 days)'
        )

    def handle(self, *args, **options):
        hours = options['hours']
        self.stdout.write(f'Running deprecation check (threshold: {hours} hours)...')

        result = cleanup_old_cars(hours_old=hours)
        
        if result.get('success'):
            count = result.get('cars_deprecated', 0)
            self.stdout.write(
                self.style.SUCCESS(f'✓ Deprecated {count} cars')
            )
        else:
            self.stdout.write(
                self.style.ERROR(f'✗ Failed: {result.get("error")}')
            )
