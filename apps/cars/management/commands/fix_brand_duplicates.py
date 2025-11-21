"""
Management command to merge duplicate brand names.

Usage:
    python manage.py fix_brand_duplicates [--dry-run]

Merges common brand duplicates:
- Mercedes, Mercedes Benz → Mercedes-Benz
- Land, Rover → Land Rover
- Any other brand variants
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count
from apps.cars.models import Brand, Car, CarModel


class Command(BaseCommand):
    help = 'Merge duplicate brand names in the database'

    BRAND_MERGES = {
        # Target name: [list of variants to merge]
        'Mercedes-Benz': ['mercedes', 'mercedes benz', 'mercedes-benz'],
        'Land Rover': ['land', 'rover', 'land rover'],
        'Range Rover': ['range rover', 'range-rover'],
    }

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be changed without making changes',
        )
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Show detailed merge information',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        verbose = options['verbose']

        if dry_run:
            self.stdout.write(self.style.WARNING('🔍 DRY RUN - No changes will be made\n'))

        total_merged = 0
        total_cars_updated = 0

        for target_name, variants in self.BRAND_MERGES.items():
            result = self._merge_brand_variants(target_name, variants, dry_run, verbose)
            total_merged += result['brands_merged']
            total_cars_updated += result['cars_updated']

        self.stdout.write(self.style.SUCCESS(
            f'\n✅ Complete! Merged {total_merged} brands, updated {total_cars_updated} cars'
        ))

    def _merge_brand_variants(self, target_name, variants, dry_run, verbose):
        """Merge all variant brands into the target brand"""

        # Find all matching brands (case-insensitive)
        matching_brands = Brand.objects.filter(
            name__iregex=r'^(' + '|'.join(variants) + ')$'
        )

        if matching_brands.count() == 0:
            return {'brands_merged': 0, 'cars_updated': 0}

        # Try to use existing target brand, create if needed
        try:
            target_brand = matching_brands.get(name__iexact=target_name)
            self.stdout.write(f'\n📍 Target: {target_brand.name} (ID: {target_brand.id})')
        except Brand.DoesNotExist:
            if dry_run:
                self.stdout.write(f'\n📍 Would create: {target_name}')
                target_brand = None
            else:
                target_brand = matching_brands.first()
                target_brand.name = target_name
                target_brand.save()
                self.stdout.write(f'\n📍 Renamed to: {target_name} (ID: {target_brand.id})')

        # Get brands to merge
        source_brands = matching_brands.exclude(id=target_brand.id if target_brand else None)

        if source_brands.count() == 0:
            self.stdout.write(f'   ✓ No duplicates found')
            return {'brands_merged': 0, 'cars_updated': 0}

        brands_merged = 0
        cars_updated = 0

        # Merge each source brand
        for source_brand in source_brands:
            car_count = source_brand.cars.count()
            model_count = source_brand.models.count()

            self.stdout.write(
                f'   • {source_brand.name} (ID: {source_brand.id}): '
                f'{car_count} cars, {model_count} models'
            )

            if dry_run:
                cars_updated += car_count
                continue

            with transaction.atomic():
                # Handle duplicate models
                for source_model in source_brand.models.all():
                    try:
                        # Check if model already exists in target
                        target_model = target_brand.models.get(name__iexact=source_model.name)

                        # Move cars to target model
                        moved = source_model.cars.update(model=target_model, brand=target_brand)
                        if verbose:
                            self.stdout.write(
                                f'     → Merged model "{source_model.name}": {moved} cars'
                            )

                        # Delete duplicate model
                        source_model.delete()

                    except CarModel.DoesNotExist:
                        # Model doesn't exist in target, just move it
                        source_model.brand = target_brand
                        source_model.save()
                        if verbose:
                            self.stdout.write(f'     → Moved model "{source_model.name}"')

                # Move remaining cars (those without models)
                source_brand.cars.update(brand=target_brand)

                # Delete source brand
                source_brand.delete()

                brands_merged += 1
                cars_updated += car_count

        return {'brands_merged': brands_merged, 'cars_updated': cars_updated}
