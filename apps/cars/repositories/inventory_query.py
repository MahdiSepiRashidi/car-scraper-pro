from __future__ import annotations

from datetime import timedelta
from typing import Iterable

from django.db.models import Q, QuerySet
from django.utils import timezone

OMANI_CITIES = ["muscat", "salalah", "sohar", "nizwa", "sur", "ibra", "barka"]
DEFAULT_PLATFORM = "sooqcars"


def normalize_platforms(platforms: str | Iterable[str] | None) -> list[str]:
    """Normalize platform input into a non-empty list."""
    if not platforms:
        return [DEFAULT_PLATFORM]

    if isinstance(platforms, str):
        values = [value.strip().lower() for value in platforms.split(",")]
    else:
        values = [str(value).strip().lower() for value in platforms]

    normalized = [value for value in values if value]
    return normalized or [DEFAULT_PLATFORM]


def scope_active_inventory(
    queryset: QuerySet,
    platforms: str | Iterable[str] | None = None,
    stale_days: int = 7,
) -> QuerySet:
    """
    Scope queryset to active inventory for selected platforms.

    Keep only:
    - available + not deleted cars
    - selected platforms (defaults to sooqcars)
    - recently seen cars
    """
    recent_threshold = timezone.now() - timedelta(days=stale_days)
    platform_list = normalize_platforms(platforms)

    return queryset.filter(
        is_available=True,
        is_deleted=False,
        platform__name__in=platform_list,
        last_seen_at__gte=recent_threshold,
    )


def filter_by_city_with_sooqcars_fallback(queryset: QuerySet, city: str | None) -> QuerySet:
    """
    Filter by city and include SooqCars records with empty location for Omani cities.
    """
    if not city:
        return queryset

    city_lower = city.lower()
    if any(city_lower in omani_city or omani_city in city_lower for omani_city in OMANI_CITIES):
        return queryset.filter(
            Q(location__icontains=city)
            | Q(city__icontains=city)
            | Q(platform__name="sooqcars", location__in=["", "Oman"])
            | Q(platform__name="sooqcars", location__isnull=True)
        )
    return queryset.filter(Q(location__icontains=city) | Q(city__icontains=city))


def filter_by_city(queryset: QuerySet, city: str | None) -> QuerySet:
    """Simple city/location containment filter without platform-specific fallback."""
    if not city:
        return queryset
    return queryset.filter(Q(city__icontains=city) | Q(location__icontains=city))


def apply_car_attribute_filters(
    queryset: QuerySet,
    *,
    brand_ids: list[int] | None = None,
    model_text: str | None = None,
    body_type_text: str | None = None,
    year: int | None = None,
    years: list[int] | None = None,
    platforms: list[str] | None = None,
    min_price: int | float | None = None,
    max_price: int | float | None = None,
    min_mileage: int | float | None = None,
    max_mileage: int | float | None = None,
    fuel_type: str | None = None,
    transmission: str | None = None,
    color_text: str | None = None,
) -> QuerySet:
    """Apply common inventory attribute filters to a queryset."""
    if brand_ids:
        queryset = queryset.filter(brand_id__in=brand_ids)
    if model_text:
        queryset = queryset.filter(model__name__icontains=model_text)
    if body_type_text:
        queryset = queryset.filter(body_type__name__icontains=body_type_text)
    if year is not None:
        queryset = queryset.filter(year=int(year))
    if years:
        queryset = queryset.filter(year__in=years)
    if platforms:
        queryset = queryset.filter(platform__name__in=platforms)
    if min_price is not None:
        queryset = queryset.filter(price__gte=min_price)
    if max_price is not None:
        queryset = queryset.filter(price__lte=max_price)
    if min_mileage is not None:
        queryset = queryset.filter(mileage__gte=min_mileage)
    if max_mileage is not None:
        queryset = queryset.filter(mileage__lte=max_mileage)
    if fuel_type:
        queryset = queryset.filter(fuel_type__iexact=fuel_type)
    if transmission:
        queryset = queryset.filter(transmission__iexact=transmission)
    if color_text:
        queryset = queryset.filter(color__icontains=color_text)
    return queryset


def apply_search_exact_filters(
    queryset: QuerySet,
    *,
    brand: str | None = None,
    model: str | None = None,
    body_type: str | None = None,
    color: str | None = None,
    city: str | None = None,
    location_state: str | None = None,
    platform: str | None = None,
) -> QuerySet:
    """Apply exact-match search filters used by SearchViewSet."""
    if brand:
        queryset = queryset.filter(Q(brand__slug=brand) | Q(brand__name__iexact=brand))
    if model:
        queryset = queryset.filter(Q(model__slug=model) | Q(model__name__iexact=model))
    if body_type:
        queryset = queryset.filter(body_type__name__iexact=body_type)
    if color:
        queryset = queryset.filter(color__iexact=color)
    if city:
        queryset = queryset.filter(city__iexact=city)
    if location_state:
        queryset = queryset.filter(location__iexact=location_state)
    if platform:
        queryset = queryset.filter(platform__name__iexact=platform)
    return queryset
