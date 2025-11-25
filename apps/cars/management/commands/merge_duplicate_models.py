from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count
from collections import defaultdict

from apps.cars.models import Car, CarModel


class Command(BaseCommand):
    help = 'Merges duplicate CarModel entries (case variations, brand prefix variations)'

    def handle(self, *args, **options):
        self.stdout.write("Starting duplicate model merge...")

        duplicates_fixed = 0
        cars_moved = 0

        with transaction.atomic():
            # Group models by (brand_id, normalized_name)
            brand_models = defaultdict(list)

            for m in CarModel.objects.select_related('brand').all():
                # Normalize: lowercase, strip brand prefix
                name_lower = m.name.lower().strip()
                if m.brand:
                    brand_prefix = m.brand.name.lower()
                    if name_lower.startswith(brand_prefix):
                        name_lower = name_lower[len(brand_prefix):].strip()
                        name_lower = name_lower.lstrip('-_').strip()

                key = (m.brand_id, name_lower)
                brand_models[key].append(m)

            # Find and merge duplicates
            for (brand_id, name_lower), models in brand_models.items():
                if len(models) > 1:
                    # Keep the one with most cars as canonical
                    models_with_counts = [
                        (m, Car.objects.filter(model=m).count())
                        for m in models
                    ]
                    models_with_counts.sort(key=lambda x: -x[1])

                    canonical = models_with_counts[0][0]

                    for duplicate, count in models_with_counts[1:]:
                        if count > 0:
                            moved = Car.objects.filter(model=duplicate).update(model=canonical)
                            cars_moved += moved
                            self.stdout.write(
                                f"  Merged '{duplicate.name}' ({count} cars) into '{canonical.name}'"
                            )
                        duplicate.delete()
                        duplicates_fixed += 1

        self.stdout.write(self.style.SUCCESS(
            f"Done! Fixed {duplicates_fixed} duplicates, moved {cars_moved} cars"
        ))
