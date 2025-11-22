"""
Fix ALL data issues in one command:
1. Merge Mercedes variants → Mercedes-Benz
2. Merge Land Rover variants → Land Rover
3. Add logos to major brands
4. Infer body types from model names
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from apps.cars.models import Brand, Car, BodyType, CarModel


BRAND_LOGOS = {
    'toyota': 'https://www.carlogos.org/car-logos/toyota-logo-2019-3700x1200.png',
    'honda': 'https://www.carlogos.org/car-logos/honda-logo-2000-full-1920x1080.png',
    'nissan': 'https://www.carlogos.org/car-logos/nissan-logo-2020-black.png',
    'ford': 'https://www.carlogos.org/car-logos/ford-logo-2017-1500x1101.png',
    'chevrolet': 'https://www.carlogos.org/car-logos/chevrolet-logo-2013-2560x1440.png',
    'bmw': 'https://www.carlogos.org/car-logos/bmw-logo-2020-grey.png',
    'mercedes-benz': 'https://www.carlogos.org/car-logos/mercedes-benz-logo-2011-1920x1080.png',
    'audi': 'https://www.carlogos.org/car-logos/audi-logo-2016-1920x1080.png',
    'volkswagen': 'https://www.carlogos.org/car-logos/volkswagen-logo-2019-1500x1500.png',
    'hyundai': 'https://www.carlogos.org/car-logos/hyundai-logo-2011-1920x1080.png',
    'kia': 'https://www.carlogos.org/car-logos/kia-logo-2021-2560x1440.png',
    'lexus': 'https://www.carlogos.org/car-logos/lexus-logo-1988-1920x1080.png',
    'mazda': 'https://www.carlogos.org/car-logos/mazda-logo-2018-1920x1080.png',
    'subaru': 'https://www.carlogos.org/car-logos/subaru-logo-2019-1920x1080.png',
    'mitsubishi': 'https://www.carlogos.org/car-logos/mitsubishi-logo-2000-2560x1440.png',
    'jeep': 'https://www.carlogos.org/car-logos/jeep-logo-1993-1920x1080.png',
    'land rover': 'https://www.carlogos.org/car-logos/land-rover-logo-2011-1920x1080.png',
    'porsche': 'https://www.carlogos.org/car-logos/porsche-logo-2100x1100.png',
    'ferrari': 'https://www.carlogos.org/car-logos/ferrari-logo-750x1100.png',
    'lamborghini': 'https://www.carlogos.org/car-logos/lamborghini-logo-1000x1100.png',
    'bentley': 'https://www.carlogos.org/car-logos/bentley-logo-1920x1080.png',
    'rolls-royce': 'https://www.carlogos.org/car-logos/rolls-royce-logo-2020-1920x1080.png',
    'maserati': 'https://www.carlogos.org/car-logos/maserati-logo-1920x1080.png',
    'jaguar': 'https://www.carlogos.org/car-logos/jaguar-logo-2012-1920x1080.png',
    'volvo': 'https://www.carlogos.org/car-logos/volvo-logo-2014-1920x1080.png',
    'peugeot': 'https://www.carlogos.org/car-logos/peugeot-logo-2010-1920x1080.png',
    'renault': 'https://www.carlogos.org/car-logos/renault-logo-2021-1920x1080.png',
    'fiat': 'https://www.carlogos.org/car-logos/fiat-logo-2006-1920x1080.png',
    'alfa romeo': 'https://www.carlogos.org/car-logos/alfa-romeo-logo-2015-1920x1080.png',
    'dodge': 'https://www.carlogos.org/car-logos/dodge-logo-2011-1920x1080.png',
    'chrysler': 'https://www.carlogos.org/car-logos/chrysler-logo-2010-1920x1080.png',
    'cadillac': 'https://www.carlogos.org/car-logos/cadillac-logo-2014-1920x1080.png',
    'buick': 'https://www.carlogos.org/car-logos/buick-logo-2002-1920x1080.png',
    'gmc': 'https://www.carlogos.org/car-logos/gmc-logo-1920x1080.png',
    'lincoln': 'https://www.carlogos.org/car-logos/lincoln-logo-2019-1920x1080.png',
    'infiniti': 'https://www.carlogos.org/car-logos/infiniti-logo-1989-2560x1440.png',
    'acura': 'https://www.carlogos.org/car-logos/acura-logo-1990-1920x1080.png',
    'genesis': 'https://www.carlogos.org/car-logos/genesis-logo-2015-1920x1080.png',
    'tesla': 'https://www.carlogos.org/car-logos/tesla-logo-2003-2500x2500.png',
    'mini': 'https://www.carlogos.org/car-logos/mini-logo-2001-1920x1080.png',
    'suzuki': 'https://www.carlogos.org/car-logos/suzuki-logo-1920x1080.png',
    'isuzu': 'https://www.carlogos.org/car-logos/isuzu-logo-1991-3840x2160.png',
    'daihatsu': 'https://www.carlogos.org/car-logos/daihatsu-logo-1998-1920x1080.png',
    'skoda': 'https://www.carlogos.org/car-logos/skoda-logo-2016-1920x1080.png',
    'seat': 'https://www.carlogos.org/car-logos/seat-logo-2012-1920x1080.png',
    'citroen': 'https://www.carlogos.org/car-logos/citroen-logo-2016-1920x1080.png',
    'opel': 'https://www.carlogos.org/car-logos/opel-logo-2017-1920x1080.png',
    'changan': 'https://www.carlogos.org/car-logos/changan-logo-2020-1920x1080.png',
    'geely': 'https://www.carlogos.org/car-logos/geely-logo-2019-1920x1080.png',
    'byd': 'https://www.carlogos.org/car-logos/byd-logo-2007-1920x1080.png',
    'haval': 'https://www.carlogos.org/car-logos/haval-logo-2013-1920x1080.png',
    'chery': 'https://www.carlogos.org/car-logos/chery-logo-2013-1920x1080.png',
    'mg': 'https://www.carlogos.org/car-logos/mg-logo-2010-1920x1080.png',
    'ram': 'https://www.carlogos.org/car-logos/ram-logo-2009-1920x1080.png',
}

MODEL_TO_BODY_TYPE = {
    'camry': 'sedan',
    'corolla': 'sedan',
    'accord': 'sedan',
    'civic': 'sedan',
    'altima': 'sedan',
    'sentra': 'sedan',
    'maxima': 'sedan',
    'sonata': 'sedan',
    'elantra': 'sedan',
    'optima': 'sedan',
    'charger': 'sedan',
    '3 series': 'sedan',
    '5 series': 'sedan',
    'e-class': 'sedan',
    'c-class': 'sedan',
    's-class': 'sedan',
    'a4': 'sedan',
    'a6': 'sedan',
    'passat': 'sedan',
    'jetta': 'sedan',
    'fusion': 'sedan',
    'malibu': 'sedan',
    'impala': 'sedan',
    'cruze': 'sedan',
    '300': 'sedan',
    'avalon': 'sedan',
    'legacy': 'sedan',
    'mazda6': 'sedan',
    'mazda3': 'sedan',
    'lancer': 'sedan',
    'rav4': 'suv',
    'cr-v': 'suv',
    'crv': 'suv',
    'highlander': 'suv',
    'pilot': 'suv',
    'rogue': 'suv',
    'pathfinder': 'suv',
    'murano': 'suv',
    'tucson': 'suv',
    'santa fe': 'suv',
    'sportage': 'suv',
    'sorento': 'suv',
    'cherokee': 'suv',
    'grand cherokee': 'suv',
    'wrangler': 'suv',
    'x5': 'suv',
    'x3': 'suv',
    'x1': 'suv',
    'q5': 'suv',
    'q7': 'suv',
    'gle': 'suv',
    'glc': 'suv',
    'gls': 'suv',
    'explorer': 'suv',
    'escape': 'suv',
    'expedition': 'suv',
    'tahoe': 'suv',
    'suburban': 'suv',
    'equinox': 'suv',
    'traverse': 'suv',
    'escalade': 'suv',
    'range rover': 'suv',
    'discovery': 'suv',
    'defender': 'suv',
    'cayenne': 'suv',
    'macan': 'suv',
    'urus': 'suv',
    'cullinan': 'suv',
    'bentayga': 'suv',
    'levante': 'suv',
    'f-pace': 'suv',
    'xc90': 'suv',
    'xc60': 'suv',
    'outback': 'suv',
    'forester': 'suv',
    'cx-5': 'suv',
    'cx-9': 'suv',
    'outlander': 'suv',
    'pajero': 'suv',
    'land cruiser': 'suv',
    'prado': 'suv',
    '4runner': 'suv',
    'sequoia': 'suv',
    'patrol': 'suv',
    'armada': 'suv',
    'durango': 'suv',
    'challenger': 'coupe',
    'camaro': 'coupe',
    'mustang': 'coupe',
    '911': 'coupe',
    'corvette': 'coupe',
    '370z': 'coupe',
    '350z': 'coupe',
    'gt-r': 'coupe',
    'm4': 'coupe',
    'm2': 'coupe',
    'tt': 'coupe',
    'f150': 'pickup',
    'f-150': 'pickup',
    'silverado': 'pickup',
    'ram 1500': 'pickup',
    'tundra': 'pickup',
    'tacoma': 'pickup',
    'frontier': 'pickup',
    'titan': 'pickup',
    'ranger': 'pickup',
    'colorado': 'pickup',
    'canyon': 'pickup',
    'sierra': 'pickup',
    'hilux': 'pickup',
    'navara': 'pickup',
    'dmax': 'pickup',
    'd-max': 'pickup',
    'golf': 'hatchback',
    'polo': 'hatchback',
    'yaris': 'hatchback',
    'fit': 'hatchback',
    'jazz': 'hatchback',
    'fiesta': 'hatchback',
    'focus': 'hatchback',
    'i30': 'hatchback',
    'ceed': 'hatchback',
    'swift': 'hatchback',
    'rio': 'hatchback',
    'accent': 'hatchback',
    'versa': 'hatchback',
    'sirion': 'hatchback',
    'convertible': 'convertible',
    'cabriolet': 'convertible',
    'roadster': 'convertible',
    'spider': 'convertible',
    'spyder': 'convertible',
    'boxster': 'convertible',
    'z4': 'convertible',
    'slk': 'convertible',
    'slc': 'convertible',
    'sl': 'convertible',
    'van': 'bus - van',
    'transit': 'bus - van',
    'sprinter': 'bus - van',
    'hiace': 'bus - van',
    'caravan': 'bus - van',
    'previa': 'bus - van',
    'sienna': 'bus - van',
    'odyssey': 'bus - van',
}


class Command(BaseCommand):
    help = 'Fix ALL data issues: brands, logos, body types'

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write('=' * 60)
        self.stdout.write('FIXING ALL DATA ISSUES')
        self.stdout.write('=' * 60)

        self.fix_mercedes()
        self.fix_land_rover()
        self.fix_logos()
        self.fix_body_types()

        self.stdout.write(self.style.SUCCESS('\nALL FIXES COMPLETE!'))

    def fix_mercedes(self):
        self.stdout.write('\n--- Fixing Mercedes ---')

        target_name = 'Mercedes-Benz'
        variants = ['mercedes', 'mercedes benz', 'mercedes-benz']

        # Find existing target brand or pick one to keep
        target = Brand.objects.filter(name__iexact=target_name).first()
        if not target:
            target = Brand.objects.filter(name__iexact='mercedes-benz').first()
        if not target:
            target = Brand.objects.filter(name__icontains='mercedes').first()

        if not target:
            self.stdout.write('  No Mercedes brand found')
            return

        # Update target name if needed
        if target.name != target_name:
            target.name = target_name
            target.slug = 'mercedes-benz'
            target.save()

        total_moved = 0
        for variant in variants:
            try:
                old_brands = Brand.objects.filter(name__iexact=variant).exclude(id=target.id)
                for old_brand in old_brands:
                    count = Car.objects.filter(brand=old_brand).update(brand=target)
                    CarModel.objects.filter(brand=old_brand).update(brand=target)
                    total_moved += count
                    self.stdout.write(f'  Moved {count} cars from "{old_brand.name}" to "{target_name}"')
                    old_brand.delete()
            except Exception as e:
                self.stdout.write(f'  Error with {variant}: {e}')

        self.stdout.write(self.style.SUCCESS(f'  Total Mercedes cars consolidated: {total_moved}'))

    def fix_land_rover(self):
        self.stdout.write('\n--- Fixing Land Rover ---')

        target_name = 'Land Rover'
        variants = ['land rover', 'land-rover', 'land', 'rover']

        # Find existing target brand or pick one to keep
        target = Brand.objects.filter(name__iexact=target_name).first()
        if not target:
            target = Brand.objects.filter(name__iexact='land rover').first()
        if not target:
            target = Brand.objects.filter(name__icontains='land').first()

        if not target:
            self.stdout.write('  No Land Rover brand found')
            return

        # Update target name if needed
        if target.name != target_name:
            target.name = target_name
            target.slug = 'land-rover'
            target.save()

        total_moved = 0
        for variant in variants:
            try:
                old_brands = Brand.objects.filter(name__iexact=variant).exclude(id=target.id)
                for old_brand in old_brands:
                    count = Car.objects.filter(brand=old_brand).update(brand=target)
                    CarModel.objects.filter(brand=old_brand).update(brand=target)
                    total_moved += count
                    self.stdout.write(f'  Moved {count} cars from "{old_brand.name}" to "{target_name}"')
                    old_brand.delete()
            except Exception as e:
                self.stdout.write(f'  Error with {variant}: {e}')

        self.stdout.write(self.style.SUCCESS(f'  Total Land Rover cars consolidated: {total_moved}'))

    def fix_logos(self):
        self.stdout.write('\n--- Fixing Logos ---')

        updated = 0
        for brand in Brand.objects.all():
            brand_key = brand.name.lower().strip()
            if brand_key in BRAND_LOGOS:
                brand.logo_url = BRAND_LOGOS[brand_key]
                brand.save()
                updated += 1
                self.stdout.write(f'  Added logo for {brand.name}')

        self.stdout.write(self.style.SUCCESS(f'  Total logos added: {updated}'))

    def fix_body_types(self):
        self.stdout.write('\n--- Fixing Body Types ---')

        try:
            other_bt = BodyType.objects.get(name__iexact='other')
        except BodyType.DoesNotExist:
            other_bt = None

        try:
            unknown_bt = BodyType.objects.get(name__iexact='unknown')
        except BodyType.DoesNotExist:
            unknown_bt = None

        if not other_bt and not unknown_bt:
            self.stdout.write('  No "other" or "unknown" body types found')
            return

        bad_body_types = []
        if other_bt:
            bad_body_types.append(other_bt)
        if unknown_bt:
            bad_body_types.append(unknown_bt)

        cars_to_fix = Car.objects.filter(body_type__in=bad_body_types)
        self.stdout.write(f'  Found {cars_to_fix.count()} cars with bad body types')

        fixed = 0
        for car in cars_to_fix:
            model_name = ''
            if car.model:
                model_name = car.model.name.lower() if hasattr(car.model, 'name') else str(car.model).lower()

            title = car.title.lower() if car.title else ''

            new_body_type = None
            for model_pattern, body_type_name in MODEL_TO_BODY_TYPE.items():
                if model_pattern in model_name or model_pattern in title:
                    try:
                        new_body_type = BodyType.objects.get(name__iexact=body_type_name)
                        break
                    except BodyType.DoesNotExist:
                        pass

            if new_body_type:
                car.body_type = new_body_type
                car.save()
                fixed += 1

        self.stdout.write(self.style.SUCCESS(f'  Fixed body type for {fixed} cars'))
