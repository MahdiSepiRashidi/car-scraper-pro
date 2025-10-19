"""
تست نهایی و کامل - پاک کردن دیتا و اسکرپ کامل از هر 3 پلتفرم
اجرا: python final_complete_test.py
"""
import os
import sys

import django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.development')
django.setup()

import subprocess

from django.db.models import Avg, Count, Q

from apps.cars.models import Brand, Car, CarImage, CarModel
from apps.scrapers.models import Platform, RawCarData, ScrapingJob


def print_section(title):
    print("\n" + "=" * 80)
    print(f" {title}")
    print("=" * 80)


def clean_database():
    """پاک کردن کامل دیتابیس"""
    print_section("STEP 1: پاک کردن دیتابیس")

    print("\nحذف داده‌های قدیمی...")

    # حذف به ترتیب درست (به خاطر foreign keys)
    deleted_images = CarImage.objects.all().delete()[0]
    deleted_cars = Car.objects.all().delete()[0]
    deleted_raw = RawCarData.objects.all().delete()[0]
    deleted_jobs = ScrapingJob.objects.all().delete()[0]
    deleted_models = CarModel.objects.all().delete()[0]
    deleted_brands = Brand.objects.all().delete()[0]

    print(f"  - CarImage: {deleted_images} حذف شد")
    print(f"  - Car: {deleted_cars} حذف شد")
    print(f"  - RawCarData: {deleted_raw} حذف شد")
    print(f"  - ScrapingJob: {deleted_jobs} حذف شد")
    print(f"  - CarModel: {deleted_models} حذف شد")
    print(f"  - Brand: {deleted_brands} حذف شد")

    print("\n[OK] دیتابیس پاک شد")


def run_scraper(platform_name, pages=2, cars_per_page=5):
    """اجرای اسکرپر"""
    print_section(f"STEP 2: اجرای اسکرپر {platform_name}")

    print(f"\nدر حال اسکرپ {pages} صفحه با حداکثر {cars_per_page} ماشین در هر صفحه...\n")

    try:
        # Import scraper classes
        from apps.scrapers.services.base_scraper import ScrapingConfig
        from apps.scrapers.services.dubizzle_scraper import DubizzleScraper
        from apps.scrapers.services.opensooq_scraper import OpenSooqScraper
        from apps.scrapers.services.sooqcars_scraper import SooqCarsScraper

        # Select scraper
        if platform_name.lower() == 'dubizzle':
            scraper_class = DubizzleScraper
            base_url = 'https://www.dubizzle.com.om/en/vehicles/cars-for-sale/'
        elif platform_name.lower() == 'opensooq':
            scraper_class = OpenSooqScraper
            base_url = 'https://om.opensooq.com/en/cars/cars-for-sale'
        elif platform_name.lower() == 'sooqcars':
            scraper_class = SooqCarsScraper
            base_url = 'https://app.sooq-cars.com/api/v2/ready-car/filters' #TODO: was this a typo?

        else:
            print(f"[ERROR] پلتفرم ناشناخته: {platform_name}")
            return False

        # Create config
        config = ScrapingConfig(
            platform_name=platform_name,
            base_url=base_url,
            max_pages=pages,
            max_cars_per_page=cars_per_page,
            delay_between_requests=1.0
        )

        # Create and run scraper
        scraper = scraper_class(config)
        result = scraper.run_scraping()

        # Print results
        print(f"\nنتیجه:")
        print(f"  - Cars found: {result.cars_found}")
        print(f"  - Cars saved: {result.cars_saved}")
        print(f"  - Duration: {result.duration:.1f}s")

        return result.cars_saved > 0

    except Exception as e:
        print(f"[ERROR] خطا در اجرای {platform_name}: {e}")
        import traceback
        traceback.print_exc()
        return False


def analyze_results():
    """تحلیل نتایج"""
    print_section("STEP 3: تحلیل نتایج")

    # آمار کلی
    total_raw = RawCarData.objects.count()
    total_cars = Car.objects.count()
    total_brands = Brand.objects.count()
    total_models = CarModel.objects.count()

    print(f"\nآمار کلی:")
    print(f"  - RawCarData: {total_raw}")
    print(f"  - Cars: {total_cars}")
    print(f"  - Brands: {total_brands}")
    print(f"  - Models: {total_models}")

    if total_raw > 0:
        conversion_rate = (total_cars / total_raw) * 100
        print(f"  - نرخ تبدیل: {conversion_rate:.1f}%")

    # آمار به تفکیک پلتفرم
    print(f"\nآمار به تفکیک پلتفرم:")
    for platform in Platform.objects.all():
        raw_count = RawCarData.objects.filter(platform=platform).count()
        car_count = Car.objects.filter(platform=platform).count()
        print(f"  - {platform.name}:")
        print(f"      RawCarData: {raw_count}")
        print(f"      Cars: {car_count}")
        if raw_count > 0:
            rate = (car_count / raw_count) * 100
            print(f"      Conversion: {rate:.1f}%")


def check_data_quality():
    """بررسی کیفیت داده‌ها"""
    print_section("STEP 4: بررسی کیفیت داده‌ها")

    total_cars = Car.objects.count()

    if total_cars == 0:
        print("\n[ERROR] هیچ ماشینی در دیتابیس نیست!")
        return

    # بررسی فیلدهای ضروری
    print(f"\nبررسی فیلدهای ضروری ({total_cars} ماشین):")

    fields_to_check = {
        'title': Car.objects.exclude(Q(title__isnull=True) | Q(title='')).count(),
        'brand': Car.objects.filter(brand__isnull=False).count(),
        'model': Car.objects.filter(model__isnull=False).count(),
        'year': Car.objects.filter(year__isnull=False).count(),
        'price': Car.objects.filter(price__isnull=False).count(),
        'currency': Car.objects.exclude(Q(currency__isnull=True) | Q(currency='')).count(),
        'location': Car.objects.exclude(Q(location__isnull=True) | Q(location='')).count(),
        'mileage': Car.objects.filter(mileage__isnull=False).count(),
        'fuel_type': Car.objects.exclude(Q(fuel_type__isnull=True) | Q(fuel_type='')).count(),
    }

    for field, count in fields_to_check.items():
        percentage = (count / total_cars) * 100
        status = "[OK]" if percentage >= 80 else "[WARNING]" if percentage >= 50 else "[ERROR]"
        print(f"  {status} {field}: {count}/{total_cars} ({percentage:.1f}%)")

    # بررسی تصاویر
    cars_with_images = Car.objects.filter(images__isnull=False).count()
    img_percentage = (cars_with_images / total_cars) * 100
    print(f"\n  تصاویر: {cars_with_images}/{total_cars} ({img_percentage:.1f}%)")

    # میانگین کیفیت
    avg_quality = Car.objects.aggregate(Avg('data_quality_score'))['data_quality_score__avg']
    if avg_quality:
        print(f"\n  میانگین امتیاز کیفیت: {avg_quality:.2f}/1.0")


def show_sample_data():
    """نمایش نمونه داده"""
    print_section("STEP 5: نمونه داده‌ها")

    # نمایش 3 ماشین از هر پلتفرم
    for platform in Platform.objects.all():
        cars = Car.objects.filter(platform=platform)[:3]

        if cars.exists():
            print(f"\n{platform.name} - نمونه‌ها:")
            for car in cars:
                print(f"\n  ID: {car.id}")
                print(f"  Title: {car.title[:60]}")
                print(f"  Brand/Model: {car.brand.name if car.brand else 'N/A'} {car.model.name if car.model else 'N/A'}")
                print(f"  Year: {car.year}")
                print(f"  Price: {car.price} {car.currency}")
                print(f"  Mileage: {car.mileage if car.mileage else 'N/A'}")
                print(f"  Location: {car.location if car.location else 'N/A'}")
                print(f"  Quality Score: {car.data_quality_score}")


def main():
    """اجرای تست کامل"""
    print("\n" + "=" * 80)
    print(" تست کامل سیستم اسکرپ - همه پلتفرم‌ها")
    print("=" * 80)

    try:
        # 1. پاک کردن دیتابیس
        clean_database()

        # 2. اجرای اسکرپرها
        platforms_to_test = [
            # ('Dubizzle', 2, 5),   # 2 صفحه، 5 ماشین در صفحه
            # ('OpenSooq', 2, 5),   # 2 صفحه، 5 ماشین در صفحه
            ('SooqCars', 2, 5),   # 2 صفحه، 5 ماشین در صفحه
        ]

        for platform_name, pages, cars_per_page in platforms_to_test:
            success = run_scraper(platform_name, pages, cars_per_page)
            if not success:
                print(f"\n[WARNING] اسکرپر {platform_name} با مشکل مواجه شد")

        # 3. تحلیل نتایج
        analyze_results()

        # 4. بررسی کیفیت
        check_data_quality()

        # 5. نمایش نمونه
        show_sample_data()

        # نتیجه نهایی
        print_section("نتیجه نهایی")

        total_cars = Car.objects.count()
        total_raw = RawCarData.objects.count()

        if total_cars >= 20:  # انتظار داریم حداقل 20 ماشین داشته باشیم
            print("\n[SUCCESS] تست با موفقیت انجام شد!")
            print(f"  - {total_raw} RawCarData")
            print(f"  - {total_cars} Cars")

            if total_raw > 0:
                rate = (total_cars / total_raw) * 100
                if rate >= 70:
                    print(f"  - نرخ تبدیل عالی: {rate:.1f}%")
                else:
                    print(f"  - نرخ تبدیل: {rate:.1f}% (باید بالاتر از 70% باشه)")
        else:
            print("\n[WARNING] تعداد ماشین‌های ذخیره شده کمتر از حد انتظار است")
            print(f"  - انتظار: حداقل 20 ماشین")
            print(f"  - واقعیت: {total_cars} ماشین")

        print("\n" + "=" * 80)

    except KeyboardInterrupt:
        print("\n\n[CANCELLED] تست توسط کاربر لغو شد")
    except Exception as e:
        print(f"\n\n[ERROR] خطا در اجرای تست: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()
