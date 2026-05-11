import re
from datetime import timedelta
from statistics import mean, median

from django.db.models import Q, When, Case, Value, BooleanField, F
from django.utils.timezone import now
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cars.models import Car, Brand, CarModel
from apps.cars.repositories.inventory_query import (
    apply_car_attribute_filters,
    filter_by_city_with_sooqcars_fallback,
)
from apps.cars.repositories.name_matching import (
    get_matching_brand_ids as _get_matching_brand_ids,
    get_matching_model_ids as _get_matching_model_ids,
)

from .search_serlizers import (CarLandingResponseSerializer,
                               Past3MonthsStatsSerializer,
                               RangeStatsSerializer,
                               SearchAnalysisRequestSerializer,
                               SearchAnalysisResponseSerializer)


def get_matching_brand_ids(car_make):
    """Get brand IDs that match the given car make (normalized matching)."""
    return _get_matching_brand_ids([car_make]) if car_make else []


def normalize_for_matching(text):
    """Remove hyphens, spaces, and lowercase for comparison."""
    return re.sub(r'[\s\-]', '', text.lower())


def get_matching_model_ids(model_name):
    """Get model IDs that match the given model name (normalized matching)."""
    return _get_matching_model_ids([model_name]) if model_name else []


class SearchAnalysisView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(request=SearchAnalysisRequestSerializer)
    def post(self, request):
        serializer = SearchAnalysisRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        filters = serializer.validated_data

        # Build queryset with full pool (for lifecycle stats), then derive available subset for listings.
        queryset = Car.objects.filter(is_deleted=False)

        if filters.get("city"):
            queryset = filter_by_city_with_sooqcars_fallback(queryset, filters["city"])
        if filters.get("car_makes"):
            brand_ids = []
            for make in filters["car_makes"]:
                brand_ids.extend(get_matching_brand_ids(make))
            if brand_ids:
                queryset = queryset.filter(brand_id__in=brand_ids)
        if filters.get("models"):
            model_ids = []
            for model in filters["models"]:
                model_ids.extend(get_matching_model_ids(model))
            if model_ids:
                queryset = queryset.filter(model_id__in=model_ids)
        if filters.get("body_types"):
            query = Q()
            body_types = filters["body_types"]
            for body_type in body_types:
                if body_type.lower() == 'other':
                    # Include both body_type='other' AND body_type=NULL
                    query |= Q(body_type__name__icontains='other') | Q(body_type__isnull=True)
                else:
                    query |= Q(body_type__name__icontains=body_type)
            queryset = queryset.filter(query)
        queryset = apply_car_attribute_filters(
            queryset,
            years=filters.get("year"),
            platforms=filters.get("platforms"),
            min_mileage=filters.get("kilometers_min"),
            max_mileage=filters.get("kilometers_max"),
        )



        all_matching_queryset = queryset
        queryset = queryset.filter(is_available=True).order_by("price")
        three_months_ago = now() - timedelta(days=90)
        past_3_months_cars = queryset.filter(posted_at__gte=three_months_ago)

        prices = [car.price for car in past_3_months_cars if car.price is not None]
        mileages = [car.mileage or 0 for car in past_3_months_cars]
        if not prices:
            prices = [0]
        if not mileages:
            mileages = [0]
        best_deals  = [car.id for car in past_3_months_cars.filter(price__lt=mean(prices))[:5]]


        removed_qs = all_matching_queryset.filter(
            is_available=False,
            posted_at__isnull=False,
            last_seen_at__isnull=False,
            last_seen_at__gte=F("posted_at"),
        )
        removal_days = [
            (car.last_seen_at - car.posted_at).total_seconds() / 86400.0
            for car in removed_qs.only("posted_at", "last_seen_at")
            if car.posted_at and car.last_seen_at and car.last_seen_at >= car.posted_at
        ]
        avg_removal_days = (sum(removal_days) / len(removal_days)) if removal_days else None

        def _format_avg_removal_time(days_value):
            if days_value is None:
                return "Not enough data"
            if days_value < 1:
                return "Less than a day"
            if days_value < 7:
                whole_days = max(1, int(round(days_value)))
                return f"{whole_days} day" if whole_days == 1 else f"{whole_days} days"
            weeks = max(1, int(round(days_value / 7)))
            return f"{weeks} week" if weeks == 1 else f"{weeks} weeks"

        def _round_price(value, unit=100):
            if value is None:
                return 0
            return int(round(float(value) / unit) * unit)

        if prices:
            past_3_months_stats = {
                "total_listings": len(past_3_months_cars),
                "average_price": _round_price(mean(prices)),
                "price_range": {
                    "min": _round_price(min(prices)),
                    "middle": _round_price(mean(prices)),
                    "max": _round_price(max(prices)),
                },
                "mileage_range": {
                    "min": min(mileages),
                    "middle": round(mean(mileages), 2),
                    "max": max(mileages),
                },
                "avg_time_to_removed_days": round(avg_removal_days, 2) if avg_removal_days is not None else None,
                "avg_time_to_removed_text": _format_avg_removal_time(avg_removal_days),
            }
        else:
            past_3_months_stats = {
                "total_listings": 0,
                "average_price": 0.0,
                "price_range": {"min": 0, "middle": 0, "max": 0},
                "mileage_range": {"min": 0, "middle": 0, "max": 0},
                "avg_time_to_removed_days": round(avg_removal_days, 2) if avg_removal_days is not None else None,
                "avg_time_to_removed_text": _format_avg_removal_time(avg_removal_days),
            }


        queryset = queryset.annotate(
            is_best_deal=Case(
                When(id__in=best_deals, then=Value(True)),
                default=Value(False),
                output_field=BooleanField()
            )
        )

        response_data = {
            **filters,
            "past_3_months_stats": past_3_months_stats,
            "total_active_ads": queryset.count(),
            "cars": [
                CarLandingResponseSerializer(
                    car, context={'request': request}
                ).data
                for car in queryset.order_by("-is_best_deal", "price")
            ]
        }

        return Response(response_data)
