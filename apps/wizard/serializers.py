from rest_framework import serializers


class WizardBaseRequestSerializer(serializers.Serializer):
    country = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    city = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    platforms = serializers.ListField(
        child=serializers.CharField(), required=False, allow_null=True
    )


class MakeOptionSerializer(serializers.Serializer):
    label = serializers.CharField(source="name")
    value = serializers.CharField()
    count = serializers.IntegerField()
    logo_url = serializers.SerializerMethodField()

    def get_logo_url(self, make: str) -> str:
        normalized = make["name"].lower().replace(" ", "-")
        logo_dir = f"/api/static/icons/{normalized}.png"
        return logo_dir


class ModelOptionSerializer(serializers.Serializer):
    label = serializers.CharField(source="name")
    value = serializers.CharField()
    count = serializers.IntegerField()


class ModelsRequestQueryParams(serializers.Serializer):
    car_make = serializers.CharField(required=False, allow_blank=True)
    body_type = serializers.CharField(required=False, allow_blank=True)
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
