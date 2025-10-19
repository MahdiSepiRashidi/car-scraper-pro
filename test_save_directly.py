"""
test_save_directly.py - تست مستقیم ذخیره
"""
import os, sys, django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.development')
django.setup()

from apps.scrapers.models import Platform, RawCarData
import json

# لود کردن داده از فایل JSON که ساختیم
with open('extracted_data.json', 'r', encoding='utf-8') as f:
    car_data = json.load(f)

print(f"Loaded data with {len(car_data)} fields")
print(f"Keys: {list(car_data.keys())}")

# پیدا کردن platform
platform = Platform.objects.get(name='Dubizzle')
print(f"Platform: {platform.name}")

# ذخیره
print("\nSaving to database...")
try:
    raw = RawCarData.objects.create(
        platform=platform,
        external_id=car_data['external_id'],
        listing_url=car_data['listing_url'],
        raw_data=car_data,
        extracted_fields=car_data,
    )
    print(f"SUCCESS! RawCarData ID: {raw.id}")

    # چک کردن
    raw.refresh_from_db()
    print(f"\nVerification:")
    print(f"  raw_data keys: {list(raw.raw_data.keys())[:10]}")
    print(f"  extracted_fields keys: {list(raw.extracted_fields.keys())[:10]}")
    print(f"  has title in raw_data: {bool(raw.raw_data.get('title'))}")
    print(f"  has title in extracted_fields: {bool(raw.extracted_fields.get('title'))}")

except Exception as e:
    print(f"ERROR: {e}")
    import traceback

    traceback.print_exc()
