from django.core.management.base import BaseCommand
from apps.scrapers.models import RawCarData
from apps.cars.services.car_data_processor import CarDataProcessor


class Command(BaseCommand):
    help = 'Process pending raw car data that has not been processed yet'

    def add_arguments(self, parser):
        parser.add_argument(
            '--limit',
            type=int,
            default=50,
            help='Maximum number of records to process (default: 50)',
        )
        parser.add_argument(
            '--retry-failed',
            action='store_true',
            help='Retry processing of previously failed records',
        )
        parser.add_argument(
            '--platform',
            type=str,
            help='Process only records from specific platform',
        )

    def handle(self, *args, **options):
        limit = options['limit']
        retry_failed = options['retry_failed']
        platform_filter = options.get('platform')

        # Build queryset
        queryset = RawCarData.objects.filter(is_processed=False)

        if not retry_failed:
            queryset = queryset.filter(processing_attempts__lt=3)

        if platform_filter:
            queryset = queryset.filter(platform__name__icontains=platform_filter)

        # Get records ordered by recency and quality
        pending_records = queryset.order_by('-data_quality_score', '-created_at')[:limit]

        if not pending_records:
            self.stdout.write(
                self.style.SUCCESS("✓ No pending records to process")
            )
            return

        self.stdout.write(f"Processing {len(pending_records)} pending records...")

        # Process records
        processor = CarDataProcessor()
        successful = 0
        failed = 0

        for raw_data in pending_records:
            try:
                self.stdout.write(f"Processing {raw_data.platform.name} record {raw_data.external_id}...")

                car = processor.process_raw_data(raw_data)

                if car:
                    successful += 1
                    self.stdout.write(f"  ✓ Created car ID {car.id}: {car.title}")
                else:
                    failed += 1
                    self.stdout.write(f"  ✗ Failed to process record {raw_data.id}")

            except Exception as e:
                failed += 1
                self.stdout.write(
                    self.style.ERROR(f"  ✗ Error processing record {raw_data.id}: {e}")
                )

        # Results summary
        self.stdout.write(f"\n=== Processing Complete ===")
        self.stdout.write(f"Successful: {successful}")
        self.stdout.write(f"Failed: {failed}")
        self.stdout.write(f"Success rate: {successful / (successful + failed) * 100:.1f}%")