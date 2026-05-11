from pathlib import Path

from django.conf import settings
from rest_framework import serializers


class WizardBaseRequestSerializer(serializers.Serializer):
    country = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    city = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    platforms = serializers.ListField(
        child=serializers.CharField(), required=False, allow_null=True
    )


class MakeOptionSerializer(serializers.Serializer):
    label = serializers.SerializerMethodField()
    value = serializers.CharField()
    count = serializers.IntegerField()
    logo_url = serializers.SerializerMethodField()
    LOGO_ALIASES = {
        "land": ["land-rover"],
        "great": ["great-wall"],
        "ashok": ["ashok-leyland"],
        "alfa": ["alfa-romeo"],
        "aston": ["aston-martin"],
    }
    MAKE_LABEL_ALIASES = {
        "land": "Land Rover",
    }

    def get_label(self, make: dict) -> str:
        raw = str(make.get("name") or "").strip()
        if not raw:
            return raw
        aliased = self.MAKE_LABEL_ALIASES.get(raw.lower())
        if aliased:
            return aliased
        return raw.title()

    def get_logo_url(self, make: str) -> str:
        normalized = make["name"].lower().replace(" ", "-")
        candidate_names = [normalized]
        candidate_names.extend(self.LOGO_ALIASES.get(normalized, []))
        compact_name = normalized.replace("-", "")
        if compact_name != normalized:
            candidate_names.append(compact_name)

        static_roots = list(getattr(settings, "STATICFILES_DIRS", [])) + [getattr(settings, "STATIC_ROOT", "")]
        for root in static_roots:
            if not root:
                continue
            root_path = Path(root)
            for candidate in candidate_names:
                for ext in ("png", "jpg", "jpeg", "webp", "svg"):
                    asset_path = root_path / f"{candidate}.{ext}"
                    if asset_path.exists():
                        return f"{settings.STATIC_URL}{candidate}.{ext}"

        return f"{settings.STATIC_URL}avatar.png"


class ModelOptionSerializer(serializers.Serializer):
    label = serializers.SerializerMethodField()
    value = serializers.CharField()
    count = serializers.IntegerField()

    MODEL_LABEL_ALIASES = {
        ("toyota", "land"): "Land Cruiser",
        ("land rover", "land"): "Range Rover",
    }
    GLOBAL_MODEL_LABEL_ALIASES = {
        "land": "Land Cruiser",
    }

    def get_label(self, model: dict) -> str:
        raw_name = str(model.get("name") or "").strip()
        brand_name = str(model.get("brand_name") or "").strip().lower()
        alias = self.MODEL_LABEL_ALIASES.get((brand_name, raw_name.lower()))
        if alias:
            return alias
        return self.GLOBAL_MODEL_LABEL_ALIASES.get(raw_name.lower(), raw_name)


class ModelsRequestQueryParams(serializers.Serializer):
    car_make = serializers.CharField(required=True)
    body_type = serializers.CharField(required=True)
    city: str = serializers.CharField(required=False)  # type:ignore
    platforms: str = serializers.CharField(required=False)  # type:ignore


class MakeRequestQueryParams(serializers.Serializer):
    city: str = serializers.CharField(required=False)  # type:ignore
    platforms: str = serializers.CharField(required=False)  # type:ignore


class MakesResponseSerializer(serializers.Serializer):
    makes = MakeOptionSerializer(many=True)


class ModelResponseSerializer(serializers.Serializer):
    models = ModelOptionSerializer(many=True)


class BodyTypesRequestSerializer(serializers.Serializer):
    car_make = serializers.CharField(required=True)
    city = serializers.CharField(required=False)
    platforms = serializers.CharField(required=False)


class OptionWithCountSerializer(serializers.Serializer):
    label = serializers.CharField()
    value = serializers.CharField()
    count = serializers.IntegerField()


class BodyTypesResponseSerializer(serializers.Serializer):
    body_types = OptionWithCountSerializer(many=True)


class ModelsRequestSerializer(serializers.Serializer):
    car_make = serializers.CharField()
    body_type = serializers.CharField()
    city = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    platforms = serializers.ListField(
        child=serializers.CharField(), required=False, allow_null=True
    )


class ModelsResponseSerializer(serializers.Serializer):
    models = OptionWithCountSerializer(many=True)


class YearsRequestSerializer(serializers.Serializer):
    car_make = serializers.CharField(required=True)
    body_type = serializers.CharField(required=True)
    model = serializers.CharField(required=True)
    city = serializers.CharField(
        required=False, allow_null=True, allow_blank=True, default=None
    )
    platforms = serializers.CharField(
        required=False, allow_null=True, allow_blank=True, default=None
    )


class YearsResponseSerializer(serializers.Serializer):
    years = OptionWithCountSerializer(many=True)


class ColorsResponseSerializer(serializers.Serializer):
    colors = serializers.ListField(child=serializers.CharField())


class CityResponseSerializer(serializers.Serializer):
    cities = serializers.ListField(child=serializers.CharField())


class CitiesResponseSerializer(serializers.Serializer):
    cities = serializers.ListField(child=serializers.CharField())
