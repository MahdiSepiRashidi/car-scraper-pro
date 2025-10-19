import json
from datetime import datetime
import sys
from decimal import Decimal

from django.db import transaction

from apps.cars.models import BodyType, Brand, Car, CarModel
from apps.scrapers.models import Platform

with open("main.car.json") as f:
    car_listings = json.load(f)

# Assume we have a Platform instance for this source
platform, _ = Platform.objects.get_or_create(name="opensooq")


def get_or_create_brand(name):
    if not name:
        return None
    name = name.strip()
    brand = Brand.objects.filter(name__iexact=name).first()
    if brand:
        return brand
    return Brand.objects.create(name=name)


def get_or_create_model(name, brand):
    if not name or not brand:
        return None
    name = name.strip()
    model = CarModel.objects.filter(name__iexact=name, brand=brand).first()
    if model:
        return model
    return CarModel.objects.create(name=name, brand=brand)


def get_or_create_body_type(name):
    if not name:
        return None
    name = name.strip()
    body_type = BodyType.objects.filter(name__iexact=name).first()
    if body_type:
        return body_type
    return BodyType.objects.create(name=name)


@transaction.atomic
def import_cars(car_list):
    total = len(car_list)
    counter = 0

    for item in car_list:
        sys.stdout.flush()
        brand_name = item.get("car_make")
        model_name = item.get("model")
        body_type_name = item.get("body_type")

        brand = get_or_create_brand(brand_name) if brand_name else None
        model = get_or_create_model(model_name, brand) if model_name and brand else None
        body_type = get_or_create_body_type(body_type_name)

        # Mileage: take max if exists
        kilometers = item.get("kilometers", {})
        if kilometers:
            mileage = kilometers.get("max") or kilometers.get("min")
        else:
            mileage=0

        price_data = item.get("price", {})
        price_amount = Decimal(price_data.get("amount") or 0)
        currency = price_data.get("currency") or "OMR"

        # Convert posted_at from ISO format
        posted_at_str = item.get("posted_at", {}).get("$date")
        posted_at = (
            datetime.fromisoformat(posted_at_str.replace("Z", "+00:00"))
            if posted_at_str
            else datetime.now()
        )

        # Create or update Car
        Car.objects.update_or_create(
            platform=platform,
            external_id=item.get("id"),
            defaults={
                "listing_url": item.get("url", ""),
                "title": f"{brand_name or ''} {model_name or ''}".strip(),
                "description": item.get("description") or "",
                "brand": brand,
                "model": model,
                "year": item.get("year"),
                "price": price_amount,
                "currency": currency,
                "is_negotiable": True,  # default True if not provided
                "mileage": mileage,
                "fuel_type": (item.get("fuel") or "").lower(),
                "transmission": (item.get("transmission") or "").lower(),
                "engine_size": None,  # can parse engine_size_cc if needed
                "body_type": body_type,
                "condition": (item.get("condition") or "").lower(),
                "color": item.get("exterior_color") or "",
                "number_of_seats": item.get("number_of_seats"),
                "location": item.get("city") or "",
                "city": item.get("neighborhood") or "",
                "posted_at": posted_at,
                "scraped_at": datetime.fromisoformat(
                    item.get("scraped_at", {})
                    .get("$date", datetime.now().isoformat())
                    .replace("Z", "+00:00")
                ),
                "is_available": item.get("is_available", True),
                "images": [],  
                "main_image_url": "",
            },
        )
        counter+=1
        print(f"{counter} car(s) imported from {total}")


def main():
    print("Importing Cars from Mongo")
    print("This might take a little longer than excpected")
    import_cars(car_listings)
    print("Importing Cars from Mongo")
