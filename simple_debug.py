"""
اسکریپت دیباگ ساده بدون ایموجی - برای Windows
python simple_debug.py
"""

import os
import sys
import django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.development')
django.setup()

from apps.scrapers.models import Platform, RawCarData
from apps.cars.models import Car
from apps.cars.services.car_data_processor import CarDataProcessor


def print_sep():
    print("\n" + "=" * 80)


def debug_unprocessed_records():
    """بررسی و پردازش رکوردهای unprocessed"""
    print_sep()
    print("DEBUG: Checking Unprocessed Records")
    print_sep()

    unprocessed = RawCarData.objects.filter(is_processed=False)
    count = unprocessed.count()

    print(f"\nFound {count} unprocessed records")

    if count == 0:
        print("All records are processed!")
        return

    processor = CarDataProcessor()

    for i, raw_data in enumerate(unprocessed[:5], 1):  # فقط 5 تا اول
        print(f"\n--- Record {i}/{min(count, 5)} ---")
        print(f"ID: {raw_data.id}")
        print(f"External ID: {raw_data.external_id}")
        print(f"Platform: {raw_data.platform.name}")
        print(f"Created: {raw_data.created_at}")

        # چک کردن داده
        print(f"\nData check:")
        print(f"  - Has raw_data: {bool(raw_data.raw_data)}")
        print(f"  - Has extracted_fields: {bool(raw_data.extracted_fields)}")

        if raw_data.raw_data:
            print(f"  - Raw data keys: {list(raw_data.raw_data.keys())[:10]}")

        # تلاش برای process
        print(f"\nAttempting to process...")
        try:
            car = processor.process_raw_data(raw_data)

            if car:
                print(f"SUCCESS! Car created:")
                print(f"  - Car ID: {car.id}")
                print(f"  - Title: {car.title}")
                print(f"  - Brand: {car.brand.name if car.brand else 'N/A'}")
                print(f"  - Model: {car.model.name if car.model else 'N/A'}")
                print(f"  - Price: {car.price}")
            else:
                print(f"FAILED: No car created")

                # چک کردن errors
                raw_data.refresh_from_db()
                if hasattr(raw_data, 'processing_errors') and raw_data.processing_errors:
                    print(f"\nProcessing Errors:")
                    for error in raw_data.processing_errors[:3]:
                        print(f"  - {error}")

        except Exception as e:
            print(f"ERROR: {e}")
            import traceback
            print(f"\nTraceback:")
            traceback.print_exc()


def check_conversion_rate():
    """بررسی نرخ تبدیل"""
    print_sep()
    print("DEBUG: Conversion Rate")
    print_sep()

    raw_count = RawCarData.objects.count()
    car_count = Car.objects.count()

    print(f"\nRawCarData: {raw_count}")
    print(f"Cars: {car_count}")

    if raw_count > 0:
        rate = (car_count / raw_count) * 100
        print(f"Conversion Rate: {rate:.1f}%")

        if rate < 50:
            print("\nWARNING: Very low conversion rate!")
            print("Possible issues:")
            print("  1. Auto-processing not working")
            print("  2. Validation errors")
            print("  3. Brand/Model not found")
        elif rate < 80:
            print("\nNOTE: Moderate conversion rate")
        else:
            print("\nGOOD: High conversion rate")


def check_data_quality():
    """بررسی کیفیت داده‌ها"""
    print_sep()
    print("DEBUG: Data Quality")
    print_sep()

    total_cars = Car.objects.count()

    if total_cars == 0:
        print("\nNo cars in database!")
        return

    with_price = Car.objects.filter(price__isnull=False, price__gt=0).count()
    with_brand = Car.objects.filter(brand__isnull=False).count()
    with_model = Car.objects.filter(model__isnull=False).count()
    with_year = Car.objects.filter(year__isnull=False).count()

    print(f"\nTotal Cars: {total_cars}")
    print(f"\nData Completeness:")
    print(f"  - With Price: {with_price} ({with_price / total_cars * 100:.1f}%)")
    print(f"  - With Brand: {with_brand} ({with_brand / total_cars * 100:.1f}%)")
    print(f"  - With Model: {with_model} ({with_model / total_cars * 100:.1f}%)")
    print(f"  - With Year: {with_year} ({with_year / total_cars * 100:.1f}%)")


def show_sample_car():
    """نمایش یک ماشین نمونه"""
    print_sep()
    print("DEBUG: Sample Car")
    print_sep()

    car = Car.objects.first()

    if not car:
        print("\nNo cars in database!")
        return

    print(f"\nSample Car:")
    print(f"  ID: {car.id}")
    print(f"  Title: {car.title}")
    print(f"  Brand: {car.brand.name if car.brand else 'N/A'}")
    print(f"  Model: {car.model.name if car.model else 'N/A'}")
    print(f"  Year: {car.year}")
    print(f"  Price: {car.price} {car.currency}")
    print(f"  Mileage: {car.mileage}")
    print(f"  Location: {car.location}")
    print(f"  Platform: {car.platform}")
    print(f"  Quality Score: {car.data_quality_score}")


def main():
    """اجرای همه دیباگ‌ها"""
    print("\n")
    print("=" * 80)
    print("                       SIMPLE DEBUG SCRIPT")
    print("=" * 80)

    try:
        # 1. نرخ تبدیل
        check_conversion_rate()

        # 2. کیفیت داده
        check_data_quality()

        # 3. نمایش یک ماشین
        show_sample_car()

        # 4. بررسی unprocessed
        debug_unprocessed_records()

        # خلاصه
        print_sep()
        print("SUMMARY")
        print_sep()

        raw_count = RawCarData.objects.count()
        car_count = Car.objects.count()
        unprocessed = RawCarData.objects.filter(is_processed=False).count()

        print(f"\nRawCarData: {raw_count}")
        print(f"Cars: {car_count}")
        print(f"Unprocessed: {unprocessed}")

        if unprocessed > 0:
            print(f"\nNext Steps:")
            print(f"  1. Review errors above")
            print(f"  2. Fix validation/mapping issues")
            print(f"  3. Run: python manage.py process_raw_data")
        else:
            print(f"\nAll records processed!")

        print("\n" + "=" * 80 + "\n")

    except Exception as e:
        print(f"\nFATAL ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()