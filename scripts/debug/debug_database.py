# =============================================================================
# Debug کردن مسائل دیتابیس و اسکرپر
# =============================================================================

from apps.cars.models import Car
from django.db.models import Count, Q
from datetime import datetime, timedelta
import json

print("🔎 شروع Debug کردن دیتابیس...")

# =============================================================================
# 1. بررسی کامل رکورد موجود
# =============================================================================

car = Car.objects.first()
if car:
    print(f"\n📋 جزئیات کامل رکورد موجود:")
    print(f"  ID: {car.id}")
    print(f"  Platform: {car.platform}")
    print(f"  External ID: {car.external_id}")
    print(f"  Title: {car.title}")
    print(f"  Brand: {car.brand}")
    print(f"  Model: {car.model}")
    print(f"  Year: {car.year}")
    print(f"  Price: {car.price} {car.currency}")
    print(f"  Location: {car.location}")
    print(f"  URL: {car.listing_url}")
    print(f"  Scraped At: {car.scraped_at}")
    print(f"  Data Quality Score: {car.data_quality_score}")
    print(f"  Is Available: {car.is_available}")

    # بررسی فیلدهای خالی
    print(f"\n🔍 فیلدهای خالی:")
    field_names = [f.name for f in Car._meta.fields]
    for field_name in field_names:
        value = getattr(car, field_name)
        if value is None or value == '' or (isinstance(value, str) and value.strip() == ''):
            print(f"  ❌ {field_name}: خالی")

# =============================================================================
# 2. بررسی تاریخ اسکرپ
# =============================================================================

print(f"\n📅 بررسی زمان اسکرپ:")
if car:
    scraped_time = car.scraped_at
    now = datetime.now()
    if scraped_time:
        time_diff = now - scraped_time.replace(tzinfo=None)
        print(f"  آخرین اسکرپ: {scraped_time}")
        print(f"  {time_diff.total_seconds() / 3600:.1f} ساعت پیش")

    created_time = car.created_at
    if created_time:
        time_diff = now - created_time.replace(tzinfo=None)
        print(f"  ایجاد رکورد: {created_time}")
        print(f"  {time_diff.total_seconds() / 3600:.1f} ساعت پیش")

# =============================================================================
# 3. بررسی Raw Data
# =============================================================================

print(f"\n🔍 Raw Data:")
if car and hasattr(car, 'raw_data_source') and car.raw_data_source:
    try:
        # اگر raw data JSON هست
        raw_data = json.loads(car.raw_data_source) if isinstance(car.raw_data_source, str) else car.raw_data_source
        print(f"  Raw Data Keys: {list(raw_data.keys()) if isinstance(raw_data, dict) else 'Not dict'}")
    except:
        print(f"  Raw Data Length: {len(str(car.raw_data_source))}")

# =============================================================================
# 4. بررسی میزان اسکرپ در 24 ساعت گذشته
# =============================================================================

print(f"\n📊 آمار اسکرپ 24 ساعت گذشته:")
last_24h = datetime.now() - timedelta(hours=24)

recent_cars = Car.objects.filter(scraped_at__gte=last_24h)
print(f"  رکوردهای اسکرپ شده در 24 ساعت: {recent_cars.count()}")

# بر اساس پلتفرم
platforms = recent_cars.values('platform').annotate(count=Count('id'))
for platform in platforms:
    print(f"    {platform['platform']}: {platform['count']}")

# =============================================================================
# 5. بررسی فایل‌های لاگ (اگر موجود باشه)
# =============================================================================

import os

log_files = []
for file in os.listdir('.'):
    if 'log' in file.lower() or file.endswith('.log'):
        log_files.append(file)

if log_files:
    print(f"\n📄 فایل‌های لاگ موجود:")
    for log_file in log_files:
        print(f"  {log_file}")
else:
    print(f"\n⚠️ هیچ فایل لاگی یافت نشد")

# =============================================================================
# 6. تست کوئری‌های مختلف
# =============================================================================

print(f"\n🧪 تست کوئری‌های مختلف:")

# تعداد کل
total = Car.objects.count()
print(f"  کل رکوردها: {total}")

# رکوردهای فعال
active = Car.objects.filter(is_available=True).count()
print(f"  رکوردهای فعال: {active}")

# رکوردهای حذف شده
deleted = Car.objects.filter(is_deleted=True).count()
print(f"  رکوردهای حذف شده: {deleted}")

# رکوردهای با قیمت
with_price = Car.objects.exclude(price__isnull=True).exclude(price=0).count()
print(f"  رکوردهای با قیمت: {with_price}")

# =============================================================================
# 7. چک کردن Management Commands
# =============================================================================

print(f"\n⚙️ چک کردن Management Commands:")
import subprocess
import sys

try:
    result = subprocess.run([sys.executable, 'manage.py', 'help'],
                            capture_output=True, text=True)
    commands = [line.strip() for line in result.stdout.split('\n')
                if 'scraper' in line.lower() or 'car' in line.lower()]
    if commands:
        print("  Commands موجود:")
        for cmd in commands:
            print(f"    {cmd}")
    else:
        print("  هیچ command مرتبط با scraper یافت نشد")
except:
    print("  نتوانست commands را چک کند")

# =============================================================================
# 8. پیشنهادات
# =============================================================================

print(f"\n💡 پیشنهادات:")
print(f"  1. اجرای دستی اسکرپر: python manage.py test_scraper dubizzle --save")
print(f"  2. اجرای اسکرپر OpenSooq: python manage.py test_scraper opensooq --save")
print(f"  3. اجرای اسکرپر SooqCars: python manage.py test_scraper sooqcars --save")
print(f"  4. چک کردن فایل‌های settings برای database config")
print(f"  5. چک کردن network connectivity")


# =============================================================================
# 9. Export اطلاعات Debug
# =============================================================================

def export_debug_info():
    """Export کردن اطلاعات debug"""
    debug_info = {
        'timestamp': datetime.now().isoformat(),
        'total_records': Car.objects.count(),
        'sample_record': None,
        'database_status': 'connected',
        'recent_activity': Car.objects.filter(
            scraped_at__gte=datetime.now() - timedelta(hours=24)
        ).count()
    }

    if car:
        debug_info['sample_record'] = {
            'id': car.id,
            'platform': car.platform,
            'title': car.title,
            'scraped_at': car.scraped_at.isoformat() if car.scraped_at else None
        }

    with open('debug_info.json', 'w', encoding='utf-8') as f:
        json.dump(debug_info, f, indent=2, ensure_ascii=False)

    print(f"\n💾 Debug info exported to debug_info.json")


# اجرای export
export_debug_info()

print(f"\n✅ Debug کامل شد!")