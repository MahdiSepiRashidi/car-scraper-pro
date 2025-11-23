import re
from datetime import timedelta
from statistics import mean, median

from django.db.models import Q, When, Case, Value, BooleanField
from django.utils.timezone import now
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cars.models import Car, Brand

from .search_serlizers import (CarLandingResponseSerializer,
                               Past3MonthsStatsSerializer,
                               RangeStatsSerializer,
                               SearchAnalysisRequestSerializer,
                               SearchAnalysisResponseSerializer)


def get_matching_brand_ids(car_make):
    """Get brand IDs that match the given car make (normalized matching)."""
    if not car_make:
        return []
    normalized_make = re.sub(r'[\s\-]', '', car_make.lower())
    brand_ids = []
    for brand in Brand.objects.all():
        normalized_name = re.sub(r'[\s\-]', '', brand.name.lower())
        normalized_slug = re.sub(r'[\s\-]', '', brand.slug.lower()) if brand.slug else ''
        if (normalized_make in normalized_name or
            normalized_name in normalized_make or
            normalized_make in normalized_slug or
            car_make.lower() in brand.name.lower() or
            car_make.lower() == brand.slug.lower()):
            brand_ids.append(brand.id)
    return brand_ids


class SearchAnalysisView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(request=SearchAnalysisRequestSerializer)
    def post(self, request):
        serializer = SearchAnalysisRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        filters = serializer.validated_data

        # Build queryset - only show available cars
        queryset = Car.objects.filter(is_available=True, is_deleted=False)

        if filters.get("city"):
            queryset = queryset.filter(Q(location__icontains=filters["city"]))
        if filters.get("car_makes"):
            brand_ids = []
            for make in filters["car_makes"]:
                brand_ids.extend(get_matching_brand_ids(make))
            if brand_ids:
                queryset = queryset.filter(brand_id__in=brand_ids)
        if filters.get("models"):
            query = Q()
            models = filters["models"]
            for model in models:
                query |= Q(model__name__icontains=model)
            queryset = queryset.filter(query)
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
        if filters.get("year"):
            queryset = queryset.filter(year__in=filters["year"])

        if filters.get("platforms"):
            queryset = queryset.filter(platform__name__in=filters["platforms"])

        if filters.get("kilometers_min"):
            queryset = queryset.filter(mileage__gte=filters["kilometers_min"])

        if filters.get("kilometers_max"):
            queryset = queryset.filter(mileage__lte=filters["kilometers_max"])



        queryset = queryset.order_by("price")
        three_months_ago = now() - timedelta(days=90)
        past_3_months_cars = queryset.filter(posted_at__gte=three_months_ago)

        prices = [car.price for car in past_3_months_cars if car.price is not None]
        mileages = [car.mileage or 0 for car in past_3_months_cars]
        if not prices:
            prices = [0]
        if not mileages:
            mileages = [0]
        best_deals  = [car.id for car in past_3_months_cars.filter(price__lt=mean(prices))[:5]]


        if prices:
            past_3_months_stats = {
                "total_listings": len(past_3_months_cars),
                "average_price": round(mean(prices), 2),
                "price_range": {
                    "min": min(prices),
                    "middle": round(mean(prices), 2),
                    "max": max(prices),
                },
                "mileage_range": {
                    "min": min(mileages),
                    "middle": round(mean(mileages), 2),
                    "max": max(mileages),
                },
            }
        else:
            past_3_months_stats = {
                "total_listings": 0,
                "average_price": 0.0,
                "price_range": {"min": 0, "middle": 0, "max": 0},
                "mileage_range": {"min": 0, "middle": 0, "max": 0},
            }


        queryset = queryset.annotate(
            is_best_deal=Case(
                When(id__in=best_deals, then=Value(True)),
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
