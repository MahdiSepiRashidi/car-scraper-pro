"""
تست فقط extraction - بدون ذخیره
python test_extraction.py
"""

import os
import sys
import django
import logging
import json

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.development')
django.setup()

from apps.scrapers.services.dubizzle_scraper import DubizzleScraper
from apps.scrapers.services.base_scraper import ScrapingConfig

# تنظیم logging
logging.basicConfig(
    level=logging.INFO,
    format='%(levelname)s - %(message)s'
)


def test_extraction():
    print("\n" + "=" * 80)
    print("TEST EXTRACTION ONLY")
    print("=" * 80)

    # ساخت scraper
    config = ScrapingConfig(
        platform_name='Dubizzle',
        base_url='https://www.dubizzle.com.om/en/vehicles/cars-for-sale/',
        max_pages=1,
        max_cars_per_page=1,
    )

    scraper = DubizzleScraper(config)

    try:
        # Initialize
        print("\nInitializing scraper...")
        scraper.initialize()
        print("OK")

        # گرفتن URLs
        print("\nGetting listing URLs...")
        urls = scraper.extract_listing_urls(1)
        print(f"Found {len(urls)} URLs")

        if not urls:
            print("ERROR: No URLs found!")
            return

        # تست اولین URL
        test_url = urls[0]
        print(f"\nTesting URL: {test_url}")

        # Extraction
        print("\nExtracting data...")
        car_data = scraper.extract_car_data(test_url)

        if not car_data:
            print("\nERROR: No data extracted!")
            return

        # نمایش نتایج
        print("\n" + "=" * 80)
        print("EXTRACTION RESULTS")
        print("=" * 80)

        print(f"\nTotal fields: {len(car_data)}")
        print(f"\nAll keys:")
        for key in sorted(car_data.keys()):
            print(f"  - {key}")

        print(f"\nImportant fields:")
        important = ['title', 'brand', 'model', 'year', 'price', 'currency',
                     'mileage', 'fuel_type', 'location', 'external_id']

        for field in important:
            value = car_data.get(field)
            status = "OK" if value else "MISSING"
            print(f"  [{status}] {field}: {value}")

        # ذخیره در JSON
        output_file = 'extracted_data.json'
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(car_data, f, indent=2, ensure_ascii=False, default=str)

        print(f"\nData saved to: {output_file}")

        # خلاصه
        print("\n" + "=" * 80)
        print("SUMMARY")
        print("=" * 80)

        has_title = bool(car_data.get('title'))
        has_brand = bool(car_data.get('brand'))
        has_price = bool(car_data.get('price'))
        has_external_id = bool(car_data.get('external_id'))

        if has_title and has_brand and has_price and has_external_id:
            print("\nSUCCESS! All critical fields present")
            print("This data CAN be saved to database")
        else:
            print("\nWARNING! Some critical fields missing:")
            if not has_title:
                print("  - title is missing")
            if not has_brand:
                print("  - brand is missing")
            if not has_price:
                print("  - price is missing")
            if not has_external_id:
                print("  - external_id is missing")
            print("\nThis data CANNOT be processed properly")

    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()

    finally:
        print("\nCleaning up...")
        scraper.cleanup()
        print("Done")

    print("\n" + "=" * 80 + "\n")


if __name__ == "__main__":
    test_extraction()