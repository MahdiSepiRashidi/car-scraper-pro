"""
Management command to validate car listing URLs and mark 404s as unavailable.
"""
import time
import logging
from urllib.parse import urlparse
from django.core.management.base import BaseCommand
from django.core.cache import cache
from apps.cars.models import Car
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Validate car listing URLs and mark 404/removed cars as unavailable'

    def add_arguments(self, parser):
        parser.add_argument(
            '--limit',
            type=int,
            default=None,
            help='Limit number of cars to check'
        )
        parser.add_argument(
            '--platform',
            type=str,
            help='Only check specific platform (dubizzle, opensooq, sooqcars)'
        )
        parser.add_argument(
            '--brand',
            type=str,
            help='Only check specific brand'
        )
        parser.add_argument(
            '--model',
            type=str,
            help='Only check specific model'
        )
        parser.add_argument(
            '--workers',
            type=int,
            default=10,
            help='Number of concurrent workers (default: 10)'
        )
        parser.add_argument(
            '--timeout',
            type=int,
            default=10,
            help='Request timeout in seconds (default: 10)'
        )
        parser.add_argument(
            '--delay',
            type=float,
            default=0.5,
            help='Delay (seconds) before each request to reduce rate limits (default: 0.5)'
        )

    def handle(self, *args, **options):
        # Build queryset
        base_queryset = Car.objects.filter(
            is_available=True,
            is_deleted=False,
        ).order_by('id')

        if options['platform']:
            base_queryset = base_queryset.filter(platform__name__icontains=options['platform'])

        if options['brand']:
            base_queryset = base_queryset.filter(brand__name__icontains=options['brand'])

        if options['model']:
            base_queryset = base_queryset.filter(model__name__icontains=options['model'])

        total_available = base_queryset.count()
        if total_available == 0:
            self.stdout.write("No cars found for URL validation.")
            return

        limit = options['limit'] or total_available
        limit = min(limit, total_available)

        offset_key = (
            f"url_validation_offset:"
            f"{options.get('platform') or 'all'}:"
            f"{options.get('brand') or 'all'}:"
            f"{options.get('model') or 'all'}"
        )
        offset = cache.get(offset_key, 0)
        if offset >= total_available:
            offset = 0

        queryset = list(base_queryset[offset:offset + limit])
        if len(queryset) < limit:
            remaining = limit - len(queryset)
            queryset.extend(list(base_queryset[:remaining]))

        next_offset = (offset + len(queryset)) % total_available
        cache.set(offset_key, next_offset, None)

        total = len(queryset)
        self.stdout.write(f"Validating {total} car URLs...")

        # Validate URLs concurrently
        deprecated_cars = []
        valid_cars = []
        error_cars = []

        workers = options['workers']
        timeout = options['timeout']
        delay = options['delay']

        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_to_car = {
                executor.submit(self._check_url, car.listing_url, timeout, delay): car
                for car in queryset
            }

            for i, future in enumerate(as_completed(future_to_car), 1):
                car = future_to_car[future]
                try:
                    status_code = future.result()

                    if status_code == 404:
                        deprecated_cars.append(car)
                        self.stdout.write(
                            self.style.WARNING(
                                f"[{i}/{total}] 404 - {car.brand.name} {car.model.name} ({car.id})"
                            )
                        )
                    elif status_code == 200:
                        valid_cars.append(car)
                        if i % 100 == 0:
                            self.stdout.write(f"[{i}/{total}] Checked...")
                    else:
                        error_cars.append((car, status_code))
                        self.stdout.write(
                            self.style.ERROR(
                                f"[{i}/{total}] Status {status_code} - {car.id}"
                            )
                        )

                except Exception as e:
                    error_cars.append((car, str(e)))
                    logger.error(f"Error checking car {car.id}: {e}")

        # Mark deprecated cars as unavailable
        if deprecated_cars:
            self.stdout.write(f"\nMarking {len(deprecated_cars)} cars as unavailable...")
            deprecated_ids = [car.id for car in deprecated_cars]
            Car.objects.filter(id__in=deprecated_ids).update(
                is_available=False,
            )

        # Print summary
        self.stdout.write(f"\n{'=' * 60}")
        self.stdout.write(self.style.SUCCESS(f"✓ Validation Complete"))
        self.stdout.write(f"{'=' * 60}")
        self.stdout.write(f"Total checked:      {total}")
        self.stdout.write(self.style.SUCCESS(f"Valid (200):        {len(valid_cars)}"))
        self.stdout.write(self.style.WARNING(f"Deprecated (404):   {len(deprecated_cars)}"))
        self.stdout.write(self.style.ERROR(f"Errors:             {len(error_cars)}"))

        if deprecated_cars:
            self.stdout.write(f"\n{len(deprecated_cars)} cars marked as unavailable.")

    def _check_url(self, url: str, timeout: int, delay: float) -> int:
        """
        Check if URL is accessible.
        For sooqcars: uses GET + content check (SPA returns 200 for dead listings).

        Returns:
            int: HTTP status code (404 if content indicates removed listing)
        """
        try:
            if delay and delay > 0:
                time.sleep(delay)
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }

            # SooqCars is a Next.js SPA - dead listings often return 200 with generic page content.
            if 'sooqcars.com' in url or 'sooq-cars.com' in url:
                response = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
                if response.status_code != 200:
                    return response.status_code

                content = response.text.lower()
                final_path = urlparse(response.url).path.lower() if response.url else ""

                # If the request no longer resolves to a specific car path, treat as unavailable.
                if '/ready/cars/' in url.lower() and '/ready/cars/' not in final_path:
                    return 404

                # Generic fallback content SooqCars returns for non-existing car pages.
                fallback_indicators = [
                    'find the perfect car at sooq cars',
                    'this listing has been removed',
                    'listing not available',
                    'car not found',
                    'ad has expired',
                    'no longer available',
                    'الصفحة غير موجودة',
                    'السيارة غير موجودة',
                    'السيارة غير متاحة',
                    'تمت إزالة الإعلان',
                ]

                if '/ready/cars/' in url.lower():
                    has_listing_h1 = '<h1' in content
                    has_fallback = any(indicator in content for indicator in fallback_indicators)

                    # On real listing pages we expect an H1 title; dead pages usually render generic content.
                    if not has_listing_h1 or has_fallback:
                        return 404

                return response.status_code

            # Other platforms: HEAD request is sufficient
            response = requests.head(url, headers=headers, timeout=timeout, allow_redirects=True)
            return response.status_code
        except requests.exceptions.Timeout:
            return -1  # Timeout
        except requests.exceptions.ConnectionError:
            return -2  # Connection error
        except Exception as e:
            logger.error(f"Error checking URL {url}: {e}")
            return -3  # Other error
