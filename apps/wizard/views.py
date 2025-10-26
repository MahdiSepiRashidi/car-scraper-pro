import os

from apps.cars.models import BodyType, Brand, Car, CarModel, Color
from django.conf import settings
from django.db.models import Case, Count, F, IntegerField, Value, When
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

        qs = Brand.objects.all()

        if city:
            qs = qs.filter(cars__location__icontains=city)

        if platforms_list:
            qs = qs.filter(cars__platform__name__in=platforms_list)

        brands_with_counts = (
            qs.annotate(
                is_unknown=Case(
                    When(name="unknown", then=Value(1)),
                    default=Value(0),
                    output_field=IntegerField(),
                ),
                value=Lower("name"),
                count=Count("cars__id", distinct=True),
            )
            .values("name", "value", "count")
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

        qs = BodyType.objects.all()

        car_make = data.get("car_make")
        city = data.get("city")
        platforms = (
            data.get("platforms", "").split(",") if data.get("platforms") else None
        )

        if car_make:
            qs = qs.filter(car__brand__name__icontains=car_make)

        if city:
            qs = qs.filter(car__city__icontains=city)

        if platforms:
            qs = qs.filter(car__platform__name__in=platforms)

        body_types_with_counts = qs.annotate(
            label=F("name"), value=Lower("name"), count=Count("car__id", distinct=True)
        ).values("label", "value", "count")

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

        cars_qs = Car.objects.select_related(
            "model", "brand", "body_type", "platform"                                                 )

        if car_make:
            cars_qs = cars_qs.filter(brand__name__icontains=car_make)
        if body_type:
            cars_qs = cars_qs.filter(body_type__name__icontains=body_type)
        if city:
            cars_qs = cars_qs.filter(location__icontains=city)
        if platforms:
            cars_qs = cars_qs.filter(platform__name__in=platforms)
        models_with_counts = (
            cars_qs.values(name=F("model__name"))
            .annotate(
                value=Lower("model__name"),                                                                   count=Count("id", distinct=True),
            )
            .order_by("model__name", "-count")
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

        if platforms:
            qs = qs.filter(platforms__name__in=platforms)
        if city:
            qs = qs.filter(city__icontains=city)
        if model:
            qs = qs.filter(model__name__icontains=model)
        if body_type:
            qs = qs.filter(body_type__name__icontains=body_type)
        if car_make:
            qs = qs.filter(brand__name__icontains=car_make)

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
        return Response({"colros": qs.values_list("name", flat=True)})

    @extend_schema(
        responses=CityResponseSerializer,
        tags=["Wizard"],
    )
    @action(detail=False, methods=["get"], url_path="cities")
    def cities(self, request):
        qs = Car.objects.values_list("location", flat=True).distinct().order_by("location")
        return Response({"cities": list(qs)})
