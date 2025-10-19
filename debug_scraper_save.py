"""
Debug script to find why data is not being saved.
Run: python debug_scraper_save.py
"""

import os
import sys
import django

# Setup Django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.development')
django.setup()

from apps.scrapers.services.dubizzle_scraper import DubizzleScraper
from apps.scrapers.services.base_scraper import ScrapingConfig
from apps.scrapers.models import Platform, RawCarData
from apps.cars.models import Car
import logging

# Setup logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


def debug_single_car_extraction():
    """Test extracting and saving a single car."""
    print("\n" + "=" * 60)
    print("🔍 DEBUG: Testing Single Car Extraction & Save")
    print("=" * 60)

    # Step 1: Create scraper
    print("\n1️⃣ Creating Dubizzle scraper...")
    config = ScrapingConfig(
        platform_name='Dubizzle',
        base_url='https://www.dubizzle.com.om/en/vehicles/cars-for-sale/',
        max_pages=1,
        max_cars_per_page=1,
        delay_between_requests=1.0
    )

    scraper = DubizzleScraper(config)

    try:
        # Step 2: Initialize
        print("2️⃣ Initializing scraper...")
        scraper.initialize()
        print("✅ Scraper initialized")

        # Step 3: Extract listing URLs
        print("\n3️⃣ Extracting listing URLs from page 1...")
        listing_urls = scraper.extract_listing_urls(1)
        print(f"✅ Found {len(listing_urls)} listings")

        if not listing_urls:
            print("❌ No listings found!")
            return

        # Step 4: Extract car data from first listing
        test_url = listing_urls[0]
        print(f"\n4️⃣ Extracting data from: {test_url[:80]}...")

        car_data = scraper.extract_car_data(test_url)

        if not car_data:
            print("❌ No data extracted!")
            return

        print(f"✅ Data extracted successfully!")
        print("\n📋 Extracted Data:")
        print("-" * 60)
        for key, value in car_data.items():
            if key not in ['images', 'description']:  # Skip long fields
                print(f"  {key}: {value}")
        print("-" * 60)

        # Step 5: Check Platform
        print("\n5️⃣ Checking Platform in database...")
        platform = Platform.objects.filter(name='Dubizzle').first()
        if platform:
            print(f"✅ Platform found: {platform.name} (ID: {platform.id})")
        else:
            print("⚠️  Platform not found, will be created")
            scraper._setup_platform_from_db()
            platform = scraper.platform
            print(f"✅ Platform created: {platform.name} (ID: {platform.id})")

        # Step 6: Try to save raw data manually
        print("\n6️⃣ Testing manual save to RawCarData...")

        try:
            # Check if external_id exists
            external_id = car_data.get('external_id', 'test_id')
            print(f"  External ID: {external_id}")

            # Try to create RawCarData
            raw_data = RawCarData(
                platform=platform,
                external_id=external_id,
                listing_url=car_data.get('listing_url', test_url),
                raw_data=car_data,
                extracted_fields=car_data
            )

            raw_data.save()
            print(f"✅ RawCarData saved successfully! ID: {raw_data.id}")

            # Check if it triggers auto-processing
            print("\n7️⃣ Checking if auto-processing triggered...")
            import time
            time.sleep(2)  # Wait for processing

            raw_data.refresh_from_db()
            print(f"  is_processed: {raw_data.is_processed}")
            print(f"  processing_errors: {raw_data.processing_errors}")

            # Check if Car was created
            cars_count = Car.objects.filter(platform=platform).count()
            print(f"\n8️⃣ Cars in database for Dubizzle: {cars_count}")

            if cars_count > 0:
                last_car = Car.objects.filter(platform=platform).latest('created_at')
                print(f"✅ Last car created:")
                print(f"  ID: {last_car.id}")
                print(f"  Title: {last_car.title}")
                print(f"  Brand: {last_car.brand.name if last_car.brand else 'N/A'}")
                print(f"  Model: {last_car.model.name if last_car.model else 'N/A'}")
                print(f"  Price: {last_car.price} {last_car.currency}")
            else:
                print("❌ No Car created from RawCarData!")
                print("\n🔍 Checking processing errors...")
                if raw_data.processing_errors:
                    for error in raw_data.processing_errors:
                        print(f"  ❌ {error}")

        except Exception as e:
            print(f"❌ Error saving RawCarData: {e}")
            import traceback
            traceback.print_exc()

    except Exception as e:
        print(f"\n❌ Error during debug: {e}")
        import traceback
        traceback.print_exc()

    finally:
        print("\n9️⃣ Cleaning up...")
        scraper.cleanup()
        print("✅ Cleanup complete")


def check_database_state():
    """Check current database state."""
    print("\n" + "=" * 60)
    print("📊 Current Database State")
    print("=" * 60)

    platforms = Platform.objects.all()
    print(f"\n Platforms: {platforms.count()}")
    for p in platforms:
        print(f"   - {p.name}: Active={p.is_active}")

    raw_data_count = RawCarData.objects.count()
    print(f"\n📦 RawCarData records: {raw_data_count}")

    if raw_data_count > 0:
        recent_raw = RawCarData.objects.order_by('-created_at')[:5]
        print("   Recent RawCarData:")
        for rd in recent_raw:
            print(f"   - ID: {rd.id}, Platform: {rd.platform.name}, Processed: {rd.is_processed}")

    cars_count = Car.objects.count()
    print(f"\n🚗 Car records: {cars_count}")

    if cars_count > 0:
        recent_cars = Car.objects.order_by('-created_at')[:5]
        print("   Recent Cars:")
        for car in recent_cars:
            print(
                f"   - ID: {car.id}, {car.brand.name if car.brand else 'N/A'} {car.model.name if car.model else 'N/A'} ({car.year})")


if __name__ == "__main__":
    print("\n🚀 Starting Scraper Save Debug")
    print("=" * 60)

    # Check database first
    check_database_state()

    # Test extraction and save
    debug_single_car_extraction()

    # Check database after
    check_database_state()

    print("\n" + "=" * 60)
    print("✨ Debug Complete!")
    print("=" * 60)