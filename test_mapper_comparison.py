"""
تست mapper و مقایسه داده قبل و بعد
python test_mapper_comparison.py
"""

import os
import sys
import django
import json
import logging

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.development')
django.setup()

from apps.scrapers.services.dubizzle_scraper import DubizzleScraper
from apps.scrapers.services.opensooq_scraper import OpenSooqScraper
from apps.scrapers.services.sooqcars_scraper import SooqCarsScraper
from apps.scrapers.services.base_scraper import ScrapingConfig
from apps.scrapers.mappers.dubizzle_mapper import DubizzleFieldMapper
from apps.scrapers.mappers.opensooq_mapper import OpenSooqFieldMapper
from apps.scrapers.mappers.sooqcars_mapper import SooqCarsFieldMapper

# تنظیم لاگ
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('mapper_test.log', mode='w', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)


def print_header(text):
    print("\n" + "=" * 100)
    print(f"  {text}")
    print("=" * 100)


def compare_data(raw_data, mapped_data, platform_name):
    """مقایسه داده قبل و بعد mapping"""
    print_header(f"📊 مقایسه داده - {platform_name}")

    print(f"\n📥 RAW DATA:")
    print(f"   - تعداد فیلدها: {len(raw_data)}")
    print(f"   - کلیدها: {list(raw_data.keys())}")

    print(f"\n📤 MAPPED DATA:")
    print(f"   - تعداد فیلدها: {len(mapped_data)}")
    print(f"   - کلیدها: {list(mapped_data.keys())}")

    # فیلدهای گم شده
    raw_keys = set(raw_data.keys())
    mapped_keys = set(mapped_data.keys())
    lost_keys = raw_keys - mapped_keys
    new_keys = mapped_keys - raw_keys

    if lost_keys:
        print(f"\n⚠️  فیلدهای گم شده ({len(lost_keys)}):")
        for key in list(lost_keys)[:10]:
            value = str(raw_data[key])[:50]
            print(f"      - {key}: {value}")

    if new_keys:
        print(f"\n✅ فیلدهای جدید ({len(new_keys)}):")
        for key in list(new_keys)[:10]:
            value = str(mapped_data[key])[:50]
            print(f"      - {key}: {value}")

    # فیلدهای مهم
    important_fields = ['title', 'brand', 'model', 'year', 'price',
                        'currency', 'mileage', 'location', 'external_id']

    print(f"\n🎯 فیلدهای مهم:")
    for field in important_fields:
        raw_val = raw_data.get(field, '❌ None')
        mapped_val = mapped_data.get(field, '❌ None')

        if raw_val != '❌ None' or mapped_val != '❌ None':
            status = "✅" if mapped_val != '❌ None' else "❌"
            print(f"   {status} {field}:")
            print(f"      Raw: {str(raw_val)[:60]}")
            print(f"      Mapped: {str(mapped_val)[:60]}")

            if str(raw_val) != str(mapped_val) and raw_val != '❌ None':
                print(f"      ⚠️  TRANSFORMED!")


def test_dubizzle_mapper():
    """تست Dubizzle mapper"""
    print_header("🚗 Testing Dubizzle Mapper")

    config = ScrapingConfig(
        platform_name='Dubizzle',
        base_url='https://www.dubizzle.com.om/en/vehicles/cars-for-sale/',
        max_pages=1,
        max_cars_per_page=1,
    )

    scraper = DubizzleScraper(config)
    mapper = DubizzleFieldMapper()

    try:
        scraper.initialize()

        # گرفتن یک لیست
        urls = scraper.extract_listing_urls(1)
        if not urls:
            print("❌ هیچ URL پیدا نشد")
            return

        # استخراج داده
        print(f"\n🔍 استخراج داده از: {urls[0][:80]}...")
        raw_data = scraper.extract_car_data(urls[0])

        if not raw_data:
            print("❌ استخراج ناموفق")
            return

        print(f"✅ داده خام استخراج شد")

        # ذخیره raw data
        with open('dubizzle_raw_data.json', 'w', encoding='utf-8') as f:
            json.dump(raw_data, f, indent=2, ensure_ascii=False)
        print(f"💾 داده خام ذخیره شد: dubizzle_raw_data.json")

        # Mapping
        print(f"\n🗺️  شروع mapping...")
        mapped_data = mapper.map_fields(raw_data)
        print(f"✅ Mapping کامل شد")

        # ذخیره mapped data
        with open('dubizzle_mapped_data.json', 'w', encoding='utf-8') as f:
            json.dump(mapped_data, f, indent=2, ensure_ascii=False)
        print(f"💾 داده map شده ذخیره شد: dubizzle_mapped_data.json")

        # مقایسه
        compare_data(raw_data, mapped_data, 'Dubizzle')

    finally:
        scraper.cleanup()


def test_opensooq_mapper():
    """تست OpenSooq mapper"""
    print_header("🏪 Testing OpenSooq Mapper")

    config = ScrapingConfig(
        platform_name='OpenSooq',
        base_url='https://om.opensooq.com/en/cars/cars-for-sale',
        max_pages=1,
        max_cars_per_page=1,
    )

    scraper = OpenSooqScraper(config)
    mapper = OpenSooqFieldMapper()

    try:
        scraper.initialize()

        urls = scraper.extract_listing_urls(1)
        if not urls:
            print("❌ هیچ URL پیدا نشد")
            return

        print(f"\n🔍 استخراج داده از: {urls[0][:80]}...")
        raw_data = scraper.extract_car_data(urls[0])

        if not raw_data:
            print("❌ استخراج ناموفق")
            return

        print(f"✅ داده خام استخراج شد")

        with open('opensooq_raw_data.json', 'w', encoding='utf-8') as f:
            json.dump(raw_data, f, indent=2, ensure_ascii=False)

        print(f"\n🗺️  شروع mapping...")
        mapped_data = mapper.map_fields(raw_data)

        with open('opensooq_mapped_data.json', 'w', encoding='utf-8') as f:
            json.dump(mapped_data, f, indent=2, ensure_ascii=False)

        compare_data(raw_data, mapped_data, 'OpenSooq')

    finally:
        scraper.cleanup()


def test_sooqcars_mapper():
    """تست SooqCars mapper"""
    print_header("🚙 Testing SooqCars Mapper")

    config = ScrapingConfig(
        platform_name='SooqCars',
        base_url='https://app.sooq-cars.com/api/v2/ready-car/filters',
        max_pages=1,
        max_cars_per_page=1,
    )

    scraper = SooqCarsScraper(config)
    mapper = SooqCarsFieldMapper()

    try:
        scraper.initialize()

        # برای API، extract_listing_urls میتونه مستقیم داده برگردونه
        print(f"\n🔍 استخراج داده از API...")
        urls = scraper.extract_listing_urls(1)

        if not urls:
            print("❌ هیچ داده‌ای پیدا نشد")
            return

        # اگه direct data داشتیم
        raw_data = scraper.extract_car_data(urls[0]) if urls else None

        if not raw_data:
            print("❌ استخراج ناموفق")
            return

        print(f"✅ داده خام استخراج شد")

        with open('sooqcars_raw_data.json', 'w', encoding='utf-8') as f:
            json.dump(raw_data, f, indent=2, ensure_ascii=False)

        print(f"\n🗺️  شروع mapping...")
        mapped_data = mapper.map_fields(raw_data)

        with open('sooqcars_mapped_data.json', 'w', encoding='utf-8') as f:
            json.dump(mapped_data, f, indent=2, ensure_ascii=False)

        compare_data(raw_data, mapped_data, 'SooqCars')

    finally:
        scraper.cleanup()


def analyze_all_json_files():
    """تحلیل همه فایل‌های JSON ساخته شده"""
    print_header("📁 تحلیل فایل‌های JSON")

    json_files = [
        'dubizzle_raw_data.json',
        'dubizzle_mapped_data.json',
        'opensooq_raw_data.json',
        'opensooq_mapped_data.json',
        'sooqcars_raw_data.json',
        'sooqcars_mapped_data.json'
    ]

    for filename in json_files:
        if os.path.exists(filename):
            print(f"\n📄 {filename}:")
            with open(filename, 'r', encoding='utf-8') as f:
                data = json.load(f)
            print(f"   - تعداد فیلدها: {len(data)}")
            print(f"   - حجم: {os.path.getsize(filename)} bytes")

            # فیلدهای مهم
            has_title = 'title' in data
            has_brand = 'brand' in data
            has_price = 'price' in data
            has_external_id = 'external_id' in data or 'id' in data

            print(f"   - Title: {'✅' if has_title else '❌'}")
            print(f"   - Brand: {'✅' if has_brand else '❌'}")
            print(f"   - Price: {'✅' if has_price else '❌'}")
            print(f"   - External ID: {'✅' if has_external_id else '❌'}")
        else:
            print(f"\n⚠️  {filename}: فایل موجود نیست")


def main():
    """اجرای همه تست‌ها"""
    print("\n")
    print("╔" + "=" * 98 + "╗")
    print("║" + " " * 35 + "🗺️  MAPPER TEST SUITE 🗺️" + " " * 38 + "║")
    print("╚" + "=" * 98 + "╝")

    print("\nاین اسکریپت:")
    print("  1. داده خام از هر پلتفرم استخراج می‌کنه")
    print("  2. از طریق mapper پردازش می‌کنه")
    print("  3. قبل و بعد رو مقایسه می‌کنه")
    print("  4. فایل‌های JSON برای بررسی ذخیره می‌کنه")

    try:
        # تست Dubizzle
        test_dubizzle_mapper()

        print("\n" + "-" * 100)
        input("\n⏸️  Press Enter برای ادامه به OpenSooq...")

        # تست OpenSooq
        test_opensooq_mapper()

        print("\n" + "-" * 100)
        input("\n⏸️  Press Enter برای ادامه به SooqCars...")

        # تست SooqCars
        test_sooqcars_mapper()

        # تحلیل نهایی
        analyze_all_json_files()

    except KeyboardInterrupt:
        print("\n\n⚠️  تست توسط کاربر متوقف شد")
    except Exception as e:
        print(f"\n❌ خطا: {e}")
        import traceback
        traceback.print_exc()

    print_header("✨ خلاصه نهایی")
    print("\n📋 فایل‌های خروجی:")
    print("   - mapper_test.log (لاگ کامل)")
    print("   - *_raw_data.json (داده خام)")
    print("   - *_mapped_data.json (داده map شده)")

    print("\n💡 مراحل بعدی:")
    print("   1. فایل‌های JSON رو باز کن و بررسی کن")
    print("   2. ببین کدوم فیلدها گم می‌شن")
    print("   3. mapper_test.log رو برای جزئیات بررسی کن")
    print("\n" + "=" * 100 + "\n")


if __name__ == "__main__":
    main()
    