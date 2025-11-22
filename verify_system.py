import os
import sys
import django
import requests
from django.conf import settings
from django.db import connection

# Setup Django environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.production')
django.setup()

from apps.scrapers.models import Platform
from apps.cars.models import Car

def check_database():
    print("Checking Database Connection...", end=" ")
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        print("✅ OK")
        return True
    except Exception as e:
        print(f"❌ FAILED: {e}")
        return False

def check_scrapers():
    print("\nChecking Scraper Configuration:")
    platforms = ['dubizzle', 'opensooq', 'sooqcars']
    all_ok = True
    
    for p_name in platforms:
        try:
            platform = Platform.objects.get(name__iexact=p_name)
            print(f"  - {p_name}: ✅ Found (Active: {platform.is_active})")
        except Platform.DoesNotExist:
            print(f"  - {p_name}: ❌ MISSING in DB")
            all_ok = False
            
    return all_ok

def check_api_endpoints():
    print("\nChecking Critical API Endpoints (Local):")
    base_url = "http://localhost:8000"
    endpoints = [
        "/health/",
        "/api/v1/landing/wizard/makes",
        "/api/v1/landing/wizard/body-types",
    ]
    
    all_ok = True
    for endpoint in endpoints:
        url = f"{base_url}{endpoint}"
        try:
            # We use a short timeout because we just want to know if it's reachable
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                print(f"  - {endpoint}: ✅ 200 OK")
            else:
                print(f"  - {endpoint}: ❌ {response.status_code}")
                all_ok = False
        except Exception as e:
            print(f"  - {endpoint}: ❌ Failed ({e})")
            all_ok = False
            
    return all_ok

if __name__ == "__main__":
    print("=== SYSTEM VERIFICATION ===")
    db_ok = check_database()
    scrapers_ok = check_scrapers()
    # api_ok = check_api_endpoints() # Skip API check if running in isolation without server
    
    if db_ok and scrapers_ok:
        print("\n✅ SYSTEM LOOKS GOOD")
        sys.exit(0)
    else:
        print("\n❌ SYSTEM HAS ISSUES")
        sys.exit(1)
