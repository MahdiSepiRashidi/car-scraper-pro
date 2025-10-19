"""
اسکریپت تست کامل با لاگ‌های جزئی
این فایل رو در root پروژه بذار و اجرا کن:
python test_full_flow_with_logs.py
"""

import os
import sys
import django
import logging
from datetime import datetime

# Setup Django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.development')
django.setup()

from apps.scrapers.services.dubizzle_scraper import DubizzleScraper
from apps.scrapers.services.base_scraper import ScrapingConfig
from apps.scrapers.models import Platform, RawCarData
from apps.cars.models import Car

# تنظیم لاگینگ با جزئیات کامل
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scraper_debug.log', mode='w', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)


def print_section(title):
    """چاپ عنوان بخش"""
    print("\n" + "=" * 100)
    print(f" {title}")
    print("=" * 100)


def check_database_before():
    """بررسی وضعیت دیتابیس قبل از تست"""
    print_section("📊 وضعیت دیتابیس قبل از تست")

    platforms = Platform.objects.all()
    print(f"\n✓ تعداد Platforms: {platforms.count()}")
    for p in platforms:
        print(f"  - {p.name}: Active={p.is_active}, ID={p.id}")

    raw_count = RawCarData.objects.count()
    print(f"\n✓ تعداد RawCarData: {raw_count}")

    cars_count = Car.objects.count()
    print(f"\n✓ تعداد Cars: {cars_count}")


def test_single_car_full_flow():
    """تست کامل یک ماشین از اول تا آخر"""
    print_section("🚀 شروع تست کامل")

    # 1. ساخت scraper
    print("\n🔧 مرحله 1: ساخت Scraper")
    config = ScrapingConfig(
        platform_name='Dubizzle',
        base_url='https://www.dubizzle.com.om/en/vehicles/cars-for-sale/',
        max_pages=1,
        max_cars_per_page=1,
        delay_between_requests=1.0
    )

    scraper = DubizzleScraper(config)
    print(f"✅ Scraper created: {scraper.__class__.__name__}")
    print(f"   - Platform: {scraper.platform.name if scraper.platform else 'None'}")

    try:
        # 2. Initialize
        print("\n🔧 مرحله 2: Initialize Scraper")
        scraper.initialize()
        print("✅ Scraper initialized")

        # 3. استخراج URLs
        print("\n🔧 مرحله 3: استخراج Listing URLs")
        listing_urls = scraper.extract_listing_urls(1)
        print(f"✅ تعداد URLs پیدا شده: {len(listing_urls)}")

        if listing_urls:
            print(f"   - اولین URL: {listing_urls[0]}")
        else:
            print("❌ هیچ URL پیدا نشد!")
            return

        # 4. استخراج داده ماشین
        test_url = listing_urls[0]
        print(f"\n🔧 مرحله 4: استخراج داده ماشین")
        print(f"   - URL: {test_url[:80]}...")

        car_data = scraper.extract_car_data(test_url)

        if not car_data:
            print("❌ استخراج داده ناموفق!")
            return

        print(f"✅ داده استخراج شد")
        print(f"\n📋 جزئیات داده استخراج شده:")
        print(f"   - تعداد فیلدها: {len(car_data)}")
        print(f"   - کلیدها: {list(car_data.keys())}")
        print(f"\n   📝 نمونه داده‌ها:")
        for key, value in list(car_data.items())[:8]:
            if key not in ['images', 'description']:
                print(f"      {key}: {str(value)[:80]}")

        # 5. بررسی Platform
        print(f"\n🔧 مرحله 5: بررسی Platform")
        platform = Platform.objects.filter(name='Dubizzle').first()
        if platform:
            print(f"✅ Platform موجود است")
            print(f"   - نام: {platform.name}")
            print(f"   - ID: {platform.id}")
            print(f"   - Active: {platform.is_active}")
        else:
            print("❌ Platform موجود نیست!")
            return

        # 6. تست ذخیره دستی RawCarData
        print(f"\n🔧 مرحله 6: تست ذخیره دستی RawCarData")

        external_id = car_data.get('external_id') or car_data.get('id', 'test_' + str(datetime.now().timestamp()))
        print(f"   - External ID: {external_id}")

        # چک duplicate
        existing = RawCarData.objects.filter(
            platform=platform,
            external_id=external_id
        ).first()

        if existing:
            print(f"⚠️  Duplicate پیدا شد (ID: {existing.id}), پاک می‌کنیم...")
            existing.delete()
            print(f"✅ Duplicate پاک شد")

        # ساخت RawCarData
        print(f"\n   💾 ساخت RawCarData...")
        try:
            raw_data = RawCarData(
                platform=platform,
                external_id=external_id,
                listing_url=car_data.get('listing_url', test_url),
                raw_data=car_data,
                extracted_fields=car_data,
            )
            print(f"   ✅ Object در memory ساخته شد")

            # ذخیره
            print(f"   💽 ذخیره در دیتابیس...")
            raw_data.save()
            print(f"   ✅ با موفقیت ذخیره شد!")
            print(f"      - ID: {raw_data.id}")
            print(f"      - Created at: {raw_data.created_at}")
            print(f"      - Is processed: {raw_data.is_processed}")

        except Exception as e:
            print(f"   ❌ خطا در ذخیره: {e}")
            import traceback
            traceback.print_exc()
            return

        # 7. صبر برای auto-processing
        print(f"\n🔧 مرحله 7: انتظار برای Auto-Processing")
        import time
        print(f"   ⏳ صبر 3 ثانیه...")
        time.sleep(3)

        # 8. بررسی RawCarData بعد از processing
        print(f"\n🔧 مرحله 8: بررسی RawCarData بعد از Processing")
        raw_data.refresh_from_db()
        print(f"   - Is processed: {raw_data.is_processed}")
        print(f"   - Processing errors: {raw_data.processing_errors}")
        print(f"   - Data quality score: {raw_data.data_quality_score}")

        # 9. بررسی Car
        print(f"\n🔧 مرحله 9: بررسی Car در دیتابیس")
        cars = Car.objects.filter(platform=platform, external_id=external_id)
        print(f"   - تعداد Carهای پیدا شده: {cars.count()}")

        if cars.exists():
            car = cars.first()
            print(f"   ✅ Car پیدا شد!")
            print(f"      - ID: {car.id}")
            print(f"      - Title: {car.title}")
            print(f"      - Brand: {car.brand.name if car.brand else 'None'}")
            print(f"      - Model: {car.model.name if car.model else 'None'}")
            print(f"      - Year: {car.year}")
            print(f"      - Price: {car.price} {car.currency}")
            print(f"      - Location: {car.location}")
            print(f"      - Quality Score: {car.data_quality_score}")
            print(f"      - Created at: {car.created_at}")
        else:
            print(f"   ❌ هیچ Car ایجاد نشد!")
            print(f"\n   🔍 دیباگ: چرا Car ایجاد نشد؟")

            if raw_data.processing_errors:
                print(f"      Processing Errors:")
                for error in raw_data.processing_errors:
                    print(f"         - {error}")
            else:
                print(f"      - هیچ خطایی ثبت نشده")
                print(f"      - احتمالا processing trigger نشده")

        # 10. تست با run_scraping
        print(f"\n🔧 مرحله 10: تست با run_scraping() کامل")
        print(f"   🔄 اجرای scraper.run_scraping()...")

        result = scraper.run_scraping()

        print(f"\n   📊 نتایج Scraping:")
        print(f"      - Pages scraped: {result.pages_scraped}")
        print(f"      - Cars found: {result.cars_found}")
        print(f"      - Cars saved: {result.cars_saved}")
        print(f"      - Duration: {result.duration:.2f}s")
        print(f"      - Success rate: {result.success_rate:.2f}%")
        print(f"      - Errors: {len(result.errors)}")
        print(f"      - Warnings: {len(result.warnings)}")

        if result.errors:
            print(f"\n      ❌ Errors:")
            for error in result.errors[:5]:
                print(f"         - {error}")

        if result.warnings:
            print(f"\n      ⚠️  Warnings:")
            for warning in result.warnings[:5]:
                print(f"         - {warning}")

    except Exception as e:
        print(f"\n❌ خطای کلی: {e}")
        import traceback
        traceback.print_exc()

    finally:
        print(f"\n🔧 Cleanup...")
        scraper.cleanup()
        print(f"✅ Cleanup کامل شد")


def check_database_after():
    """بررسی وضعیت دیتابیس بعد از تست"""
    print_section("📊 وضعیت دیتابیس بعد از تست")

    platforms = Platform.objects.all()
    print(f"\n✓ تعداد Platforms: {platforms.count()}")

    raw_count = RawCarData.objects.count()
    print(f"\n✓ تعداد RawCarData: {raw_count}")

    if raw_count > 0:
        recent_raw = RawCarData.objects.order_by('-created_at')[:5]
        print(f"\n   📦 آخرین RawCarData ها:")
        for rd in recent_raw:
            print(f"      - ID: {rd.id}, Platform: {rd.platform.name}, "
                  f"Processed: {rd.is_processed}, ExtID: {rd.external_id}")

    cars_count = Car.objects.count()
    print(f"\n✓ تعداد Cars: {cars_count}")

    if cars_count > 0:
        recent_cars = Car.objects.order_by('-created_at')[:5]
        print(f"\n   🚗 آخرین Cars:")
        for car in recent_cars:
            brand_name = car.brand.name if car.brand else 'N/A'
            model_name = car.model.name if car.model else 'N/A'
            print(f"      - ID: {car.id}, {brand_name} {model_name} ({car.year}), "
                  f"Price: {car.price}")


def analyze_logs():
    """تحلیل فایل لاگ"""
    print_section("📄 تحلیل فایل لاگ")

    if os.path.exists('scraper_debug.log'):
        print(f"\n✅ فایل لاگ یافت شد: scraper_debug.log")

        with open('scraper_debug.log', 'r', encoding='utf-8') as f:
            lines = f.readlines()

        print(f"   - تعداد خطوط: {len(lines)}")

        errors = [l for l in lines if 'ERROR' in l]
        warnings = [l for l in lines if 'WARNING' in l]

        print(f"   - تعداد ERRORها: {len(errors)}")
        print(f"   - تعداد WARNINGها: {len(warnings)}")

        if errors:
            print(f"\n   ❌ اولین 5 ERROR:")
            for error in errors[:5]:
                print(f"      {error.strip()}")

        if warnings:
            print(f"\n   ⚠️  اولین 5 WARNING:")
            for warning in warnings[:5]:
                print(f"      {warning.strip()}")

        print(f"\n   💡 برای جزئیات کامل فایل scraper_debug.log رو باز کن")
    else:
        print(f"\n⚠️  فایل لاگ پیدا نشد")


def main():
    """اجرای تست کامل"""
    print("\n")
    print("╔" + "=" * 98 + "╗")
    print("║" + " " * 30 + "🚀 FULL SCRAPER DEBUG TEST 🚀" + " " * 38 + "║")
    print("╚" + "=" * 98 + "╝")

    # 1. بررسی قبل
    check_database_before()

    # 2. تست اصلی
    test_single_car_full_flow()

    # 3. بررسی بعد
    check_database_after()

    # 4. تحلیل لاگ
    analyze_logs()

    # 5. خلاصه نهایی
    print_section("✨ خلاصه نهایی")
    print(f"\n✅ تست کامل شد!")
    print(f"\n📋 فایل‌های خروجی:")
    print(f"   - scraper_debug.log (لاگ کامل)")
    print(f"\n💡 مراحل بعدی:")
    print(f"   1. فایل scraper_debug.log رو باز کن")
    print(f"   2. دنبال ERRORها بگرد")
    print(f"   3. مشکل رو پیدا کن و رفع کن")
    print(f"   4. دوباره تست کن")

    print("\n" + "=" * 100 + "\n")


if __name__ == "__main__":
    main()