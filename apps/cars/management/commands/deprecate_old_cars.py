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
            '--days',
            type=int,
            default=7,
            help='Number of days threshold (default: 7)'
        )

    def handle(self, *args, **options):
        days = options['days']
        self.stdout.write(f'Running deprecation check (threshold: {days} days)...')
        
        result = cleanup_old_cars(days_old=days)
        
        if result.get('success'):
            count = result.get('cars_deprecated', 0)
            self.stdout.write(
                self.style.SUCCESS(f'✓ Deprecated {count} cars')
            )
        else:
            self.stdout.write(
                self.style.ERROR(f'✗ Failed: {result.get("error")}')
            )
