#!/usr/bin/env python
"""
Update Body Types from Dictionary

This script updates all car body_types in the database using the car-dictionary.json
mapping. It connects directly to PostgreSQL via Docker for efficient bulk updates.

Usage:
    python update_body_types_from_dict.py
    
Or via Docker:
    docker-compose exec web python update_body_types_from_dict.py
"""

import os
import sys
import django
import json
from pathlib import Path

# Setup Django
sys.path.insert(0, str(Path(__file__).parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.development')
django.setup()

from django.db import connection, transaction
from apps.cars.models import Car, BodyType


def load_dictionary():
    """Load the car dictionary JSON file."""
    dict_path = Path(__file__).parent / 'car-dictionary.json'
    
    if not dict_path.exists():
        raise FileNotFoundError(f"Dictionary not found at {dict_path}")
    
    with open(dict_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def normalize_name(name):
    """Normalize brand/model names for matching."""
    if not name:
        return ""
    return name.lower().strip().replace('-', ' ').replace('_', ' ')


def build_body_type_mapping(dictionary):
    """Build a mapping of (brand, model) -> body_type."""
    mapping = {}
    
    for brand_entry in dictionary:
        brand_name = normalize_name(brand_entry.get('car_make', ''))
        
        for model_entry in brand_entry.get('models', []):
            model_name = normalize_name(model_entry.get('model', ''))
            body_type = model_entry.get('body_type', '').lower().strip()
            
            if brand_name and model_name and body_type:
                key = (brand_name, model_name)
                mapping[key] = body_type
    
    return mapping


def get_or_create_body_type(body_type_name):
    """Get or create BodyType instance."""
    body_type, created = BodyType.objects.get_or_create(name=body_type_name)
    return body_type


def update_body_types_bulk():
    """Update all car body types using bulk operations."""
    print("=" * 80)
    print("UPDATING BODY TYPES FROM DICTIONARY")
    print("=" * 80)
    
    # Load dictionary and build mapping
    print("\n[1/5] Loading car dictionary...")
    dictionary = load_dictionary()
    mapping = build_body_type_mapping(dictionary)
    print(f"   ✓ Loaded {len(mapping)} brand+model combinations")
    
    # Get all cars with their brands and models
    print("\n[2/5] Fetching cars from database...")
    cars = Car.objects.select_related('brand', 'model', 'body_type').all()
    total_cars = cars.count()
    print(f"   ✓ Found {total_cars} cars in database")
    
    # Track statistics
    stats = {
        'total': total_cars,
        'updated': 0,
        'no_match': 0,
        'already_correct': 0,
        'errors': 0
    }
    
    # Prepare body type cache
    body_type_cache = {}
    
    print("\n[3/5] Processing cars...")
    batch_size = 1000
    cars_to_update = []
    
    for i, car in enumerate(cars.iterator(chunk_size=batch_size), 1):
        try:
            # Get normalized brand and model names
            brand_name = normalize_name(car.brand.name)
            model_name = normalize_name(car.model.name)
            key = (brand_name, model_name)
            
            # Look up body type in dictionary
            dict_body_type = mapping.get(key)
            
            if not dict_body_type:
                stats['no_match'] += 1
                if i % 100 == 0:
                    print(f"   ⚠ No match for: {car.brand.name} {car.model.name}")
                continue
            
            # Get or create BodyType instance
            if dict_body_type not in body_type_cache:
                body_type_cache[dict_body_type] = get_or_create_body_type(dict_body_type)
            
            body_type_obj = body_type_cache[dict_body_type]
            
            # Check if update is needed
            if car.body_type and car.body_type.name == dict_body_type:
                stats['already_correct'] += 1
                continue
            
            # Update car body type
            car.body_type = body_type_obj
            cars_to_update.append(car)
            stats['updated'] += 1
            
            # Bulk update every batch_size cars
            if len(cars_to_update) >= batch_size:
                Car.objects.bulk_update(cars_to_update, ['body_type'], batch_size=batch_size)
                print(f"   ✓ Updated {stats['updated']} cars so far...")
                cars_to_update = []
        
        except Exception as e:
            stats['errors'] += 1
            print(f"   ✗ Error processing car {car.id}: {e}")
    
    # Update remaining cars
    if cars_to_update:
        print("\n[4/5] Updating remaining cars...")
        Car.objects.bulk_update(cars_to_update, ['body_type'], batch_size=batch_size)
    
    # Print final statistics
    print("\n[5/5] Update complete!")
    print("\n" + "=" * 80)
    print("STATISTICS")
    print("=" * 80)
    print(f"Total cars:           {stats['total']:,}")
    print(f"Updated:              {stats['updated']:,}")
    print(f"Already correct:      {stats['already_correct']:,}")
    print(f"No match in dict:     {stats['no_match']:,}")
    print(f"Errors:               {stats['errors']:,}")
    print("=" * 80)
    
    return stats


def verify_updates():
    """Verify the updates by checking some sample cars."""
    print("\n" + "=" * 80)
    print("VERIFICATION")
    print("=" * 80)
    
    # Check body type distribution
    from django.db.models import Count
    
    body_type_counts = Car.objects.values('body_type__name').annotate(
        count=Count('id')
    ).order_by('-count')
    
    print("\nBody Type Distribution:")
    for item in body_type_counts[:10]:
        body_type_name = item['body_type__name'] or 'NULL'
        count = item['count']
        print(f"  {body_type_name:20s} {count:,}")
    
    # Sample some cars
    print("\nSample Cars:")
    sample_cars = Car.objects.select_related('brand', 'model', 'body_type')[:5]
    for car in sample_cars:
        body_type = car.body_type.name if car.body_type else 'NULL'
        print(f"  {car.brand.name} {car.model.name:20s} → {body_type}")
    
    print("=" * 80)


if __name__ == '__main__':
    try:
        print("\nStarting body type update process...\n")
        
        # Run the update
        stats = update_body_types_bulk()
        
        # Verify the results
        verify_updates()
        
        print("\n✓ Body type update completed successfully!\n")
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
