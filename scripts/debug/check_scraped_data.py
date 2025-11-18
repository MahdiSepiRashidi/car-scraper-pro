"""
بررسی ساده داده‌های اسکرپ شده
اجرا: python check_scraped_data.py
"""
import os, sys, django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.development')
django.setup()

from apps.scrapers.models import RawCarData, Platform
from apps.cars.models import Car

print("=" * 80)
print("بررسی داده‌های ذخیره شده")
print("=" * 80)

# 1. بررسی RawCarData
print("\n1. RawCarData:")
total_raw = RawCarData.objects.count()
print(f"   تعداد کل: {total_raw}")

if total_raw > 0:
    processed = RawCarData.objects.filter(is_processed=True).count()
    unprocessed = RawCarData.objects.filter(is_processed=False).count()
    print(f"   Processed: {processed}")
    print(f"   Unprocessed: {unprocessed}")

    # آخرین رکورد
    last = RawCarData.objects.last()
    print(f"\n   آخرین رکورد:")
    print(f"   - ID: {last.id}")
    print(f"   - Platform: {last.platform.name}")
    print(f"   - External ID: {last.external_id}")
    print(f"   - Title: {last.extracted_fields.get('title', 'N/A')}")
    print(f"   - Is Processed: {last.is_processed}")
    print(f"   - Created: {last.created_at}")

# 2. بررسی Cars
print("\n2. Cars:")
total_cars = Car.objects.count()
print(f"   تعداد کل: {total_cars}")

if total_cars > 0:
    last_car = Car.objects.last()
    print(f"\n   آخرین ماشین:")
    print(f"   - ID: {last_car.id}")
    print(f"   - Title: {last_car.title}")
    print(f"   - Brand: {last_car.brand.name if last_car.brand else 'N/A'}")
    print(f"   - Model: {last_car.model.name if last_car.model else 'N/A'}")
    print(f"   - Price: {last_car.price} {last_car.currency}")
    print(f"   - Year: {last_car.year}")
    print(f"   - Created: {last_car.created_at}")

# 3. نرخ تبدیل
if total_raw > 0:
    conversion_rate = (total_cars / total_raw) * 100
    print(f"\n3. نرخ تبدیل:")
    print(f"   {conversion_rate:.1f}% از RawCarData به Car تبدیل شده")

    if conversion_rate < 50:
        print(f"   [هشدار] نرخ تبدیل پایین است!")
    elif conversion_rate < 80:
        print(f"   [معمولی] نرخ تبدیل متوسط است")
    else:
        print(f"   [عالی] نرخ تبدیل خوب است")

# 4. بررسی Platformها
print("\n4. Platforms:")
for platform in Platform.objects.all():
    raw_count = RawCarData.objects.filter(platform=platform).count()
    car_count = Car.objects.filter(platform=platform).count()
    print(f"   - {platform.name}: {raw_count} raw / {car_count} cars")

print("\n" + "=" * 80)
print("نتیجه:")
if total_cars > 0:
    print("داده‌ها دارن درست ذخیره میشن!")
elif total_raw > 0:
    print("RawCarData ذخیره شده ولی به Car تبدیل نشده!")
    print("مشکل احتمالاً در auto-processing هست")
else:
    print("هنوز هیچ داده‌ای اسکرپ نشده!")
print("=" * 80)