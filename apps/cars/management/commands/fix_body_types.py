from django.core.management.base import BaseCommand
from django.db.models import Q
from apps.cars.models import Car, BodyType, CarModel

class Command(BaseCommand):
    help = 'Fixes misclassified body types (NULL or Other) by inferring from model names'

    MODEL_BODY_MAP = {
        # TOYOTA
        'camry': 'Sedan',
        'corolla': 'Sedan',
        'yaris': 'Sedan',
        'avalon': 'Sedan',
        'aurion': 'Sedan',
        'land cruiser': 'SUV',
        'landcruiser': 'SUV',
        'land': 'SUV',
        'cruiser': 'SUV',
        'prado': 'SUV',
        'rav4': 'SUV',
        'rav 4': 'SUV',
        'fortuner': 'SUV',
        'highlander': 'SUV',
        'rush': 'SUV',
        'fj cruiser': 'SUV',
        'fj': 'SUV',
        'sequoia': 'SUV',
        '4runner': 'SUV',
        'hilux': 'Pickup',
        'tundra': 'Pickup',
        'tacoma': 'Pickup',
        'sienna': 'Van',
        'hiace': 'Van',
        'previa': 'Van',
        'supra': 'Coupe',
        '86': 'Coupe',
        'gt86': 'Coupe',

        # NISSAN
        'altima': 'Sedan',
        'maxima': 'Sedan',
        'sunny': 'Sedan',
        'sentra': 'Sedan',
        'versa': 'Sedan',
        'tiida': 'Hatchback',
        'micra': 'Hatchback',
        'patrol': 'SUV',
        'safari': 'SUV',
        'pathfinder': 'SUV',
        'x-terra': 'SUV',
        'xterra': 'SUV',
        'xtrail': 'SUV',
        'x-trail': 'SUV',
        'kicks': 'SUV',
        'juke': 'SUV',
        'armada': 'SUV',
        'murano': 'SUV',
        'rogue': 'SUV',
        'qashqai': 'SUV',
        'navara': 'Pickup',
        'titan': 'Pickup',
        'frontier': 'Pickup',
        '370z': 'Coupe',
        '350z': 'Coupe',
        'gt-r': 'Coupe',
        'gtr': 'Coupe',
        'z': 'Coupe',

        # LEXUS
        'es': 'Sedan',
        'es-series': 'Sedan',
        'ls': 'Sedan',
        'ls-series': 'Sedan',
        'is': 'Sedan',
        'is-series': 'Sedan',
        'gs': 'Sedan',
        'gs-series': 'Sedan',
        'lx': 'SUV',
        'gx': 'SUV',
        'rx': 'SUV',
        'nx': 'SUV',
        'ux': 'SUV',
        'rc': 'Coupe',
        'lc': 'Coupe',

        # HYUNDAI
        'elantra': 'Sedan',
        'sonata': 'Sedan',
        'accent': 'Sedan',
        'azera': 'Sedan',
        'i10': 'Hatchback',
        'i20': 'Hatchback',
        'i30': 'Hatchback',
        'tucson': 'SUV',
        'santa fe': 'SUV',
        'santafe': 'SUV',
        'creta': 'SUV',
        'kona': 'SUV',
        'palisade': 'SUV',
        'venue': 'SUV',
        'veloster': 'Hatchback',
        'h1': 'Van',
        'staria': 'Van',

        # KIA
        'optima': 'Sedan',
        'k5': 'Sedan',
        'cerato': 'Sedan',
        'forte': 'Sedan',
        'rio': 'Sedan',
        'cadenza': 'Sedan',
        'k8': 'Sedan',
        'k9': 'Sedan',
        'sportage': 'SUV',
        'sorento': 'SUV',
        'seltos': 'SUV',
        'mohave': 'SUV',
        'telluride': 'SUV',
        'soul': 'SUV',
        'niro': 'SUV',
        'carnival': 'Van',
        'stinger': 'Coupe',

        # HONDA
        'accord': 'Sedan',
        'civic': 'Sedan',
        'city': 'Sedan',
        'cr-v': 'SUV',
        'crv': 'SUV',
        'pilot': 'SUV',
        'hr-v': 'SUV',
        'hrv': 'SUV',
        'br-v': 'SUV',
        'passport': 'SUV',
        'odyssey': 'Van',

        # MERCEDES
        'c-class': 'Sedan',
        'c class': 'Sedan',
        'c 300': 'Sedan',
        'c300': 'Sedan',
        'c 200': 'Sedan',
        'c200': 'Sedan',
        'c 180': 'Sedan',
        'e-class': 'Sedan',
        'e class': 'Sedan',
        'e 350': 'Sedan',
        'e350': 'Sedan',
        'e 300': 'Sedan',
        'e300': 'Sedan',
        's-class': 'Sedan',
        's class': 'Sedan',
        's500': 'Sedan',
        's 500': 'Sedan',
        'a-class': 'Hatchback',
        'a class': 'Hatchback',
        'a 200': 'Hatchback',
        'g-class': 'SUV',
        'g class': 'SUV',
        'g500': 'SUV',
        'g63': 'SUV',
        'gle': 'SUV',
        'glc': 'SUV',
        'gls': 'SUV',
        'gla': 'SUV',
        'glb': 'SUV',
        'ml': 'SUV',
        'amg gt': 'Coupe',
        'cls': 'Coupe',

        # BMW
        '3-series': 'Sedan',
        '3 series': 'Sedan',
        '320': 'Sedan',
        '325': 'Sedan',
        '328': 'Sedan',
        '330': 'Sedan',
        '335': 'Sedan',
        '340': 'Sedan',
        '5-series': 'Sedan',
        '5 series': 'Sedan',
        '520': 'Sedan',
        '523': 'Sedan',
        '525': 'Sedan',
        '528': 'Sedan',
        '530': 'Sedan',
        '535': 'Sedan',
        '540': 'Sedan',
        '7-series': 'Sedan',
        '7 series': 'Sedan',
        '730': 'Sedan',
        '740': 'Sedan',
        '750': 'Sedan',
        '760': 'Sedan',
        'x1': 'SUV',
        'x2': 'SUV',
        'x3': 'SUV',
        'x4': 'SUV',
        'x5': 'SUV',
        'x6': 'SUV',
        'x7': 'SUV',
        'z4': 'Coupe',
        'm3': 'Sedan',
        'm4': 'Coupe',
        'm5': 'Sedan',

        # JEEP
        'wrangler': 'SUV',
        'grand cherokee': 'SUV',
        'grand': 'SUV',
        'cherokee': 'SUV',
        'compass': 'SUV',
        'renegade': 'SUV',
        'gladiator': 'Pickup',

        # FORD
        'mustang': 'Coupe',
        'explorer': 'SUV',
        'expedition': 'SUV',
        'edge': 'SUV',
        'escape': 'SUV',
        'bronco': 'SUV',
        'ecosport': 'SUV',
        'f-150': 'Pickup',
        'f150': 'Pickup',
        'f 150': 'Pickup',
        'raptor': 'Pickup',
        'ranger': 'Pickup',
        'taurus': 'Sedan',
        'fusion': 'Sedan',
        'focus': 'Sedan',

        # CHEVROLET
        'tahoe': 'SUV',
        'suburban': 'SUV',
        'traverse': 'SUV',
        'trailblazer': 'SUV',
        'blazer': 'SUV',
        'equinox': 'SUV',
        'captiva': 'SUV',
        'silverado': 'Pickup',
        'colorado': 'Pickup',
        'camaro': 'Coupe',
        'corvette': 'Coupe',
        'malibu': 'Sedan',
        'impala': 'Sedan',
        'cruze': 'Sedan',
        'caprice': 'Sedan',
        'aveo': 'Sedan',
        'spark': 'Hatchback',

        # GMC
        'sierra': 'Pickup',
        'yukon': 'SUV',
        'acadia': 'SUV',
        'terrain': 'SUV',
        'canyon': 'Pickup',

        # MITSUBISHI
        'pajero': 'SUV',
        'montero': 'SUV',
        'outlander': 'SUV',
        'eclipse cross': 'SUV',
        'asx': 'SUV',
        'l200': 'Pickup',
        'triton': 'Pickup',
        'lancer': 'Sedan',
        'attrage': 'Sedan',
        'mirage': 'Hatchback',

        # MAZDA
        'mazda6': 'Sedan',
        'mazda 6': 'Sedan',
        '6': 'Sedan',
        'mazda3': 'Sedan',
        'mazda 3': 'Sedan',
        'mazda2': 'Sedan',
        'mazda 2': 'Sedan',
        'cx-5': 'SUV',
        'cx5': 'SUV',
        'cx-9': 'SUV',
        'cx9': 'SUV',
        'cx-3': 'SUV',
        'cx3': 'SUV',
        'cx-30': 'SUV',
        'cx-50': 'SUV',
        'bt-50': 'Pickup',
        'mx-5': 'Convertible',
        'miata': 'Convertible',

        # DODGE
        'charger': 'Sedan',
        'challenger': 'Coupe',
        'durango': 'SUV',
        'ram': 'Pickup',
        '300': 'Sedan',

        # CHRYSLER
        '300': 'Sedan',
        'pacifica': 'Van',

        # INFINITI
        'q50': 'Sedan',
        'q60': 'Coupe',
        'q70': 'Sedan',
        'qx50': 'SUV',
        'qx55': 'SUV',
        'qx60': 'SUV',
        'qx70': 'SUV',
        'qx80': 'SUV',
        'fx': 'SUV',

        # AUDI
        'a3': 'Sedan',
        'a4': 'Sedan',
        'a5': 'Coupe',
        'a6': 'Sedan',
        'a7': 'Sedan',
        'a8': 'Sedan',
        'q3': 'SUV',
        'q5': 'SUV',
        'q7': 'SUV',
        'q8': 'SUV',
        'e-tron': 'SUV',
        'rs': 'Sedan',
        'tt': 'Coupe',
        'r8': 'Coupe',

        # VOLKSWAGEN
        'passat': 'Sedan',
        'jetta': 'Sedan',
        'golf': 'Hatchback',
        'tiguan': 'SUV',
        'touareg': 'SUV',
        'atlas': 'SUV',
        'arteon': 'Sedan',
        'id.4': 'SUV',
        'beetle': 'Coupe',

        # PORSCHE
        'cayenne': 'SUV',
        'macan': 'SUV',
        'panamera': 'Sedan',
        '911': 'Coupe',
        'carrera': 'Coupe',
        'cayman': 'Coupe',
        'boxster': 'Convertible',
        'taycan': 'Sedan',

        # LAND ROVER / RANGE ROVER
        'range rover': 'SUV',
        'defender': 'SUV',
        'discovery': 'SUV',
        'evoque': 'SUV',
        'velar': 'SUV',
        'sport': 'SUV',

        # TESLA
        'model 3': 'Sedan',
        'model s': 'Sedan',
        'model x': 'SUV',
        'model y': 'SUV',

        # SUBARU
        'outback': 'SUV',
        'forester': 'SUV',
        'crosstrek': 'SUV',
        'impreza': 'Sedan',
        'legacy': 'Sedan',
        'wrx': 'Sedan',
        'brz': 'Coupe',

        # VOLVO
        's60': 'Sedan',
        's90': 'Sedan',
        'xc40': 'SUV',
        'xc60': 'SUV',
        'xc90': 'SUV',
        'v60': 'Wagon',
        'v90': 'Wagon',

        # SUZUKI
        'swift': 'Hatchback',
        'baleno': 'Hatchback',
        'ciaz': 'Sedan',
        'dzire': 'Sedan',
        'vitara': 'SUV',
        'grand vitara': 'SUV',
        'jimny': 'SUV',
        's-cross': 'SUV',
        'ertiga': 'Van',

        # RENAULT
        'duster': 'SUV',
        'koleos': 'SUV',
        'safrane': 'Sedan',
        'fluence': 'Sedan',
        'megane': 'Sedan',
        'symbol': 'Sedan',
        'captur': 'SUV',

        # DAIHATSU
        'sirion': 'Hatchback',
        'terios': 'SUV',
        'rocky': 'SUV',

        # PEUGEOT
        '301': 'Sedan',
        '308': 'Sedan',
        '508': 'Sedan',
        '2008': 'SUV',
        '3008': 'SUV',
        '5008': 'SUV',

        # CHINESE BRANDS
        'mg 5': 'Sedan',
        'mg5': 'Sedan',
        'mg 6': 'Sedan',
        'mg6': 'Sedan',
        'mg zs': 'SUV',
        'mg hs': 'SUV',
        'mg rx': 'SUV',
        'emgrand': 'Sedan',
        'emgrand 7': 'Sedan',
        'coolray': 'SUV',
        'azkarra': 'SUV',
        'okavango': 'SUV',
        't2': 'SUV',
        't1': 'SUV',
        'x70': 'SUV',
        'x90': 'SUV',
        'uni-k': 'SUV',
        'uni-t': 'SUV',
        'cs55': 'SUV',
        'cs75': 'SUV',
        'cs85': 'SUV',
        'cs95': 'SUV',
        'eado': 'Sedan',
        'haval': 'SUV',
        'h6': 'SUV',
        'h9': 'SUV',
        'jolion': 'SUV',
        'tank': 'SUV',
        'chery': 'SUV',
        'tiggo': 'SUV',
        'arrizo': 'Sedan',
        'gc7': 'Sedan',

        # INFINITI additions
        'q': 'Sedan',
        'g': 'Sedan',
        'g35': 'Sedan',
        'g37': 'Sedan',

        # KIA additions
        'picanto': 'Hatchback',
        'pegas': 'Sedan',

        # MINI
        'cooper': 'Hatchback',
        'cooper s': 'Hatchback',
        'countryman': 'SUV',
        'clubman': 'Hatchback',

        # FIAT
        '500': 'Hatchback',
        'tipo': 'Sedan',

        # SUZUKI additions
        'alto': 'Hatchback',
        'celerio': 'Hatchback',

        # SUBARU additions
        'xv': 'SUV',
        'ascent': 'SUV',

        # DODGE additions
        'neon': 'Sedan',
        'journey': 'SUV',
        'nitro': 'SUV',

        # CHEVROLET additions
        'sonic': 'Sedan',

        # GENESIS
        'g70': 'Sedan',
        'g80': 'Sedan',
        'g90': 'Sedan',
        'gv70': 'SUV',
        'gv80': 'SUV',

        # MASERATI
        'ghibli': 'Sedan',
        'quattroporte': 'Sedan',
        'levante': 'SUV',
        'grecale': 'SUV',

        # MERCEDES additions
        'cla': 'Coupe',
        'cla 250': 'Coupe',
        'cla250': 'Coupe',
        'e 450': 'Sedan',
        'e450': 'Sedan',
        'e 200': 'Sedan',
        'e200': 'Sedan',
        's 400': 'Sedan',
        's400': 'Sedan',
        's 500': 'Sedan',
        's500': 'Sedan',
        's 580': 'Sedan',
        'c 43': 'Sedan',
        'c43': 'Sedan',
        'viano': 'Van',
        'vito': 'Van',
        'sprinter': 'Van',
        'v-class': 'Van',
        'v class': 'Van',
        'gl': 'SUV',
        'glk': 'SUV',

        # ISUZU
        'd-max': 'Pickup',
        'dmax': 'Pickup',
        'trucks': 'Pickup',
        'mu-x': 'SUV',
        'mux': 'SUV',

        # TOYOTA additions
        'coaster': 'Van',

        # MITSUBISHI additions
        'fuso': 'Pickup',

        # PEUGEOT additions
        'partner': 'Van',

        # NISSAN additions
        'urvan': 'Van',
        'ddsen': 'Pickup',

        # FERRARI
        '458': 'Coupe',
        '488': 'Coupe',
        'f8': 'Coupe',
        'roma': 'Coupe',
        'portofino': 'Convertible',
        'sf90': 'Coupe',

        # LAMBORGHINI
        'huracan': 'Coupe',
        'urus': 'SUV',
        'aventador': 'Coupe',

        # BENTLEY
        'continental': 'Coupe',
        'bentayga': 'SUV',
        'flying spur': 'Sedan',

        # ROLLS ROYCE
        'phantom': 'Sedan',
        'ghost': 'Sedan',
        'wraith': 'Coupe',
        'cullinan': 'SUV',
        'dawn': 'Convertible',

        # ASTON MARTIN
        'db11': 'Coupe',
        'vantage': 'Coupe',
        'dbx': 'SUV',

        # McLAREN
        '720s': 'Coupe',
        '570s': 'Coupe',
        'gt': 'Coupe',

        # JAGUAR
        'xe': 'Sedan',
        'xf': 'Sedan',
        'xj': 'Sedan',
        'f-pace': 'SUV',
        'e-pace': 'SUV',
        'i-pace': 'SUV',
        'f-type': 'Coupe',

        # ALFA ROMEO
        'giulia': 'Sedan',
        'stelvio': 'SUV',

        # Additional edge cases
        'mazda 3': 'Sedan',
        'mazda3': 'Sedan',
        '3': 'Sedan',
        'cc': 'Coupe',
        'crown': 'Sedan',
        'echo': 'Sedan',
        'trax': 'SUV',
        'cs35': 'SUV',
        'lr3': 'SUV',
        'lr4': 'SUV',
        'expert': 'Van',
        'apv': 'Van',
        'santa': 'SUV',
        'model': 'Sedan',
        'model 3': 'Sedan',
        'model s': 'Sedan',
        'model x': 'SUV',
        'model y': 'SUV',
        'y': 'SUV',

        # More edge cases
        'c180': 'Sedan',
        'caravan': 'Van',
        'xts': 'Sedan',
        'ct4': 'Sedan',
        'ct5': 'Sedan',
        'ct6': 'Sedan',
        'ats': 'Sedan',
        'cts': 'Sedan',
        'escalade': 'SUV',
        'xt4': 'SUV',
        'xt5': 'SUV',
        'xt6': 'SUV',
        'rich': 'Pickup',
        'avanti': 'Sedan',
        'centennial': 'Sedan',
        'envoy': 'SUV',
        's-type': 'Sedan',
        'b 70s': 'Sedan',
        'j7': 'Sedan',

        # Final edge cases
        'carens': 'Van',
        'sonet': 'SUV',
        'ec7': 'Sedan',
    }

    def _normalize_model(self, text):
        """Normalize model name for better matching."""
        import re
        if not text:
            return text
        # Remove extra spaces
        text = ' '.join(text.split())
        # Normalize "mazda 3" -> "mazda3", "cx 5" -> "cx5"
        text = re.sub(r'([a-z])[\s\-](\d)', r'\1\2', text)
        # Normalize "3 series" -> "3-series"
        text = re.sub(r'(\d)\s+(series|class)', r'\1-\2', text)
        return text

    def _infer_body_type(self, text, brand_name=None):
        """Infer body type from text (model name or title)."""
        if not text:
            return None

        text = text.lower().strip()

        # Remove brand name if present (e.g., "lexus es" -> "es")
        if brand_name:
            brand_lower = brand_name.lower()
            if text.startswith(brand_lower):
                text = text[len(brand_lower):].strip()

        # Normalize the text
        normalized = self._normalize_model(text)

        # Check exact match first (on normalized text)
        if normalized in self.MODEL_BODY_MAP:
            return self.MODEL_BODY_MAP[normalized]

        # Check exact match on original text
        if text in self.MODEL_BODY_MAP:
            return self.MODEL_BODY_MAP[text]

        # Check if any map key is contained in the normalized text
        for key, value in self.MODEL_BODY_MAP.items():
            if key in normalized:
                return value

        # Check if normalized key matches normalized text
        for key, value in self.MODEL_BODY_MAP.items():
            norm_key = self._normalize_model(key)
            if norm_key in normalized or normalized in norm_key:
                return value

        # Check if text contains any map key (words)
        text_words = text.replace('-', ' ').split()
        for word in text_words:
            if word in self.MODEL_BODY_MAP:
                return self.MODEL_BODY_MAP[word]
            # Also check normalized word
            norm_word = self._normalize_model(word)
            if norm_word in self.MODEL_BODY_MAP:
                return self.MODEL_BODY_MAP[norm_word]

        return None

    def handle(self, *args, **options):
        self.stdout.write("Starting body type fix...")

        # 1. Ensure all BodyTypes exist
        body_types = {}
        required_types = ['Sedan', 'SUV', 'Coupe', 'Hatchback', 'Pickup', 'Van', 'Convertible', 'Wagon']

        for bt_name in required_types:
            bt, created = BodyType.objects.get_or_create(name=bt_name)
            body_types[bt_name.lower()] = bt
            if created:
                self.stdout.write(f"Created missing body type: {bt_name}")

        # 2. Find cars with NULL, Other, or Unknown body type
        target_cars = Car.objects.filter(
            Q(body_type__isnull=True) |
            Q(body_type__name__iexact='other') |
            Q(body_type__name__iexact='unknown')
        ).select_related('model', 'brand')

        total_count = target_cars.count()
        self.stdout.write(f"Found {total_count} cars with missing/invalid body type")

        # Group fixes by body type for bulk update
        updates = {bt: [] for bt in body_types.values()}
        failed_ids = []

        for car in target_cars.iterator():
            brand_name = car.brand.name if car.brand else None
            inferred_type = None

            # Strategy 1: Check model name
            if car.model:
                inferred_type = self._infer_body_type(car.model.name, brand_name)

            # Strategy 2: Check title
            if not inferred_type and car.title:
                inferred_type = self._infer_body_type(car.title, brand_name)

            if inferred_type:
                bt_obj = body_types.get(inferred_type.lower())
                if bt_obj:
                    updates[bt_obj].append(car.id)
                else:
                    failed_ids.append(car.id)
            else:
                failed_ids.append(car.id)

        # Bulk update
        fixed_count = 0
        for bt_obj, car_ids in updates.items():
            if car_ids:
                count = Car.objects.filter(id__in=car_ids).update(body_type=bt_obj)
                self.stdout.write(f"  {bt_obj.name.lower()}: {count} cars to update")
                fixed_count += count

        self.stdout.write(f"\nUpdated {fixed_count} cars")

        # Show distribution
        self.stdout.write("\nCurrent body type distribution:")
        from django.db.models import Count
        dist = Car.objects.filter(is_available=True).values('body_type__name').annotate(
            count=Count('id')).order_by('-count')
        for d in dist:
            name = d['body_type__name'] or 'NULL'
            self.stdout.write(f"  {name}: {d['count']}")
