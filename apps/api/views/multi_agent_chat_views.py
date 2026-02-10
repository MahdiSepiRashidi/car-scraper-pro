"""
Chat API view — uses the new single-agent module.
"""
import logging
import os
import re
import uuid
from datetime import timedelta
from statistics import mean

import requests
from django.core.cache import cache
from django.db import models
from django.db.models import Avg, Case, Q, Value, When
from django.utils.decorators import method_decorator
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.api.agent import process_message
from apps.api.serializers import ChatMessageRequestSerializer
from apps.cars.models import Brand, Car
from apps.wizard.search_serlizers import CarLandingResponseSerializer

logger = logging.getLogger(__name__)

_AGENT_HEALTH_CACHE_KEY = "agent_v2:health:llm_smoke_test"


def _openrouter_smoke_test(timeout_s: int = 8) -> tuple[bool, str | None]:
    api_key = os.getenv("OPENROUTER_API_KEY")
    model = os.getenv("OPENROUTER_MODEL", "openai/gpt-5.2")

    if not api_key:
        return False, "OPENROUTER_API_KEY missing"

    try:
        resp = requests.post(
            url="https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://boomdeal.net",
                "X-Title": "BoomDeal",
            },
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": "Return JSON only: {\"ok\": true}"},
                    {"role": "user", "content": "ping"},
                ],
                "temperature": 0,
                "max_tokens": 20,
                "response_format": {"type": "json_object"},
            },
            timeout=timeout_s,
        )

        if resp.status_code != 200:
            try:
                data = resp.json()
                msg = (
                    (data.get("error") or {}).get("message")
                    or (data.get("message") if isinstance(data, dict) else None)
                    or resp.text[:200]
                )
            except Exception:
                msg = resp.text[:200]
            return False, f"OpenRouter HTTP {resp.status_code}: {msg}"

        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        return bool(content), None

    except Exception as e:
        return False, str(e)[:200]



def _find_brand_ids(makes: list) -> list:
    """Fuzzy-match brand names to DB IDs."""
    ids = []
    for make in makes:
        norm = re.sub(r"[\s\-]", "", make.lower())
        for brand in Brand.objects.all():
            bn = re.sub(r"[\s\-]", "", brand.name.lower())
            bs = re.sub(r"[\s\-]", "", (brand.slug or "").lower())
            if norm in bn or bn in norm or norm in bs or make.lower() in brand.name.lower():
                ids.append(brand.id)
    return ids


def _run_search(fields: dict, role: str) -> dict:
    """Execute car search from agent-extracted fields. Returns analysis_data dict."""
    qs = Car.objects.filter(is_available=True, is_deleted=False)

    brand_ids = _find_brand_ids([fields["brand"]]) if fields.get("brand") else []
    if brand_ids:
        qs = qs.filter(brand_id__in=brand_ids)
    else:
        return None  # no brand match

    if fields.get("model"):
        qs = qs.filter(model__name__icontains=fields["model"])
    if fields.get("body_type"):
        qs = qs.filter(body_type__name__icontains=fields["body_type"])
    if fields.get("year"):
        qs = qs.filter(year=int(fields["year"]))
    if fields.get("min_price") is not None:
        qs = qs.filter(price__gte=fields["min_price"])
    if fields.get("max_price") is not None:
        qs = qs.filter(price__lte=fields["max_price"])
    if fields.get("min_mileage") is not None:
        qs = qs.filter(mileage__gte=fields["min_mileage"])
    if fields.get("max_mileage") is not None:
        qs = qs.filter(mileage__lte=fields["max_mileage"])
    if fields.get("fuel_type"):
        qs = qs.filter(fuel_type__iexact=fields["fuel_type"])
    if fields.get("transmission"):
        qs = qs.filter(transmission__iexact=fields["transmission"])
    if fields.get("color"):
        qs = qs.filter(color__icontains=fields["color"])

    qs = qs.select_related("brand", "model", "platform", "body_type").order_by("price")
    total = qs.count()
    qs = qs.annotate(is_best_deal=Value(False, output_field=models.BooleanField()))
    cars_limited = list(qs[:20])

    # 3-month stats
    three_months_ago = now() - timedelta(days=90)
    recent = qs.filter(created_at__gte=three_months_ago)
    prices = [c.price for c in recent if c.price]
    mileages = [c.mileage or 0 for c in recent]
    if not prices:
        prices = [0]
    if not mileages:
        mileages = [0]

    # Recommended deals
    recommended = []
    for car in cars_limited[:10]:
        avg_q = Car.objects.filter(
            is_available=True, is_deleted=False,
            brand=car.brand, model=car.model, year=car.year,
            price__isnull=False, price__gt=0,
        ).aggregate(avg_price=Avg("price"))
        avg = avg_q["avg_price"]
        if avg and car.price and car.price < avg:
            disc = ((avg - car.price) / avg) * 100
            d = CarLandingResponseSerializer(car).data
            d["average_price"] = round(float(avg), 2)
            d["discount_percentage"] = round(disc, 2)
            recommended.append((disc, d))
    recommended.sort(key=lambda x: x[0], reverse=True)
    recommended = [r[1] for r in recommended[:2]]

    return {
        "car_make": [fields.get("brand")],
        "model": [fields["model"]] if fields.get("model") else None,
        "body_type": [fields["body_type"]] if fields.get("body_type") else None,
        "role": role,
        "city": "Muscat",
        "past_3_months_stats": {
            "total_listings": recent.count(),
            "average_price": round(mean(prices), 2),
            "price_range": {"min": min(prices), "middle": round(mean(prices), 2), "max": max(prices)},
            "mileage_range": {"min": min(mileages), "middle": round(mean(mileages), 2), "max": max(mileages)},
        },
        "total_active_ads": total,
        "returned_count": len(cars_limited),
        "recommended_cars": recommended,
        "cars": [CarLandingResponseSerializer(c).data for c in cars_limited],
    }


@method_decorator(csrf_exempt, name="dispatch")
class MultiAgentChatViewSet(viewsets.ViewSet):
    """Car search chat agent."""

    @action(detail=False, methods=["post"], url_path="message", permission_classes=[AllowAny])
    def send_message(self, request):
        # Handle empty/whitespace input gracefully
        raw_msg = (request.data.get("message") or "").strip()
        if not raw_msg:
            return Response({
                "message": "I didn't catch that — could you tell me what car you're looking for?",
                "conversation_id": str(request.data.get("conversation_id") or uuid.uuid4()),
                "has_results": False, "cars": None, "total_count": 0,
                "ready_to_query": False, "user_role": None, "analysis_data": None,
            }, status=status.HTTP_200_OK)

        serializer = ChatMessageRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"error": "Invalid request", "details": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        message = serializer.validated_data["message"]
        conversation_id = str(serializer.validated_data.get("conversation_id") or uuid.uuid4())

        try:
            result = process_message(message, conversation_id)

            response_data = {
                "message": result["message"],
                "conversation_id": conversation_id,
                "has_results": False,
                "cars": None,
                "total_count": 0,
                "ready_to_query": result["ready_to_query"],
                "user_role": result.get("user_role"),
                "analysis_data": {"extracted_fields": result.get("fields")} if result.get("fields") else None,
            }

            if result["ready_to_query"]:
                try:
                    analysis = _run_search(result["fields"], result.get("user_role", "buyer"))
                    if analysis and analysis["total_active_ads"] > 0:
                        response_data["has_results"] = True
                        response_data["analysis_data"] = analysis
                        response_data["total_count"] = analysis["total_active_ads"]
                    elif analysis:
                        response_data["message"] = result["message"] or (
                            "No cars found matching those filters. Try adjusting your criteria."
                        )
                except Exception as e:
                    logger.error(f"Search failed: {e}", exc_info=True)
                    response_data["message"] = "I had trouble searching. Could you try again?"

            return Response(response_data, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"Chat error: {e}", exc_info=True)
            return Response({"error": "Failed to process message", "details": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=["get"], url_path="health", permission_classes=[AllowAny])
    def health(self, request):
        deep = str(request.query_params.get("deep", "")).lower() in {"1", "true", "yes"}

        response = {
            "status": "healthy",
            "agent": "single-agent-v2",
            "model": os.getenv("OPENROUTER_MODEL", "google/gemini-3-flash"),
        }

        if not deep:
            return Response(response)

        cached = cache.get(_AGENT_HEALTH_CACHE_KEY)
        if isinstance(cached, dict) and "llm_ok" in cached:
            response.update(cached)
            response["llm_cached"] = True
            return Response(response)

        llm_ok, llm_error = _openrouter_smoke_test()
        deep_result = {"llm_ok": llm_ok, "llm_error": llm_error}
        cache.set(_AGENT_HEALTH_CACHE_KEY, deep_result, timeout=60)

        response.update(deep_result)
        response["llm_cached"] = False
        return Response(response)

    @action(detail=False, methods=["delete"], url_path="conversation/(?P<conversation_id>[^/.]+)", permission_classes=[AllowAny])
    def delete_conversation(self, request, conversation_id=None):
        from django.core.cache import cache
        cache.delete(f"agent_v2:{conversation_id}")
        return Response({"message": "Conversation cleared."})
