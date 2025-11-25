"""
Unified Model Intelligence Module.

Single source of truth for:
- Model → Body Type mappings (630+ entries)
- Model → Brand mappings
- Normalization utilities (rav 4 → rav4)
- BM25-based fuzzy matching for models

Used by:
- Data ingestion pipeline (CarDataProcessor)
- Conversational agent (agent_models_v2.py)
- Fix body types management command
"""
import re
import logging
from typing import Optional, List, Tuple, Dict

logger = logging.getLogger(__name__)


MODEL_BODY_MAP: Dict[str, str] = {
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
    'picanto': 'Hatchback',
    'pegas': 'Sedan',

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
    'c180': 'Sedan',
    'c 43': 'Sedan',
    'c43': 'Sedan',
    'e-class': 'Sedan',
    'e class': 'Sedan',
    'e 350': 'Sedan',
    'e350': 'Sedan',
    'e 300': 'Sedan',
    'e300': 'Sedan',
    'e 450': 'Sedan',
    'e450': 'Sedan',
    'e 200': 'Sedan',
    'e200': 'Sedan',
    's-class': 'Sedan',
    's class': 'Sedan',
    's500': 'Sedan',
    's 500': 'Sedan',
    's 400': 'Sedan',
    's400': 'Sedan',
    's 580': 'Sedan',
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
    'gl': 'SUV',
    'glk': 'SUV',
    'ml': 'SUV',
    'amg gt': 'Coupe',
    'cls': 'Coupe',
    'cla': 'Coupe',
    'cla 250': 'Coupe',
    'cla250': 'Coupe',
    'viano': 'Van',
    'vito': 'Van',
    'sprinter': 'Van',
    'v-class': 'Van',
    'v class': 'Van',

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
    'trax': 'SUV',
    'silverado': 'Pickup',
    'colorado': 'Pickup',
    'camaro': 'Coupe',
    'corvette': 'Coupe',
    'malibu': 'Sedan',
    'impala': 'Sedan',
    'cruze': 'Sedan',
    'caprice': 'Sedan',
    'aveo': 'Sedan',
    'sonic': 'Sedan',
    'spark': 'Hatchback',

    # GMC
    'sierra': 'Pickup',
    'yukon': 'SUV',
    'acadia': 'SUV',
    'terrain': 'SUV',
    'canyon': 'Pickup',
    'envoy': 'SUV',

    # MITSUBISHI
    'pajero': 'SUV',
    'montero': 'SUV',
    'outlander': 'SUV',
    'eclipse cross': 'SUV',
    'asx': 'SUV',
    'l200': 'Pickup',
    'triton': 'Pickup',
    'fuso': 'Pickup',
    'lancer': 'Sedan',
    'attrage': 'Sedan',
    'mirage': 'Hatchback',

    # MAZDA
    'mazda6': 'Sedan',
    'mazda 6': 'Sedan',
    '6': 'Sedan',
    'mazda3': 'Sedan',
    'mazda 3': 'Sedan',
    '3': 'Sedan',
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
    'neon': 'Sedan',
    'journey': 'SUV',
    'nitro': 'SUV',

    # CHRYSLER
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
    'q': 'Sedan',
    'g': 'Sedan',
    'g35': 'Sedan',
    'g37': 'Sedan',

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
    'lr3': 'SUV',
    'lr4': 'SUV',

    # TESLA
    'model 3': 'Sedan',
    'model s': 'Sedan',
    'model x': 'SUV',
    'model y': 'SUV',
    'model': 'Sedan',
    'y': 'SUV',

    # SUBARU
    'outback': 'SUV',
    'forester': 'SUV',
    'crosstrek': 'SUV',
    'impreza': 'Sedan',
    'legacy': 'Sedan',
    'wrx': 'Sedan',
    'brz': 'Coupe',
    'xv': 'SUV',
    'ascent': 'SUV',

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
    'alto': 'Hatchback',
    'celerio': 'Hatchback',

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
    'partner': 'Van',
    'expert': 'Van',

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
    'cs35': 'SUV',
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
    'ec7': 'Sedan',

    # MINI
    'cooper': 'Hatchback',
    'cooper s': 'Hatchback',
    'countryman': 'SUV',
    'clubman': 'Hatchback',

    # FIAT
    '500': 'Hatchback',
    'tipo': 'Sedan',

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

    # ISUZU
    'd-max': 'Pickup',
    'dmax': 'Pickup',
    'trucks': 'Pickup',
    'mu-x': 'SUV',
    'mux': 'SUV',

    # NISSAN additions
    'urvan': 'Van',
    'ddsen': 'Pickup',

    # TOYOTA additions
    'coaster': 'Van',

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

    # CADILLAC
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

    # Additional edge cases
    'cc': 'Coupe',
    'crown': 'Sedan',
    'echo': 'Sedan',
    'rich': 'Pickup',
    'avanti': 'Sedan',
    'centennial': 'Sedan',
    's-type': 'Sedan',
    'b 70s': 'Sedan',
    'j7': 'Sedan',
    'carens': 'Van',
    'sonet': 'SUV',
    'caravan': 'Van',
    'apv': 'Van',
    'santa': 'SUV',
}


MODEL_TO_BRAND_MAP: Dict[str, Tuple[str, str]] = {
    # Toyota
    'camry': ('Toyota', 'Sedan'),
    'corolla': ('Toyota', 'Sedan'),
    'yaris': ('Toyota', 'Sedan'),
    'avalon': ('Toyota', 'Sedan'),
    'prado': ('Toyota', 'SUV'),
    'land cruiser': ('Toyota', 'SUV'),
    'landcruiser': ('Toyota', 'SUV'),
    'rav4': ('Toyota', 'SUV'),
    'rav 4': ('Toyota', 'SUV'),
    'fortuner': ('Toyota', 'SUV'),
    'highlander': ('Toyota', 'SUV'),
    '4runner': ('Toyota', 'SUV'),
    'fj cruiser': ('Toyota', 'SUV'),
    'hilux': ('Toyota', 'Pickup'),
    'tundra': ('Toyota', 'Pickup'),
    'tacoma': ('Toyota', 'Pickup'),
    'sienna': ('Toyota', 'Van'),
    'hiace': ('Toyota', 'Van'),
    'supra': ('Toyota', 'Coupe'),

    # Honda
    'civic': ('Honda', 'Sedan'),
    'accord': ('Honda', 'Sedan'),
    'city': ('Honda', 'Sedan'),
    'cr-v': ('Honda', 'SUV'),
    'crv': ('Honda', 'SUV'),
    'pilot': ('Honda', 'SUV'),
    'hr-v': ('Honda', 'SUV'),
    'hrv': ('Honda', 'SUV'),
    'odyssey': ('Honda', 'Van'),

    # Nissan
    'altima': ('Nissan', 'Sedan'),
    'maxima': ('Nissan', 'Sedan'),
    'sunny': ('Nissan', 'Sedan'),
    'sentra': ('Nissan', 'Sedan'),
    'patrol': ('Nissan', 'SUV'),
    'pathfinder': ('Nissan', 'SUV'),
    'xterra': ('Nissan', 'SUV'),
    'x-terra': ('Nissan', 'SUV'),
    'xtrail': ('Nissan', 'SUV'),
    'x-trail': ('Nissan', 'SUV'),
    'kicks': ('Nissan', 'SUV'),
    'armada': ('Nissan', 'SUV'),
    'navara': ('Nissan', 'Pickup'),
    '370z': ('Nissan', 'Coupe'),
    'gt-r': ('Nissan', 'Coupe'),
    'gtr': ('Nissan', 'Coupe'),

    # BMW
    'x5': ('BMW', 'SUV'),
    'x3': ('BMW', 'SUV'),
    'x1': ('BMW', 'SUV'),
    'x6': ('BMW', 'SUV'),
    'x7': ('BMW', 'SUV'),
    '330': ('BMW', 'Sedan'),
    '530': ('BMW', 'Sedan'),
    '740': ('BMW', 'Sedan'),
    'm3': ('BMW', 'Sedan'),
    'm4': ('BMW', 'Coupe'),
    'm5': ('BMW', 'Sedan'),

    # Mercedes-Benz
    'c-class': ('Mercedes-Benz', 'Sedan'),
    'c class': ('Mercedes-Benz', 'Sedan'),
    'e-class': ('Mercedes-Benz', 'Sedan'),
    'e class': ('Mercedes-Benz', 'Sedan'),
    's-class': ('Mercedes-Benz', 'Sedan'),
    's class': ('Mercedes-Benz', 'Sedan'),
    'gle': ('Mercedes-Benz', 'SUV'),
    'glc': ('Mercedes-Benz', 'SUV'),
    'gls': ('Mercedes-Benz', 'SUV'),
    'g-class': ('Mercedes-Benz', 'SUV'),
    'g class': ('Mercedes-Benz', 'SUV'),
    'g63': ('Mercedes-Benz', 'SUV'),

    # Hyundai
    'tucson': ('Hyundai', 'SUV'),
    'santa fe': ('Hyundai', 'SUV'),
    'santafe': ('Hyundai', 'SUV'),
    'elantra': ('Hyundai', 'Sedan'),
    'sonata': ('Hyundai', 'Sedan'),
    'accent': ('Hyundai', 'Sedan'),
    'palisade': ('Hyundai', 'SUV'),
    'kona': ('Hyundai', 'SUV'),
    'creta': ('Hyundai', 'SUV'),

    # Kia
    'sportage': ('Kia', 'SUV'),
    'sorento': ('Kia', 'SUV'),
    'optima': ('Kia', 'Sedan'),
    'k5': ('Kia', 'Sedan'),
    'cerato': ('Kia', 'Sedan'),
    'forte': ('Kia', 'Sedan'),
    'telluride': ('Kia', 'SUV'),
    'carnival': ('Kia', 'Van'),

    # Ford
    'f-150': ('Ford', 'Pickup'),
    'f150': ('Ford', 'Pickup'),
    'f 150': ('Ford', 'Pickup'),
    'raptor': ('Ford', 'Pickup'),
    'explorer': ('Ford', 'SUV'),
    'expedition': ('Ford', 'SUV'),
    'escape': ('Ford', 'SUV'),
    'mustang': ('Ford', 'Coupe'),
    'bronco': ('Ford', 'SUV'),

    # Chevrolet
    'tahoe': ('Chevrolet', 'SUV'),
    'suburban': ('Chevrolet', 'SUV'),
    'silverado': ('Chevrolet', 'Pickup'),
    'camaro': ('Chevrolet', 'Coupe'),
    'corvette': ('Chevrolet', 'Coupe'),
    'malibu': ('Chevrolet', 'Sedan'),

    # Jeep
    'wrangler': ('Jeep', 'SUV'),
    'grand cherokee': ('Jeep', 'SUV'),
    'cherokee': ('Jeep', 'SUV'),
    'compass': ('Jeep', 'SUV'),
    'gladiator': ('Jeep', 'Pickup'),

    # Land Rover
    'range rover': ('Land Rover', 'SUV'),
    'discovery': ('Land Rover', 'SUV'),
    'defender': ('Land Rover', 'SUV'),
    'evoque': ('Land Rover', 'SUV'),
    'velar': ('Land Rover', 'SUV'),

    # Lexus
    'es': ('Lexus', 'Sedan'),
    'ls': ('Lexus', 'Sedan'),
    'is': ('Lexus', 'Sedan'),
    'gs': ('Lexus', 'Sedan'),
    'lx': ('Lexus', 'SUV'),
    'gx': ('Lexus', 'SUV'),
    'rx': ('Lexus', 'SUV'),
    'nx': ('Lexus', 'SUV'),

    # Porsche
    'cayenne': ('Porsche', 'SUV'),
    'macan': ('Porsche', 'SUV'),
    'panamera': ('Porsche', 'Sedan'),
    '911': ('Porsche', 'Coupe'),
    'carrera': ('Porsche', 'Coupe'),
    'taycan': ('Porsche', 'Sedan'),

    # Audi
    'a4': ('Audi', 'Sedan'),
    'a6': ('Audi', 'Sedan'),
    'a8': ('Audi', 'Sedan'),
    'q5': ('Audi', 'SUV'),
    'q7': ('Audi', 'SUV'),
    'q8': ('Audi', 'SUV'),
    'e-tron': ('Audi', 'SUV'),
    'r8': ('Audi', 'Coupe'),

    # Mitsubishi
    'pajero': ('Mitsubishi', 'SUV'),
    'montero': ('Mitsubishi', 'SUV'),
    'outlander': ('Mitsubishi', 'SUV'),
    'l200': ('Mitsubishi', 'Pickup'),
    'lancer': ('Mitsubishi', 'Sedan'),

    # Mazda
    'cx-5': ('Mazda', 'SUV'),
    'cx5': ('Mazda', 'SUV'),
    'cx-9': ('Mazda', 'SUV'),
    'cx9': ('Mazda', 'SUV'),
    'mazda3': ('Mazda', 'Sedan'),
    'mazda 3': ('Mazda', 'Sedan'),
    'mazda6': ('Mazda', 'Sedan'),
    'mazda 6': ('Mazda', 'Sedan'),

    # GMC
    'sierra': ('GMC', 'Pickup'),
    'yukon': ('GMC', 'SUV'),

    # Dodge
    'charger': ('Dodge', 'Sedan'),
    'challenger': ('Dodge', 'Coupe'),
    'durango': ('Dodge', 'SUV'),
    'ram': ('Dodge', 'Pickup'),

    # Volkswagen
    'tiguan': ('Volkswagen', 'SUV'),
    'touareg': ('Volkswagen', 'SUV'),
    'passat': ('Volkswagen', 'Sedan'),
    'jetta': ('Volkswagen', 'Sedan'),
    'golf': ('Volkswagen', 'Hatchback'),

    # Tesla
    'model 3': ('Tesla', 'Sedan'),
    'model s': ('Tesla', 'Sedan'),
    'model x': ('Tesla', 'SUV'),
    'model y': ('Tesla', 'SUV'),

    # Infiniti
    'q50': ('Infiniti', 'Sedan'),
    'qx80': ('Infiniti', 'SUV'),
    'qx60': ('Infiniti', 'SUV'),

    # Volvo
    'xc90': ('Volvo', 'SUV'),
    'xc60': ('Volvo', 'SUV'),
    's60': ('Volvo', 'Sedan'),
    's90': ('Volvo', 'Sedan'),

    # Genesis
    'g70': ('Genesis', 'Sedan'),
    'g80': ('Genesis', 'Sedan'),
    'gv80': ('Genesis', 'SUV'),

    # Subaru
    'outback': ('Subaru', 'SUV'),
    'forester': ('Subaru', 'SUV'),
    'crosstrek': ('Subaru', 'SUV'),
}


def normalize_model_name(text: str) -> str:
    """
    Normalize model name for consistent matching.

    Handles:
    - Extra spaces: "  rav  4  " → "rav4"
    - Hyphen/space variations: "rav 4" → "rav4", "cx 5" → "cx5"
    - Series formatting: "3 series" → "3-series", "c class" → "c-class"
    - Model abbreviations: "cr v" → "cr-v"

    Examples:
        >>> normalize_model_name("rav 4")
        "rav4"
        >>> normalize_model_name("cx 5")
        "cx5"
        >>> normalize_model_name("3 series")
        "3-series"
        >>> normalize_model_name("c class")
        "c-class"
    """
    if not text:
        return text

    text = ' '.join(text.lower().split())

    # Handle "series" and "class" keywords - add hyphen
    text = re.sub(r'(\w)\s+(series|class)', r'\1-\2', text)

    # Handle model abbreviations like "cr v" → "cr-v", "hr v" → "hr-v"
    text = re.sub(r'\b([a-z]{2})\s+([a-z])\b', r'\1-\2', text)

    # Normalize letter-digit combinations: "rav 4" → "rav4", "cx 5" → "cx5"
    text = re.sub(r'([a-z])[\s\-](\d)', r'\1\2', text)

    # Normalize digit-letter combinations (but preserve hyphens we added)
    text = re.sub(r'(\d)[\s]([a-z])', r'\1\2', text)

    return text


def infer_body_type_from_model(model_name: str, brand_name: str = None) -> Optional[str]:
    """
    Infer body type from model name.

    Uses the comprehensive MODEL_BODY_MAP (630+ entries) with multi-strategy matching:
    1. Exact match on normalized name
    2. Exact match on original name
    3. Substring match (model key in text)
    4. Word-by-word match

    Args:
        model_name: Model name to look up (e.g., "Camry", "rav 4", "Grand Cherokee")
        brand_name: Optional brand name to remove from text for cleaner matching

    Returns:
        Body type string (e.g., "Sedan", "SUV") or None if not found

    Examples:
        >>> infer_body_type_from_model("camry")
        "Sedan"
        >>> infer_body_type_from_model("rav 4")
        "SUV"
        >>> infer_body_type_from_model("Lexus ES", "Lexus")
        "Sedan"
    """
    if not model_name:
        return None

    text = model_name.lower().strip()

    if brand_name:
        brand_lower = brand_name.lower()
        if text.startswith(brand_lower):
            text = text[len(brand_lower):].strip()

    normalized = normalize_model_name(text)

    if normalized in MODEL_BODY_MAP:
        return MODEL_BODY_MAP[normalized]

    if text in MODEL_BODY_MAP:
        return MODEL_BODY_MAP[text]

    for key, value in MODEL_BODY_MAP.items():
        if key in normalized:
            return value

    for key, value in MODEL_BODY_MAP.items():
        norm_key = normalize_model_name(key)
        if norm_key in normalized or normalized in norm_key:
            return value

    text_words = text.replace('-', ' ').split()
    for word in text_words:
        if word in MODEL_BODY_MAP:
            return MODEL_BODY_MAP[word]
        norm_word = normalize_model_name(word)
        if norm_word in MODEL_BODY_MAP:
            return MODEL_BODY_MAP[norm_word]

    return None


def infer_brand_from_model(model_name: str) -> Optional[Tuple[str, str]]:
    """
    Infer brand and body type from model name.

    Args:
        model_name: Model name (e.g., "Camry", "rav 4")

    Returns:
        Tuple of (brand, body_type) or None if not found

    Examples:
        >>> infer_brand_from_model("Camry")
        ("Toyota", "Sedan")
        >>> infer_brand_from_model("rav 4")
        ("Toyota", "SUV")
    """
    if not model_name:
        return None

    model_lower = model_name.lower().strip()
    normalized = normalize_model_name(model_lower)

    if normalized in MODEL_TO_BRAND_MAP:
        return MODEL_TO_BRAND_MAP[normalized]

    if model_lower in MODEL_TO_BRAND_MAP:
        return MODEL_TO_BRAND_MAP[model_lower]

    for key, value in MODEL_TO_BRAND_MAP.items():
        if key in normalized or normalized in key:
            return value

    return None


class ModelMatcher:
    """
    BM25-based fuzzy model matcher.

    Similar to BrandMatcher but for car models, with body type inference.
    """

    def __init__(self):
        self.models: List[str] = []
        self.bm25 = None
        self._initialized = False

    def _initialize(self):
        """Initialize the BM25 index from MODEL_BODY_MAP keys."""
        if self._initialized:
            return

        try:
            from rank_bm25 import BM25Okapi
        except ImportError:
            logger.warning("rank_bm25 not installed, fuzzy matching disabled")
            self._initialized = True
            return

        self.models = list(MODEL_BODY_MAP.keys())
        tokenized = [self._tokenize(m) for m in self.models]
        self.bm25 = BM25Okapi(tokenized)
        self._initialized = True
        logger.info(f"ModelMatcher initialized with {len(self.models)} models")

    def _tokenize(self, text: str) -> List[str]:
        """Tokenize text for BM25 with character trigrams."""
        tokens = re.findall(r'\w+', text.lower())

        all_tokens = tokens.copy()
        for token in tokens:
            if len(token) >= 3:
                for i in range(len(token) - 2):
                    all_tokens.append(token[i:i+3])

        return all_tokens

    def find_best_match(self, user_input: str, threshold: float = 0.5) -> Optional[Tuple[str, str]]:
        """
        Find best matching model using BM25.

        Args:
            user_input: User's model input (e.g., "rav 4", "camri")
            threshold: Minimum BM25 score to accept

        Returns:
            Tuple of (matched_model, body_type) or None

        Examples:
            >>> matcher.find_best_match("rav 4")
            ("rav4", "SUV")
            >>> matcher.find_best_match("camri")  # typo
            ("camry", "Sedan")
        """
        if not user_input:
            return None

        self._initialize()

        if not self.bm25:
            normalized = normalize_model_name(user_input)
            if body_type := MODEL_BODY_MAP.get(normalized):
                return (normalized, body_type)
            return None

        normalized = normalize_model_name(user_input)
        query_tokens = self._tokenize(normalized)

        scores = self.bm25.get_scores(query_tokens)
        best_idx = scores.argmax()
        best_score = scores[best_idx]

        if best_score < threshold:
            logger.debug(f"No good match for '{user_input}' (best score: {best_score:.3f})")
            return None

        best_model = self.models[best_idx]
        body_type = MODEL_BODY_MAP[best_model]

        logger.debug(f"Matched '{user_input}' → '{best_model}' ({body_type}, score: {best_score:.3f})")
        return (best_model, body_type)

    def find_with_brand(self, user_input: str, threshold: float = 0.5) -> Optional[Tuple[str, str, str]]:
        """
        Find model with brand inference.

        Args:
            user_input: User's model input

        Returns:
            Tuple of (matched_model, brand, body_type) or None
        """
        result = self.find_best_match(user_input, threshold)
        if not result:
            return None

        model, body_type = result
        brand_info = MODEL_TO_BRAND_MAP.get(model)

        if brand_info:
            return (model, brand_info[0], body_type)
        else:
            return (model, None, body_type)


_model_matcher: Optional[ModelMatcher] = None


def get_model_matcher() -> ModelMatcher:
    """Get or create the global ModelMatcher instance."""
    global _model_matcher
    if _model_matcher is None:
        _model_matcher = ModelMatcher()
    return _model_matcher


def match_model(user_input: str) -> Optional[Tuple[str, str]]:
    """
    Convenience function to match a model.

    Args:
        user_input: User's model input

    Returns:
        Tuple of (matched_model, body_type) or None
    """
    matcher = get_model_matcher()
    return matcher.find_best_match(user_input)


def match_model_with_brand(user_input: str) -> Optional[Tuple[str, str, str]]:
    """
    Convenience function to match a model with brand.

    Args:
        user_input: User's model input

    Returns:
        Tuple of (matched_model, brand, body_type) or None
    """
    matcher = get_model_matcher()
    return matcher.find_with_brand(user_input)
