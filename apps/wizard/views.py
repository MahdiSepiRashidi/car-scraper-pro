import os

from apps.cars.models import BodyType, Brand, Car, CarModel, Color
from apps.cars.repositories.inventory_query import (
    filter_by_city_with_sooqcars_fallback,
    normalize_platforms as _normalize_platforms,
    scope_active_inventory as _scope_active_inventory,
)
from django.conf import settings
from django.db.models import Case, Count, F, IntegerField, Q, Value, When
from django.db.models.functions import Lower
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .serializers import (BodyTypesRequestSerializer,
                          BodyTypesResponseSerializer,
                          CitiesResponseSerializer, CityResponseSerializer,
                          ColorsResponseSerializer, MakeRequestQueryParams,
                          MakesResponseSerializer, ModelOptionSerializer,
                          ModelResponseSerializer, ModelsRequestQueryParams,
                          ModelsRequestSerializer, ModelsResponseSerializer,
                          YearsRequestSerializer, YearsResponseSerializer)

OMANI_CITIES = ['muscat', 'salalah', 'sohar', 'nizwa', 'sur', 'ibra', 'barka']


def filter_by_city(queryset, city):
    """Compatibility wrapper over shared inventory query city filter."""
    return filter_by_city_with_sooqcars_fallback(queryset, city)


def normalize_platforms(platforms):
    """Compatibility wrapper for shared platform normalization."""
    return _normalize_platforms(platforms)


def scope_active_inventory(queryset, platforms=None, stale_days=7):
    """Compatibility wrapper for shared active inventory scoping."""
    return _scope_active_inventory(queryset, platforms=platforms, stale_days=stale_days)


class WizardViewSet(viewsets.ViewSet):
    """Unified viewset for all wizard endpoints."""

    @extend_schema(
        parameters=[
            MakeRequestQueryParams,
        ],
        responses=MakesResponseSerializer,
        tags=["Wizard"],
    )
    @action(detail=False, methods=["get"], url_path="makes")
    def makes(self, request):
        query_params = request.query_params
        platforms_list = (
            query_params.get("platforms", "").split(",")
            if query_params.get("platforms", None)
            else None
        )
        city = query_params.get("city", "")

        # Start with Car queryset and filter available cars
        cars_qs = Car.objects.filter(is_available=True, is_deleted=False)
        cars_qs = filter_by_city(cars_qs, city)
        if platforms_list:
            cars_qs = cars_qs.filter(platform__name__in=platforms_list)

        # Group by brand and count
        brands_with_counts = (
            cars_qs.values(name=F("brand__name"))
            .annotate(
                is_unknown=Case(
                    When(brand__name="unknown", then=Value(1)),
                    default=Value(0),
                    output_field=IntegerField(),
                ),
                value=Lower("brand__name"),
                count=Count("id", distinct=True),
            )
            .order_by("-count", "is_unknown")
        )

        serializer = MakesResponseSerializer({"makes": brands_with_counts})

        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        parameters=[BodyTypesRequestSerializer],
        responses=BodyTypesResponseSerializer,
        tags=["Wizard"],
    )
    @action(detail=False, methods=["get"], url_path="body-types")
    def body_types(self, request):
        serializer = BodyTypesRequestSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Start with Car queryset
        cars_qs = Car.objects.filter(is_available=True, is_deleted=False)

        car_make = data.get("car_make")
        city = data.get("city")
        platforms = (
            data.get("platforms", "").split(",") if data.get("platforms") else None
        )

        if car_make:
            cars_qs = cars_qs.filter(brand__name__icontains=car_make)

        cars_qs = filter_by_city(cars_qs, city)

        if platforms:
            cars_qs = cars_qs.filter(platform__name__in=platforms)

        # Count cars with body_type
        with_body_type = (
            cars_qs.exclude(body_type__isnull=True)
            .values(label=F("body_type__name"))
            .annotate(
                value=Lower("body_type__name"),
                count=Count("id", distinct=True)
            )
        )

        # Count cars without body_type
        without_body_type_count = cars_qs.filter(body_type__isnull=True).count()

        # Combine results
        body_types_list = list(with_body_type)

        # If there are NULL body_types, add them to existing "other" or create new entry
        if without_body_type_count > 0:
            # Check if "other" already exists
            other_exists = any(bt['label'].lower() == 'other' for bt in body_types_list)
            if other_exists:
                # Add NULL count to existing "other"
                for bt in body_types_list:
                    if bt['label'].lower() == 'other':
                        bt['count'] += without_body_type_count
                        break
            else:
                # Create new "other" entry
                body_types_list.append({
                    'label': 'other',
                    'value': 'other',
                    'count': without_body_type_count
                })

        body_types_with_counts = sorted(body_types_list, key=lambda x: x['count'], reverse=True)

        resp = BodyTypesResponseSerializer({"body_types": body_types_with_counts})
        return Response(resp.data)


    @extend_schema(
        parameters=[
            ModelsRequestQueryParams,
        ],
        responses=ModelOptionSerializer,
        tags=["Wizard"],
    )
    @action(detail=False, methods=["get"], url_path="models")
    def models(self, request):
        serializer = ModelsRequestQueryParams(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        data: dict = serializer.validated_data  # type:ignore

        car_make = data.get("car_make")
        body_type = data.get("body_type")
        city = data.get("city")
        platforms = (
            data.get("platforms", "").split(",") if data.get("platforms") else None
        )
        
        # Treat 'undefined' string as empty (frontend sends this)
        if body_type == 'undefined':
            body_type = ''

        cars_qs = Car.objects.select_related(
            "model", "brand", "body_type", "platform"                                                 )

        if car_make:
            cars_qs = cars_qs.filter(brand__name__icontains=car_make)
        if body_type:
            cars_qs = cars_qs.filter(body_type__name__icontains=body_type)
        cars_qs = filter_by_city(cars_qs, city)
        if platforms:
            cars_qs = cars_qs.filter(platform__name__in=platforms)

        cars_qs = cars_qs.filter(is_available=True, is_deleted=False)

        models_with_counts = (
            cars_qs.values(name=F("model__name"), brand_name=F("brand__name"))
            .annotate(
                value=Lower("model__name"),
                count=Count("id", distinct=True),
            )
            .order_by("-count")
        )

        resp = ModelResponseSerializer({"models": models_with_counts})
        return Response(resp.data)
    @extend_schema(
        parameters=[
            YearsRequestSerializer,
        ],
        responses=YearsResponseSerializer,
        tags=["Wizard"],
    )
    @action(detail=False, methods=["get"], url_path="years")
    def years(self, request):
        serializer = YearsRequestSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        data: dict = serializer.validated_data  # type:ignore

        qs = Car.objects.all()

        car_make = data["car_make"]
        body_type = data["body_type"]
        model = data["model"]
        city = data["city"]
        platforms = data["platforms"]
        
        # Treat 'undefined' string as empty
        if body_type == 'undefined':
            body_type = ''
        if model == 'undefined':
            model = ''

        if platforms:
            platforms_list = platforms.split(",")
            qs = qs.filter(platform__name__in=platforms_list)
        qs = filter_by_city(qs, city)
        if model:
            qs = qs.filter(model__name__icontains=model)
        if body_type:
            qs = qs.filter(body_type__name__icontains=body_type)
        if car_make:
            qs = qs.filter(brand__name__icontains=car_make)

        qs = qs.filter(is_available=True, is_deleted=False)

        cars_by_year = (
            qs.values(label=F("year"), value=F("year"))
            .annotate(count=Count("id", distinct=True))
            .order_by("-label")
        )

        return Response({"years": cars_by_year})

    @extend_schema(
        responses=ColorsResponseSerializer,
        tags=["Wizard"],
    )
    @action(detail=False, methods=["get"], url_path="colors")
    def colors(self, request):
        qs = Color.objects.all()
        return Response({"colors": qs.values_list("name", flat=True)})

    @extend_schema(
        responses=CityResponseSerializer,
        tags=["Wizard"],
    )
    @action(detail=False, methods=["get"], url_path="cities")
    def cities(self, request):
        qs = Car.objects.values_list("location", flat=True).distinct().order_by("location")
        return Response({"cities": qs})
