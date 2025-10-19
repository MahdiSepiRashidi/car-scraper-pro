"""
اسکریپت رفع رکورد Unprocessed
python fix_unprocessed.py
"""

import os
import sys
import django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.development')
django.setup()

from apps.scrapers.models import RawCarData
from apps.cars.services.car_data_processor import CarDataProcessor


def fix_unprocessed_record():
    """رفع رکورد unprocessed"""

    print("\n" + "=" * 80)
    print("FIX UNPROCESSED RECORD")
    print("=" * 80)

    # پیدا کردن رکورد
    unprocessed = RawCarData.objects.filter(is_processed=False).first()

    if not unprocessed:
        print("\nNo unprocessed records found!")
        return

    print(f"\nFound unprocessed record:")
    print(f"  ID: {unprocessed.id}")
    print(f"  External ID: {unprocessed.external_id}")

    # بررسی داده
    print(f"\nChecking data:")
    print(f"  raw_data: {type(unprocessed.raw_data)}")
    print(f"  raw_data keys: {list(unprocessed.raw_data.keys()) if unprocessed.raw_data else 'None'}")

    print(f"\n  extracted_fields: {type(unprocessed.extracted_fields)}")
    print(
        f"  extracted_fields keys: {list(unprocessed.extracted_fields.keys()) if unprocessed.extracted_fields else 'None'}")

    # بررسی محتوا
    if unprocessed.raw_data:
        print(f"\n  raw_data sample:")
        for key, value in list(unprocessed.raw_data.items())[:5]:
            print(f"    {key}: {str(value)[:50]}")

    if unprocessed.extracted_fields:
        print(f"\n  extracted_fields sample:")
        for key, value in list(unprocessed.extracted_fields.items())[:5]:
            print(f"    {key}: {str(value)[:50]}")

    # چک کردن آیا extracted_fields فقط metadata داره
    metadata_only_keys = {'id', 'platform', 'scraped_at', 'external_id', 'listing_url', 'url'}

    if unprocessed.extracted_fields:
        extracted_keys = set(unprocessed.extracted_fields.keys())
        has_real_data = bool(extracted_keys - metadata_only_keys)

        print(f"\n  Has real data in extracted_fields: {has_real_data}")

        if not has_real_data:
            print(f"\nFIXING: extracted_fields only has metadata")

            if unprocessed.raw_data:
                raw_keys = set(unprocessed.raw_data.keys())
                has_raw_data = bool(raw_keys - metadata_only_keys)

                if has_raw_data:
                    print(f"  Copying from raw_data to extracted_fields...")
                    # کپی کامل
                    unprocessed.extracted_fields = dict(unprocessed.raw_data)
                    unprocessed.save()
                    unprocessed.refresh_from_db()
                    print(f"  FIXED! New extracted_fields keys: {list(unprocessed.extracted_fields.keys())}")
                else:
                    print(f"  ERROR: raw_data also only has metadata!")
                    print(f"  This record cannot be processed")
                    return
            else:
                print(f"  ERROR: raw_data is empty!")
                return

    # حالا تلاش برای process
    print(f"\nAttempting to process...")
    processor = CarDataProcessor()

    try:
        car = processor.process_raw_data(unprocessed)

        if car:
            print(f"\nSUCCESS!")
            print(f"  Car ID: {car.id}")
            print(f"  Title: {car.title}")
            print(f"  Brand: {car.brand.name if car.brand else 'N/A'}")
            print(f"  Model: {car.model.name if car.model else 'N/A'}")
            print(f"  Price: {car.price} {car.currency}")
        else:
            print(f"\nFAILED - No car created!")

            # بررسی errors
            unprocessed.refresh_from_db()
            if hasattr(unprocessed, 'last_processing_error') and unprocessed.last_processing_error:
                print(f"\n  Last processing error:")
                print(f"  {unprocessed.last_processing_error}")

    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()

    print("\n" + "=" * 80)


if __name__ == "__main__":
    fix_unprocessed_record()