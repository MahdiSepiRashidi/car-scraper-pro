"""
Chat API serializers.
"""
from rest_framework import serializers
from apps.wizard.search_serlizers import SearchAnalysisResponseSerializer


class ChatMessageRequestSerializer(serializers.Serializer):
    message = serializers.CharField(required=True, max_length=1000)
    conversation_id = serializers.UUIDField(required=False, allow_null=True)


class CarResultSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    car_make = serializers.CharField()
    model = serializers.CharField()
    year = serializers.IntegerField()
    price = serializers.DictField()
    platform = serializers.CharField()
    url = serializers.URLField()
    city = serializers.CharField(allow_blank=True)


class ChatMessageResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    conversation_id = serializers.UUIDField()
    has_results = serializers.BooleanField()
    cars = CarResultSerializer(many=True, required=False, allow_null=True)
    total_count = serializers.IntegerField(required=False, allow_null=True)
    analysis_data = serializers.DictField(required=False, allow_null=True)
