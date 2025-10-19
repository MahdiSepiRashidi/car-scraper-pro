"""
Management command to test API endpoints.
Usage: python manage.py test_api
"""

from django.core.management.base import BaseCommand, CommandError
from django.test.client import Client
from django.urls import reverse
import json


class Command(BaseCommand):
    help = 'Test API endpoints to verify Phase 4 implementation'

    def add_arguments(self, parser):
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Show detailed response data'
        )

    def handle(self, *args, **options):
        verbose = options['verbose']
        client = Client()

        self.stdout.write(self.style.SUCCESS('🚀 Testing API Endpoints...\n'))

        # Test list
        tests = [
            self._test_car_list,
            self._test_brand_list,
            self._test_search,
            self._test_stats,
        ]

        passed = 0
        failed = 0

        for test in tests:
            try:
                test(client, verbose)
                passed += 1
            except Exception as e:
                failed += 1
                self.stdout.write(self.style.ERROR(f'   ✗ Test failed: {e}'))

        # Summary
        self.stdout.write('\n' + '=' * 50)
        self.stdout.write(self.style.SUCCESS(f'✓ Passed: {passed}'))
        if failed > 0:
            self.stdout.write(self.style.ERROR(f'✗ Failed: {failed}'))
        self.stdout.write('=' * 50)

    def _test_car_list(self, client, verbose):
        """Test car listing endpoint."""
        self.stdout.write('\n📝 Testing Car List API...')

        response = client.get('/api/v1/cars/')

        if response.status_code == 200:
            data = response.json()
            self.stdout.write(self.style.SUCCESS(f'   ✓ Status: {response.status_code}'))
            self.stdout.write(f'   ✓ Total cars: {data.get("count", 0)}')

            if verbose and 'results' in data:
                self.stdout.write(f'   ✓ First car: {json.dumps(data["results"][0], indent=2)}')
        else:
            raise CommandError(f'Failed with status {response.status_code}')

    def _test_brand_list(self, client, verbose):
        """Test brand listing endpoint."""
        self.stdout.write('\n🏷️  Testing Brand List API...')

        response = client.get('/api/v1/brands/')

        if response.status_code == 200:
            data = response.json()
            self.stdout.write(self.style.SUCCESS(f'   ✓ Status: {response.status_code}'))
            self.stdout.write(f'   ✓ Total brands: {data.get("count", 0)}')
        else:
            raise CommandError(f'Failed with status {response.status_code}')

    def _test_search(self, client, verbose):
        """Test search endpoint."""
        self.stdout.write('\n🔍 Testing Search API...')

        response = client.get('/api/v1/search/search/?query=toyota')

        if response.status_code == 200:
            data = response.json()
            self.stdout.write(self.style.SUCCESS(f'   ✓ Status: {response.status_code}'))
            self.stdout.write(f'   ✓ Results found: {data.get("total_count", 0)}')
            self.stdout.write(f'   ✓ Search time: {data.get("search_time_ms", 0)}ms')
        else:
            raise CommandError(f'Failed with status {response.status_code}')

    def _test_stats(self, client, verbose):
        """Test statistics endpoint."""
        self.stdout.write('\n📊 Testing Stats API...')

        response = client.get('/api/v1/stats/market_overview/')

        if response.status_code == 200:
            data = response.json()
            self.stdout.write(self.style.SUCCESS(f'   ✓ Status: {response.status_code}'))
            self.stdout.write(f'   ✓ Total cars in market: {data.get("total_cars", 0)}')
            self.stdout.write(f'   ✓ Total brands: {data.get("total_brands", 0)}')
        else:
            raise CommandError(f'Failed with status {response.status_code}')