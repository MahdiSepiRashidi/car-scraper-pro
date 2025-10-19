"""
Fix duplicate brand names and normalize them in the database.
This script merges duplicate brands and updates all related cars.
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.production')
django.setup()

from django.db import transaction
from apps.cars.models import Brand, Car

# Brand normalization mapping
BRAND_NORMALIZATION = {
    # Mercedes variations -> canonical name
    'mercedes': 'mercedes-benz',
    'mercedes benz': 'mercedes-benz',
    'mercedes-benz': 'mercedes-benz',
    
    # Land Rover variations
    'rover': 'land-rover',
    'land rover': 'land-rover',
    'land-rover': 'land-rover',
    
    # Add more normalizations as needed
    'bmw': 'bmw',
    'toyota': 'toyota',
    'honda': 'honda',
    'nissan': 'nissan',
    'ford': 'ford',
    'chevrolet': 'chevrolet',
    'hyundai': 'hyundai',
    'kia': 'kia',
    'mazda': 'mazda',
    'volkswagen': 'volkswagen',
    'audi': 'audi',
    'lexus': 'lexus',
    'jeep': 'jeep',
    'dodge': 'dodge',
    'ram': 'ram',
    'gmc': 'gmc',
    'cadillac': 'cadillac',
    'infiniti': 'infiniti',
    'acura': 'acura',
    'volvo': 'volvo',
    'subaru': 'subaru',
    'mitsubishi': 'mitsubishi',
    'porsche': 'porsche',
    'jaguar': 'jaguar',
    'bentley': 'bentley',
    'rolls-royce': 'rolls-royce',
    'maserati': 'maserati',
    'ferrari': 'ferrari',
    'lamborghini': 'lamborghini',
    'aston-martin': 'aston-martin',
    'mclaren': 'mclaren',
    'bugatti': 'bugatti',
}

def normalize_brand_name(name):
    """Normalize brand name to canonical form."""
    if not name:
        return None
    
    # Convert to lowercase and strip
    normalized = name.lower().strip()
    
    # Replace spaces with hyphens
    normalized = normalized.replace(' ', '-')
    
    # Get canonical name from mapping
    return BRAND_NORMALIZATION.get(normalized, normalized)

@transaction.atomic
def merge_duplicate_brands():
    """Merge duplicate brand entries."""
    print("Starting brand normalization...")
    
    # Get all brands
    all_brands = Brand.objects.all()
    
    # Group brands by normalized name
    brand_groups = {}
    for brand in all_brands:
        canonical = normalize_brand_name(brand.name)
        if canonical not in brand_groups:
            brand_groups[canonical] = []
        brand_groups[canonical].append(brand)
    
    # Merge duplicates
    for canonical_name, brands in brand_groups.items():
        if len(brands) > 1:
            print(f"\nMerging {len(brands)} brands into '{canonical_name}':")
            for b in brands:
                print(f"  - {b.name} (ID: {b.id}, {b.cars.count()} cars)")
            
            # Keep the first brand as primary
            primary_brand = brands[0]
            primary_brand.name = canonical_name
            primary_brand.save()
            
            # Merge all others into primary
            for duplicate_brand in brands[1:]:
                # Update all cars to use primary brand
                Car.objects.filter(brand=duplicate_brand).update(brand=primary_brand)
                
                # Delete duplicate
                duplicate_brand.delete()
                print(f"  ✓ Merged {duplicate_brand.name} into {primary_brand.name}")
    
    print("\n✅ Brand normalization complete!")

if __name__ == '__main__':
    merge_duplicate_brands()
