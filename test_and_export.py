#!/usr/bin/env python
"""
اسکریپت جامع برای تست دیتابیس و export کردن CSV

استفاده:
python manage.py shell < test_and_export.py
"""

import os
import csv
import json
from datetime import datetime, timedelta
from django.utils import timezone
from django.db.models import Count, Avg, Min, Max
from apps.cars.models import Car, Brand, CarModel
from apps.scrapers.models import RawCarData, Platform, ScrapingJob, PlatformStatistics
from apps.cars.models import PriceHistory

print("=" * 80)
print("🚗 تست جامع دیتابیس و Export به CSV")
print("=" * 80)

# =============================================================================
# 1. آمار کلی دیتابیس
# =============================================================================

print("\n📊 آمار کلی:")
print("-" * 40)

# تعداد کل رکوردها
cars_count = Car.objects.count()
brands_count = Brand.objects.count()
models_count = CarModel.objects.count()
raw_data_count = RawCarData.objects.count()
platforms_count = Platform.objects.count()
jobs_count = ScrapingJob.objects.count()

print(f"• تعداد کل ماشین‌ها: {cars_count}")
print(f"• تعداد برندها: {brands_count}")
print(f"• تعداد مدل‌ها: {models_count}")
print(f"• تعداد داده‌های خام: {raw_data_count}")
print(f"• تعداد پلتفرم‌ها: {platforms_count}")
print(f"• تعداد job های scraping: {jobs_count}")

# آمار بر حسب پلتفرم
platform_stats = Car.objects.values('platform__name').annotate(
    count=Count('id')
).order_by('-count')

print(f"\n📱 آمار بر حسب پلتفرم:")
for stat in platform_stats:
    print(f"  - {stat['platform__name']}: {stat['count']} ماشین")

# =============================================================================
# 2. بررسی کامل بودن داده‌ها
# =============================================================================

print(f"\n🔍 بررسی کیفیت داده‌ها:")
print("-" * 40)

# فیلدهای اجباری
required_fields = ['title', 'brand', 'model', 'year', 'price', 'platform']
optional_important_fields = [
    'description', 'mileage', 'fuel_type', 'transmission',
    'body_type', 'condition', 'color', 'phone_number',
    'location', 'main_image_url'
]

cars = Car.objects.all()

print("✅ فیلدهای اجباری:")
for field in required_fields:
    if field == 'brand':
        empty_count = cars.filter(brand__isnull=True).count()
    elif field == 'model':
        empty_count = cars.filter(model__isnull=True).count()
    elif field == 'platform':
        empty_count = cars.filter(platform__isnull=True).count()
    else:
        empty_count = cars.filter(**{f"{field}__isnull": True}).count()

    print(
        f"  • {field}: {cars_count - empty_count}/{cars_count} ({100 * (cars_count - empty_count) / max(cars_count, 1):.1f}%)")

print("\n📋 فیلدهای اختیاری مهم:")
for field in optional_important_fields:
    if field in ['description', 'phone_number', 'location', 'main_image_url']:
        empty_count = cars.filter(**{f"{field}__isnull": True}).count()
        empty_count += cars.filter(**{f"{field}": ''}).count()
    else:
        empty_count = cars.filter(**{f"{field}__isnull": True}).count()
        empty_count += cars.filter(**{f"{field}": ''}).count()

    filled_count = cars_count - empty_count
    print(f"  • {field}: {filled_count}/{cars_count} ({100 * filled_count / max(cars_count, 1):.1f}%)")

# =============================================================================
# 3. آمار قیمت‌ها
# =============================================================================

print(f"\n💰 آمار قیمت‌ها:")
print("-" * 40)

price_stats = cars.aggregate(
    min_price=Min('price'),
    max_price=Max('price'),
    avg_price=Avg('price')
)

print(f"• حداقل قیمت: {price_stats['min_price']} OMR")
print(f"• حداکثر قیمت: {price_stats['max_price']} OMR")
print(f"• میانگین قیمت: {price_stats['avg_price']:.2f} OMR")

# قیمت بر حسب سال
year_prices = cars.values('year').annotate(
    avg_price=Avg('price'),
    count=Count('id')
).order_by('year')

print(f"\n📅 قیمت بر حسب سال:")
for stat in year_prices:
    print(f"  • {stat['year']}: {stat['avg_price']:.0f} OMR (تعداد: {stat['count']})")

# =============================================================================
# 4. نمایش نمونه داده‌ها
# =============================================================================

print(f"\n🔍 نمونه داده‌ها:")
print("-" * 40)

sample_cars = cars.order_by('?')[:3]  # 3 نمونه تصادفی

for i, car in enumerate(sample_cars, 1):
    print(f"\n📝 نمونه {i}:")
    print(f"  • ID: {car.id}")
    print(f"  • عنوان: {car.title}")
    print(f"  • برند و مدل: {car.brand.name} {car.model.name}")
    print(f"  • سال: {car.year}")
    print(f"  • قیمت: {car.price} {car.currency}")
    print(f"  • پلتفرم: {car.platform.name}")
    print(f"  • مایل کرد: {car.mileage if car.mileage else 'نامشخص'}")
    print(f"  • سوخت: {car.fuel_type if car.fuel_type else 'نامشخص'}")
    print(f"  • گیربکس: {car.transmission if car.transmission else 'نامشخص'}")
    print(f"  • رنگ: {car.color if car.color else 'نامشخص'}")
    print(f"  • موقعیت: {car.location if car.location else 'نامشخص'}")
    print(f"  • تلفن: {car.phone_number if car.phone_number else 'نامشخص'}")
    print(f"  • تاریخ scraping: {car.scraped_at}")

# =============================================================================
# 5. بررسی مشکلات محتملی
# =============================================================================

print(f"\n⚠️  بررسی مشکلات محتملی:")
print("-" * 40)

# قیمت‌های غیر منطقی
expensive_cars = cars.filter(price__gt=100000).count()
cheap_cars = cars.filter(price__lt=500).count()
print(f"• ماشین‌های خیلی گران (>100k): {expensive_cars}")
print(f"• ماشین‌های خیلی ارزان (<500): {cheap_cars}")

# سال‌های غیر منطقی
future_cars = cars.filter(year__gt=timezone.now().year).count()
old_cars = cars.filter(year__lt=1980).count()
print(f"• ماشین‌های آینده (سال > {timezone.now().year}): {future_cars}")
print(f"• ماشین‌های خیلی قدیمی (سال < 1980): {old_cars}")

# مایل‌کردهای غیر منطقی
high_mileage = cars.filter(mileage__gt=500000).count()
print(f"• مایل کرد بیش از 500,000: {high_mileage}")

# عنوان‌های خالی یا کوتاه
short_titles = cars.filter(title__regex=r'^.{1,5}$').count()
print(f"• عنوان‌های خیلی کوتاه (<5 کاراکتر): {short_titles}")

# =============================================================================
# 6. Export به CSV
# =============================================================================

print(f"\n💾 Export کردن به CSV:")
print("-" * 40)

# نام فایل با تاریخ و ساعت
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
csv_filename = f"cars_export_{timestamp}.csv"

# تمام فیلدهای Car model
all_fields = [
    'id', 'created_at', 'updated_at', 'platform__name', 'external_id',
    'listing_url', 'title', 'description', 'brand__name', 'model__name',
    'year', 'price', 'currency', 'is_negotiable', 'mileage', 'fuel_type',
    'transmission', 'engine_size', 'power_hp', 'consumption_l_100_km',
    'body_type', 'condition', 'color', 'number_of_doors', 'number_of_seats',
    'phone_number', 'location', 'city', 'seller_name', 'main_image_url',
    'posted_at', 'scraped_at', 'last_seen_at', 'is_available',
    'view_count', 'data_quality_score', 'is_featured'
]

# Header names for CSV
csv_headers = [
    'id', 'created_at', 'updated_at', 'platform', 'external_id',
    'listing_url', 'title', 'description', 'brand', 'model',
    'year', 'price', 'currency', 'is_negotiable', 'mileage', 'fuel_type',
    'transmission', 'engine_size', 'power_hp', 'consumption_l_100_km',
    'body_type', 'condition', 'color', 'number_of_doors', 'number_of_seats',
    'phone_number', 'location', 'city', 'seller_name', 'main_image_url',
    'posted_at', 'scraped_at', 'last_seen_at', 'is_available',
    'view_count', 'data_quality_score', 'is_featured'
]

try:
    with open(csv_filename, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)

        # نوشتن header
        writer.writerow(csv_headers)

        # نوشتن داده‌ها
        cars_data = cars.select_related('brand', 'model', 'platform').values_list(*all_fields)

        for car_data in cars_data:
            # تبدیل datetime ها به string
            formatted_row = []
            for value in car_data:
                if isinstance(value, datetime):
                    formatted_row.append(value.strftime('%Y-%m-%d %H:%M:%S'))
                elif value is None:
                    formatted_row.append('')
                else:
                    formatted_row.append(str(value))

            writer.writerow(formatted_row)

    print(f"✅ فایل CSV با موفقیت ایجاد شد: {csv_filename}")
    print(f"📁 مسیر فایل: {os.path.abspath(csv_filename)}")

    # اطلاعات فایل
    file_size = os.path.getsize(csv_filename)
    print(f"📏 اندازه فایل: {file_size / 1024:.2f} KB")

except Exception as e:
    print(f"❌ خطا در ایجاد CSV: {e}")

# =============================================================================
# 7. Export اطلاعات summary به JSON
# =============================================================================

print(f"\n📄 ایجاد فایل خلاصه JSON:")
print("-" * 40)

summary_data = {
    'export_info': {
        'timestamp': datetime.now().isoformat(),
        'total_cars': cars_count,
        'csv_filename': csv_filename
    },
    'database_stats': {
        'cars': cars_count,
        'brands': brands_count,
        'models': models_count,
        'raw_data': raw_data_count,
        'platforms': platforms_count,
        'scraping_jobs': jobs_count
    },
    'platform_breakdown': list(platform_stats),
    'price_stats': {
        'min_price': float(price_stats['min_price']) if price_stats['min_price'] else 0,
        'max_price': float(price_stats['max_price']) if price_stats['max_price'] else 0,
        'avg_price': float(price_stats['avg_price']) if price_stats['avg_price'] else 0
    },
    'data_quality': {
        'expensive_cars': expensive_cars,
        'cheap_cars': cheap_cars,
        'future_cars': future_cars,
        'old_cars': old_cars,
        'high_mileage': high_mileage,
        'short_titles': short_titles
    },
    'recent_activity': {
        'last_24h': cars.filter(scraped_at__gte=timezone.now() - timedelta(hours=24)).count(),
        'last_week': cars.filter(scraped_at__gte=timezone.now() - timedelta(days=7)).count()
    }
}

json_filename = f"cars_summary_{timestamp}.json"

try:
    with open(json_filename, 'w', encoding='utf-8') as jsonfile:
        json.dump(summary_data, jsonfile, indent=2, ensure_ascii=False)

    print(f"✅ فایل JSON خلاصه ایجاد شد: {json_filename}")
    print(f"📁 مسیر فایل: {os.path.abspath(json_filename)}")

except Exception as e:
    print(f"❌ خطا در ایجاد JSON: {e}")

# =============================================================================
# 8. نتیجه‌گیری
# =============================================================================

print(f"\n🎯 نتیجه‌گیری:")
print("=" * 40)

if cars_count > 0:
    print("✅ دیتابیس حاوی داده است")
    print(f"✅ {cars_count} ماشین از {len(platform_stats)} پلتفرم مختلف")

    # کیفیت داده‌ها
    filled_required = sum([cars_count - Car.objects.filter(**{f"{field}__isnull": True}).count()
                           for field in ['title', 'year', 'price']])
    required_quality = (filled_required / (3 * cars_count)) * 100 if cars_count > 0 else 0

    print(f"📊 کیفیت فیلدهای اجباری: {required_quality:.1f}%")

    if required_quality > 90:
        print("🟢 کیفیت داده‌ها عالی است")
    elif required_quality > 70:
        print("🟡 کیفیت داده‌ها قابل قبول است")
    else:
        print("🔴 کیفیت داده‌ها نیاز به بهبود دارد")

    print(f"💾 فایل‌های export شده:")
    print(f"  • CSV: {csv_filename}")
    print(f"  • JSON Summary: {json_filename}")

else:
    print("⚠️  دیتابیس خالی است!")

print(f"\n🔚 تست کامل شد!")
print("=" * 80)