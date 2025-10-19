"""
اسکریپت چک سریع برای یافتن مشکلات
python quick_check.py
"""

import os
import sys
import django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.development')
django.setup()

from apps.scrapers.models import Platform, ScrapingJob, RawCarData
from apps.cars.models import Car, Brand, CarModel
from django.db.models import Count, Q
from datetime import datetime, timedelta


def print_status(status, message):
    """چاپ پیام با وضعیت"""
    symbols = {
        'ok': '✅',
        'warning': '⚠️',
        'error': '❌',
        'info': 'ℹ️'
    }
    print(f"{symbols.get(status, '•')} {message}")


def check_database_connection():
    """چک اتصال دیتابیس"""
    print("\n" + "=" * 80)
    print("🔌 چک اتصال دیتابیس")
    print("=" * 80)

    try:
        Platform.objects.count()
        print_status('ok', "اتصال به دیتابیس موفق")
        return True
    except Exception as e:
        print_status('error', f"خطا در اتصال: {e}")
        return False


def check_platforms():
    """چک platformها"""
    print("\n" + "=" * 80)
    print("🏢 چک Platformها")
    print("=" * 80)

    platforms = Platform.objects.all()
    print_status('info', f"تعداد کل: {platforms.count()}")

    if platforms.count() == 0:
        print_status('error', "هیچ Platform موجود نیست!")
        print("   راه حل: python manage.py create_platforms")
        return False

    for p in platforms:
        status = 'ok' if p.is_active else 'warning'
        print_status(status, f"{p.name}: Active={p.is_active}, ID={p.id}")

    return True


def check_raw_data():
    """چک RawCarData"""
    print("\n" + "=" * 80)
    print("📦 چک RawCarData")
    print("=" * 80)

    total = RawCarData.objects.count()
    print_status('info', f"تعداد کل: {total}")

    if total == 0:
        print_status('warning', "هیچ RawCarData موجود نیست")
        print("   اسکریپر هنوز اجرا نشده")
        return False

    # چک processed/unprocessed
    processed = RawCarData.objects.filter(is_processed=True).count()
    unprocessed = RawCarData.objects.filter(is_processed=False).count()

    print_status('info', f"Processed: {processed}")
    print_status('info', f"Unprocessed: {unprocessed}")

    if unprocessed > 0:
        print_status('warning', f"{unprocessed} رکورد پردازش نشده!")

        # نمایش چند رکورد
        print("\n   🔍 نمونه رکوردهای پردازش نشده:")
        samples = RawCarData.objects.filter(is_processed=False)[:3]
        for rd in samples:
            print(f"      - ID: {rd.id}, ExtID: {rd.external_id}, Errors: {len(rd.processing_errors or [])}")
            if rd.processing_errors:
                for error in rd.processing_errors[:2]:
                    print(f"         Error: {error}")

    # چک 24 ساعت اخیر
    yesterday = datetime.now() - timedelta(hours=24)
    recent = RawCarData.objects.filter(created_at__gte=yesterday).count()
    print_status('info', f"24 ساعت اخیر: {recent} رکورد")

    return True


def check_cars():
    """چک Cars"""
    print("\n" + "=" * 80)
    print("🚗 چک Cars")
    print("=" * 80)

    total = Car.objects.count()
    print_status('info', f"تعداد کل: {total}")

    if total == 0:
        print_status('error', "هیچ Car موجود نیست!")
        print("   مشکل: RawCarData به Car تبدیل نمیشه")
        return False

    # چک available/unavailable
    available = Car.objects.filter(is_available=True).count()
    print_status('info', f"Available: {available}")

    # چک با قیمت
    with_price = Car.objects.filter(price__isnull=False, price__gt=0).count()
    print_status('info', f"با قیمت: {with_price}")

    # چک با عکس
    with_images = Car.objects.filter(images__isnull=False).exclude(images='').count()
    print_status('info', f"با عکس: {with_images}")

    # چک quality score
    high_quality = Car.objects.filter(data_quality_score__gte=70).count()
    print_status('info', f"Quality ≥70: {high_quality}")

    # چک 24 ساعت اخیر
    yesterday = datetime.now() - timedelta(hours=24)
    recent = Car.objects.filter(created_at__gte=yesterday).count()
    print_status('info', f"24 ساعت اخیر: {recent} ماشین")

    if recent == 0:
        print_status('warning', "هیچ ماشینی در 24 ساعت اخیر اضافه نشده!")

    return True


def check_brands_models():
    """چک Brands و Models"""
    print("\n" + "=" * 80)
    print("🏭 چک Brands & Models")
    print("=" * 80)

    brands = Brand.objects.count()
    models = CarModel.objects.count()

    print_status('info', f"Brands: {brands}")
    print_status('info', f"Models: {models}")

    if brands == 0:
        print_status('error', "هیچ Brand موجود نیست!")
        return False

    # Top brands
    print("\n   🏆 Top 5 Brands:")
    top_brands = Brand.objects.annotate(
        car_count=Count('car')
    ).order_by('-car_count')[:5]

    for brand in top_brands:
        print(f"      - {brand.name}: {brand.car_count} cars")

    return True


def check_scraping_jobs():
    """چک Scraping Jobs"""
    print("\n" + "=" * 80)
    print("⚙️ چک Scraping Jobs")
    print("=" * 80)

    total = ScrapingJob.objects.count()
    print_status('info', f"تعداد کل: {total}")

    if total == 0:
        print_status('warning', "هیچ Scraping Job موجود نیست")
        return True

    # چک statusها
    completed = ScrapingJob.objects.filter(status='completed').count()
    failed = ScrapingJob.objects.filter(status='failed').count()
    running = ScrapingJob.objects.filter(status='processing').count()

    print_status('info', f"Completed: {completed}")
    print_status('info', f"Failed: {failed}")
    print_status('info', f"Running: {running}")

    if failed > 0:
        print_status('warning', f"{failed} job ناموفق!")

        # نمایش آخرین failedها
        print("\n   🔍 آخرین Failedها:")
        failed_jobs = ScrapingJob.objects.filter(status='failed').order_by('-created_at')[:3]
        for job in failed_jobs:
            print(f"      - ID: {job.id}, Platform: {job.platform.name}")
            print(f"        Error: {job.error_message[:100] if job.error_message else 'None'}")

    return True


def check_data_flow():
    """چک جریان داده از RawCarData به Car"""
    print("\n" + "=" * 80)
    print("🔄 چک Data Flow")
    print("=" * 80)

    raw_count = RawCarData.objects.count()
    car_count = Car.objects.count()

    if raw_count == 0:
        print_status('warning', "هیچ RawCarData موجود نیست")
        return True

    conversion_rate = (car_count / raw_count * 100) if raw_count > 0 else 0

    print(f"\n   RawCarData → Car Conversion:")
    print(f"      RawCarData: {raw_count}")
    print(f"      Cars: {car_count}")
    print(f"      Rate: {conversion_rate:.1f}%")

    if conversion_rate < 50:
        print_status('error', f"نرخ تبدیل خیلی پایینه! ({conversion_rate:.1f}%)")
        print("   مشکل احتمالی:")
        print("      - auto-processing کار نمی‌کنه")
        print("      - validation error داره")
        print("      - brand/model پیدا نمیشه")
    elif conversion_rate < 80:
        print_status('warning', f"نرخ تبدیل متوسطه ({conversion_rate:.1f}%)")
    else:
        print_status('ok', f"نرخ تبدیل خوبه ({conversion_rate:.1f}%)")

    return True


def check_file_structure():
    """چک ساختار فایل‌ها"""
    print("\n" + "=" * 80)
    print("📁 چک ساختار فایل‌ها")
    print("=" * 80)

    critical_files = {
        'apps/scrapers/services/base_scraper.py': 'BaseScraper',
        'apps/scrapers/services/dubizzle_scraper.py': 'DubizzleScraper',
        'apps/scrapers/services/opensooq_scraper.py': 'OpenSooqScraper',
        'apps/scrapers/services/sooqcars_scraper.py': 'SooqCarsScraper',
        'apps/cars/services/car_data_processor.py': 'CarDataProcessor',
        'apps/scrapers/mappers/base_mapper.py': 'BaseFieldMapper',
        'apps/scrapers/mappers/dubizzle_mapper.py': 'DubizzleFieldMapper',
    }

    all_exist = True
    for filepath, name in critical_files.items():
        if os.path.exists(filepath):
            print_status('ok', f"{name}")
        else:
            print_status('error', f"{name} - فایل موجود نیست!")
            all_exist = False

    return all_exist


def provide_recommendations():
    """ارائه پیشنهادات"""
    print("\n" + "=" * 80)
    print("💡 پیشنهادات")
    print("=" * 80)

    raw_count = RawCarData.objects.count()
    car_count = Car.objects.count()
    unprocessed = RawCarData.objects.filter(is_processed=False).count()

    if raw_count == 0:
        print("\n📌 برای شروع:")
        print("   python manage.py test_scraper dubizzle --pages 1 --save")

    elif unprocessed > 0:
        print("\n📌 برای پردازش رکوردهای باقیمانده:")
        print("   python manage.py process_raw_data")
        print("\n📌 برای دیباگ:")
        print("   python test_full_flow_with_logs.py")

    elif car_count < raw_count * 0.5:
        print("\n📌 مشکل در تبدیل داده:")
        print("   1. چک کن validation errorها چیه:")
        print("      python manage.py shell")
        print("      >>> from apps.scrapers.models import RawCarData")
        print("      >>> RawCarData.objects.filter(is_processed=False).first().processing_errors")
        print("\n   2. اجرای دیباگ کامل:")
        print("      python test_full_flow_with_logs.py")

    else:
        print("\n📌 برای بهبود سرعت:")
        print("   1. کاهش delay_between_requests در config")
        print("   2. استفاده از concurrent processing")
        print("   3. بهینه‌سازی کوئری‌های دیتابیس")

    print("\n📌 برای تست mapperها:")
    print("   python test_mapper_comparison.py")


def main():
    """اجرای همه چک‌ها"""
    print("\n")
    print("╔" + "=" * 78 + "╗")
    print("║" + " " * 25 + "🔍 QUICK CHECK 🔍" + " " * 36 + "║")
    print("╚" + "=" * 78 + "╝")

    checks = [
        ("Database Connection", check_database_connection),
        ("Platforms", check_platforms),
        ("File Structure", check_file_structure),
        ("RawCarData", check_raw_data),
        ("Cars", check_cars),
        ("Brands & Models", check_brands_models),
        ("Scraping Jobs", check_scraping_jobs),
        ("Data Flow", check_data_flow),
    ]

    results = {}

    for name, check_func in checks:
        try:
            result = check_func()
            results[name] = result
        except Exception as e:
            print_status('error', f"خطا در {name}: {e}")
            results[name] = False

    # خلاصه نهایی
    print("\n" + "=" * 80)
    print("📊 خلاصه نهایی")
    print("=" * 80)

    passed = sum(1 for v in results.values() if v)
    total = len(results)

    print(f"\n✅ موفق: {passed}/{total}")
    print(f"❌ ناموفق: {total - passed}/{total}")

    if passed == total:
        print_status('ok', "همه چیز به نظر خوب کار می‌کنه!")
    else:
        print_status('warning', "چند مشکل پیدا شد، بررسی کن")

        failed = [name for name, result in results.items() if not result]
        print(f"\n   مشکلات:")
        for name in failed:
            print(f"      - {name}")

    # پیشنهادات
    provide_recommendations()

    print("\n" + "=" * 80 + "\n")


if __name__ == "__main__":
    main()