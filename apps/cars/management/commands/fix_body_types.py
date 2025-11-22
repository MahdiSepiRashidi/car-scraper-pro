"""
Management command to fix body types for cars based on known model-to-body-type mapping.
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q

from apps.cars.models import BodyType, Car


class Command(BaseCommand):
    help = 'Fix body types for cars based on known model mappings'

    # Known model to body type mappings
    MODEL_BODY_TYPE_MAP = {
        # Sedans
        'sedan': [
            'camry', 'corolla', 'altima', 'sentra', 'maxima', 'accord', 'civic',
            'elantra', 'sonata', 'optima', 'mazda 3', 'mazda 6', 'c-class', 'e-class',
            's-class', 'a4', 'a6', 'a8', '3 series', '5 series', '7 series', 'is',
            'es', 'gs', 'ls', 'passat', 'jetta', 'avalon', 'yaris', 'fusion',
            'charger', '300', 'taurus', 'impala', 'malibu', 'cruze', 'legacy',
            'impreza', 'lancer', 'galant', 'accent', 'rio', 'forte', 'cerato',
        ],
        # SUVs
        'suv': [
            'land cruiser', 'prado', 'rav4', '4runner', 'sequoia', 'highlander',
            'fortuner', 'cr-v', 'hr-v', 'pilot', 'passport', 'pathfinder', 'murano',
            'rogue', 'armada', 'patrol', 'x-trail', 'tucson', 'santa fe', 'palisade',
            'kona', 'venue', 'sportage', 'sorento', 'telluride', 'seltos', 'cx-5',
            'cx-9', 'cx-30', 'x1', 'x3', 'x5', 'x7', 'q3', 'q5', 'q7', 'q8',
            'glc', 'gle', 'gls', 'g-class', 'gx', 'lx', 'rx', 'nx', 'ux',
            'range rover', 'discovery', 'defender', 'evoque', 'velar',
            'grand cherokee', 'wrangler', 'cherokee', 'compass', 'renegade',
            'explorer', 'expedition', 'bronco', 'escape', 'edge', 'tahoe',
            'suburban', 'blazer', 'traverse', 'equinox', 'trailblazer', 'yukon',
            'escalade', 'xt4', 'xt5', 'xt6', 'tiguan', 'touareg', 'atlas',
            'outlander', 'pajero', 'montero', 'eclipse cross', 'asx',
            'qashqai', 'juke', 'kicks', 'terra', 'forester', 'outback',
            'ascent', 'crosstrek', 'rav 4', 'land rover', 'fj cruiser',
            'id.4', 'model x', 'model y', 'ioniq 5', 'ev6', 'mach-e',
        ],
        # Pickup trucks
        'pickup': [
            'hilux', 'tacoma', 'tundra', 'titan', 'frontier', 'navara', 'd-max',
            'ranger', 'f-150', 'f-250', 'f-350', 'silverado', 'colorado', 'sierra',
            'canyon', 'ram 1500', 'ram 2500', 'ram 3500', 'ridgeline', 'bt-50',
            'triton', 'l200', 'amarok', 'maverick', 'gladiator', 'cyber truck',
        ],
        # Hatchbacks
        'hatchback': [
            'golf', 'polo', 'fit', 'jazz', 'yaris', 'corolla hatchback', 'mazda 2',
            'focus', 'fiesta', 'i20', 'i30', 'veloster', 'rio', 'soul', 'leaf',
            'e-golf', 'id.3', 'mini', 'cooper', 'swift', 'baleno', 'fabia',
            'clio', 'megane', '208', '308', 'a1', 'a3', '1 series',
        ],
        # Coupes
        'coupe': [
            'mustang', 'camaro', 'challenger', 'corvette', '911', 'cayman',
            'boxster', 'tt', 'r8', 'lc', 'rc', '2 series', '4 series', '8 series',
            'm2', 'm4', 'm8', 'c-class coupe', 'e-class coupe', 'amg gt',
            'wrx', 'brz', '86', 'supra', 'z', '370z', '350z', 'genesis coupe',
        ],
        # Vans/Minivans
        'van': [
            'hiace', 'urvan', 'transit', 'sprinter', 'carnival', 'sedona',
            'odyssey', 'sienna', 'pacifica', 'grand caravan', 'voyager',
            'previa', 'alphard', 'vellfire', 'elgrand', 'staria', 'transporter',
            'caravelle', 'multivan', 'innova', 'granvia',
        ],
        # Convertibles
        'convertible': [
            'mustang convertible', 'camaro convertible', 'boxster', '911 cabriolet',
            'z4', 'slc', 'sl', 'c-class cabriolet', 'e-class cabriolet', 'tt roadster',
            'mx-5', 'miata', '124 spider', 'f-type',
        ],
        # Wagons/Estate
        'wagon': [
            'outback', 'v60', 'v90', 'e-class estate', 'c-class estate', 'a4 avant',
            'a6 avant', '3 series touring', '5 series touring', 'passat variant',
        ],
    }

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be changed without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']

        self.stdout.write("Starting body type fix...")

        # Get or create body types
        body_types = {}
        for bt_name in self.MODEL_BODY_TYPE_MAP.keys():
            body_type, _ = BodyType.objects.get_or_create(name=bt_name)
            body_types[bt_name] = body_type

        total_updated = 0

        for body_type_name, model_patterns in self.MODEL_BODY_TYPE_MAP.items():
            body_type = body_types[body_type_name]

            # Build Q filter for model patterns
            model_filter = Q()
            for pattern in model_patterns:
                model_filter |= Q(model__name__icontains=pattern)

            # Find cars with wrong body type
            cars_to_update = Car.objects.filter(
                model_filter,
                is_available=True,
                is_deleted=False
            ).filter(
                Q(body_type__isnull=True) |
                Q(body_type__name='unknown') |
                Q(body_type__name='other')
            ).exclude(
                body_type=body_type
            )

            count = cars_to_update.count()

            if count > 0:
                self.stdout.write(f"  {body_type_name}: {count} cars to update")

                if not dry_run:
                    with transaction.atomic():
                        updated = cars_to_update.update(body_type=body_type)
                        total_updated += updated
                else:
                    # Show sample
                    sample = cars_to_update[:5]
                    for car in sample:
                        self.stdout.write(
                            f"    - {car.brand.name} {car.model.name} "
                            f"(current: {car.body_type.name if car.body_type else 'NULL'})"
                        )
                    total_updated += count

        if dry_run:
            self.stdout.write(self.style.WARNING(f"\nDRY RUN: Would update {total_updated} cars"))
        else:
            self.stdout.write(self.style.SUCCESS(f"\nUpdated {total_updated} cars"))

        # Show final stats
        self.stdout.write("\nCurrent body type distribution:")
        from django.db.models import Count
        stats = Car.objects.filter(
            is_available=True, is_deleted=False
        ).values('body_type__name').annotate(
            count=Count('id')
        ).order_by('-count')

        for stat in stats:
            bt_name = stat['body_type__name'] or 'NULL'
            self.stdout.write(f"  {bt_name}: {stat['count']}")
