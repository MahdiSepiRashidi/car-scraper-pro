"""
Chat API view — uses the new single-agent module.
"""
import logging
import os
import re
import uuid
import json
from difflib import SequenceMatcher
from datetime import timedelta
from statistics import mean
from urllib.parse import urlparse

import requests
from django.core.cache import cache
from django.db import models
from django.db.models import Avg, Case, Count, F, Q, Value, When
from django.utils.decorators import method_decorator
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.api.agent import process_message
from apps.api.serializers import ChatMessageRequestSerializer
from apps.cars.models import Car
from apps.cars.repositories.inventory_query import apply_car_attribute_filters, filter_by_city
from apps.cars.repositories.model_resolution import (
    normalize_fields_for_search as shared_normalize_fields_for_search,
    resolve_model_name_for_brand as shared_resolve_model_name_for_brand,
)
from apps.cars.repositories.name_matching import get_matching_brand_ids
from apps.common.model_intelligence import normalize_model_name
from apps.wizard.search_serlizers import CarLandingResponseSerializer

logger = logging.getLogger(__name__)

_AGENT_HEALTH_CACHE_KEY = "agent_v2:health:llm_smoke_test"
_ALT_SUGGESTION_TTL = 600
_URL_LIVE_CHECK_TTL = 60 * 60
_OPTIONAL_FILTER_KEYS = ("body_type", "fuel_type", "transmission", "color", "min_mileage", "max_mileage")
_AFFIRMATIVE_RE = re.compile(
    r"^\s*(yes|yep|yeah|yup|ok|okay|sure|please do|go ahead|show me|show them|show results|show cars|continue)\s*[.!]?\s*$",
    re.IGNORECASE,
)
_FLEXIBLE_RE = re.compile(
    r"^\s*(doesn'?t matter(?: to me)?|anything|any|whatever|either one|show (?:them|it|results|cars)|just show(?: me)?|continue)\s*[.!]?\s*$",
    re.IGNORECASE,
)
_MODEL_LIST_INTENT_RE = re.compile(
    r"(what|which).*(models?).*(available|have)|what.*(do you have|you got)",
    re.IGNORECASE,
)
_ANY_YEAR_RE = re.compile(r"\b(any year|any-year|any model year|doesn'?t matter)\b", re.IGNORECASE)
_DEFAULT_CITY = "Muscat"


def _round_price(value: float | int | None, unit: int = 100) -> int:
    """Round prices to user-friendly buckets (e.g. 3813 -> 3800)."""
    if value is None:
        return 0
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return 0
    if unit <= 0:
        return int(round(numeric))
    return int(round(numeric / unit) * unit)


def _format_avg_removal_time(days_value: float | None) -> str:
    if days_value is None:
        return "Not enough data"
    if days_value < 1:
        return "Less than a day"
    if days_value < 7:
        whole_days = int(round(days_value))
        whole_days = max(1, whole_days)
        return f"{whole_days} day" if whole_days == 1 else f"{whole_days} days"
    weeks = int(round(days_value / 7))
    weeks = max(1, weeks)
    return f"{weeks} week" if weeks == 1 else f"{weeks} weeks"


def _url_live_cache_key(url: str) -> str:
    return f"car_url_live:{url}"


def _is_listing_live(url: str, timeout_s: int = 6) -> bool:
    """Best-effort live check to suppress stale/dead listing links in chat results."""
    if not url:
        return False

    cached = cache.get(_url_live_cache_key(url))
    if isinstance(cached, bool):
        return cached

    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        low_url = url.lower()
        is_live = True

        if "sooq-cars.com" in low_url or "sooqcars.com" in low_url:
            resp = requests.get(url, headers=headers, timeout=timeout_s, allow_redirects=True)
            if resp.status_code != 200:
                is_live = False
            else:
                content = resp.text.lower()
                final_path = urlparse(resp.url).path.lower() if resp.url else ""
                fallback_indicators = (
                    "find the perfect car at sooq cars",
                    "this listing has been removed",
                    "listing not available",
                    "car not found",
                    "ad has expired",
                    "no longer available",
                    "الصفحة غير موجودة",
                    "السيارة غير موجودة",
                    "السيارة غير متاحة",
                    "تمت إزالة الإعلان",
                )
                if "/ready/cars/" in low_url:
                    if "/ready/cars/" not in final_path:
                        is_live = False
                    elif any(ind in content for ind in fallback_indicators):
                        is_live = False
                    elif "<h1" not in content:
                        is_live = False
        else:
            resp = requests.head(url, headers=headers, timeout=timeout_s, allow_redirects=True)
            is_live = bool(resp.status_code and resp.status_code < 400)

        cache.set(_url_live_cache_key(url), is_live, timeout=_URL_LIVE_CHECK_TTL)
        return is_live
    except Exception:
        # Fail-open on transient network errors to avoid hiding valid listings.
        return True


def _filter_dead_cars(cars: list[Car]) -> list[Car]:
    if not cars:
        return cars
    alive: list[Car] = []
    dead_ids: list[int] = []
    for car in cars:
        if _is_listing_live(car.listing_url):
            alive.append(car)
        else:
            dead_ids.append(car.id)
    if dead_ids:
        Car.objects.filter(id__in=dead_ids).update(is_available=False)
    return alive


def _apply_latest_model_hint(fields: dict, user_message: str) -> dict:
    """Use latest user token to disambiguate overly-generic extracted model values."""
    normalized = dict(fields or {})
    brand = str(normalized.get("brand") or "").strip().lower()
    current_model = str(normalized.get("model") or "").strip().lower()
    msg = (user_message or "").strip().lower()

    if brand == "tesla":
        single = re.fullmatch(r"(x|s|y|3)", msg)
        model_token = re.fullmatch(r"model[\s\-]*(x|s|y|3)", msg)
        hint = None
        if single:
            hint = single.group(1).upper()
        elif model_token:
            hint = model_token.group(1).upper()

        if hint:
            normalized["model"] = f"Model {hint}"
        elif current_model in {"model", "tesla model"}:
            # Keep generic value only when user didn't provide a fresh family hint.
            normalized["model"] = "Model"

    return normalized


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
    return get_matching_brand_ids(makes)


def _normalize_token(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").strip().lower())


def _run_search(fields: dict, role: str) -> dict:
    """Execute car search from agent-extracted fields. Returns analysis_data dict."""
    all_qs = Car.objects.filter(is_deleted=False)
    city = str(fields.get("city") or _DEFAULT_CITY).strip()
    all_qs = filter_by_city(all_qs, city)

    brand_ids = _find_brand_ids([fields["brand"]]) if fields.get("brand") else []
    if not brand_ids:
        return None  # no brand match

    all_qs = apply_car_attribute_filters(
        all_qs,
        brand_ids=brand_ids,
        model_text=fields.get("model"),
        body_type_text=fields.get("body_type"),
        year=fields.get("year"),
        min_price=fields.get("min_price"),
        max_price=fields.get("max_price"),
        min_mileage=fields.get("min_mileage"),
        max_mileage=fields.get("max_mileage"),
        fuel_type=fields.get("fuel_type"),
        transmission=fields.get("transmission"),
        color_text=fields.get("color"),
    )

    qs = all_qs.filter(is_available=True)

    qs = qs.select_related("brand", "model", "platform", "body_type").order_by("price")
    total = qs.count()
    qs = qs.annotate(is_best_deal=Value(False, output_field=models.BooleanField()))
    cars_limited = _filter_dead_cars(list(qs[:20]))

    # 3-month stats
    three_months_ago = now() - timedelta(days=90)
    recent = qs.filter(created_at__gte=three_months_ago)
    prices = [c.price for c in recent if c.price]
    mileages = [c.mileage or 0 for c in recent]
    if not prices:
        prices = [0]
    if not mileages:
        mileages = [0]

    removed_qs = all_qs.filter(
        is_available=False,
        posted_at__isnull=False,
        last_seen_at__isnull=False,
        last_seen_at__gte=F("posted_at"),
    )
    removal_days: list[float] = []
    for car in removed_qs.only("posted_at", "last_seen_at"):
        if car.posted_at and car.last_seen_at and car.last_seen_at >= car.posted_at:
            removal_days.append((car.last_seen_at - car.posted_at).total_seconds() / 86400.0)
    avg_removal_days = (sum(removal_days) / len(removal_days)) if removal_days else None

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
            d["average_price"] = _round_price(avg)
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
        "platforms": list(
            cars_limited and
            {c.platform.name for c in cars_limited if hasattr(c, "platform") and c.platform}
            or ["All"]
        ),
        "past_3_months_stats": {
            "total_listings": recent.count(),
            "average_price": _round_price(mean(prices)),
            "price_range": {
                "min": _round_price(min(prices)),
                "middle": _round_price(mean(prices)),
                "max": _round_price(max(prices)),
            },
            "mileage_range": {"min": min(mileages), "middle": round(mean(mileages), 2), "max": max(mileages)},
            "avg_time_to_removed_days": round(avg_removal_days, 2) if avg_removal_days is not None else None,
            "avg_time_to_removed_text": _format_avg_removal_time(avg_removal_days),
        },
        "total_active_ads": total,
        "returned_count": len(cars_limited),
        "recommended_cars": recommended,
        "cars": [CarLandingResponseSerializer(c).data for c in cars_limited],
    }


def _base_city_qs():
    city = _DEFAULT_CITY
    return Car.objects.filter(
        is_available=True,
        is_deleted=False,
    ).filter(Q(city__icontains=city) | Q(location__icontains=city))


def _split_alpha_numeric_token(token: str) -> tuple[str, str]:
    m = re.fullmatch(r"([a-z]+)(\d+)", token or "")
    if not m:
        return "", ""
    return m.group(1), m.group(2)


def _build_model_token_candidates(token: str) -> list[str]:
    token_norm = _normalize_token(normalize_model_name(token or ""))
    if not token_norm:
        return []

    candidates: list[str] = [token_norm]
    alpha, _digits = _split_alpha_numeric_token(token_norm)
    if alpha and alpha not in candidates:
        candidates.append(alpha)

    class_match = re.fullmatch(r"([a-z])class", token_norm)
    if class_match:
        candidates.append(class_match.group(1))
    elif token_norm.endswith("class") and len(token_norm) > 5:
        short = token_norm[:-5]
        if short:
            candidates.append(short)

    # Preserve order while de-duplicating
    seen = set()
    unique = []
    for c in candidates:
        if c in seen:
            continue
        seen.add(c)
        unique.append(c)
    return unique


def _model_similarity_score(token: str, model_name: str) -> float:
    candidates = _build_model_token_candidates(token)
    if not candidates:
        return 0.0

    model_text = str(model_name or "")
    model_norm = _normalize_token(normalize_model_name(model_text))
    if not model_norm:
        return 0.0

    words = re.findall(r"[a-z0-9]+", model_text.lower())
    best = 0.0

    for cand in candidates:
        score = 0.0
        if cand == model_norm:
            score += 200.0

        if len(cand) == 1:
            # Single-letter families ("S", "C", "E") should match model words
            # exactly, not by prefix, to avoid pulling unrelated models.
            if any(w == cand for w in words):
                score += 120.0
        else:
            if cand in model_norm or model_norm in cand:
                score += 90.0
            if any(w == cand or w.startswith(cand) for w in words):
                score += 85.0

        score += SequenceMatcher(None, cand, model_norm).ratio() * 50.0
        if score > best:
            best = score

    return best


def _display_model_name(brand: str, model_name: str) -> str:
    raw = str(model_name or "").strip()
    if not raw:
        return raw
    brand_lower = str(brand or "").strip().lower()
    label = raw
    if brand_lower and raw.lower().startswith(brand_lower):
        label = raw[len(brand):].strip(" -_")
    elif brand_lower:
        # Handle brand formatting differences like "Mercedes-Benz" vs "Mercedes S".
        brand_head = re.findall(r"[a-z0-9]+", brand_lower)
        raw_words = re.findall(r"[a-z0-9]+", raw.lower())
        if brand_head and raw_words and raw_words[0] == brand_head[0]:
            label = raw[len(raw.split()[0]):].strip(" -_")
    label = label.strip() or raw
    if len(label) <= 2:
        label = label.upper()
    return label


def _find_brand_model_options(fields: dict, token: str | None = None, limit: int = 5) -> list[dict]:
    brand = str(fields.get("brand") or "").strip()
    if not brand:
        return []

    brand_ids = _find_brand_ids([brand])
    if not brand_ids:
        return []

    base_fields = dict(fields or {})
    base_fields.pop("model", None)
    base_fields.pop("year", None)

    qs = _base_city_qs().filter(brand_id__in=brand_ids)
    if base_fields.get("min_price") is not None:
        qs = qs.filter(price__gte=base_fields["min_price"])
    if base_fields.get("max_price") is not None:
        qs = qs.filter(price__lte=base_fields["max_price"])
    if base_fields.get("min_mileage") is not None:
        qs = qs.filter(mileage__gte=base_fields["min_mileage"])
    if base_fields.get("max_mileage") is not None:
        qs = qs.filter(mileage__lte=base_fields["max_mileage"])
    if base_fields.get("fuel_type"):
        qs = qs.filter(fuel_type__iexact=base_fields["fuel_type"])
    if base_fields.get("transmission"):
        qs = qs.filter(transmission__iexact=base_fields["transmission"])
    if base_fields.get("color"):
        qs = qs.filter(color__icontains=base_fields["color"])
    if base_fields.get("body_type"):
        qs = qs.filter(body_type__name__icontains=base_fields["body_type"])

    grouped = list(
        qs.exclude(model__name__isnull=True)
        .exclude(model__name__exact="")
        .values("model__name")
        .annotate(total=Count("id"))
    )
    if not grouped:
        return []

    token_value = token or str(fields.get("model") or "")
    token_norm = _normalize_token(token_value)

    ranked: list[tuple[float, int, dict]] = []
    for item in grouped:
        model_name = str(item.get("model__name") or "").strip()
        if not model_name:
            continue
        count = int(item.get("total") or 0)
        relevance = 0.0
        if token_norm:
            relevance = _model_similarity_score(token_norm, model_name)
            if relevance < 60.0:
                continue
        ranked.append((
            relevance,
            count,
            {
                "model": _display_model_name(brand, model_name),
                "query_model": model_name,
                "count": count,
            },
        ))

    ranked.sort(key=lambda x: (x[0], x[1]), reverse=True)

    if token_norm:
        return [item for _relevance, _count, item in ranked[:limit]]
    return [item for _relevance, _count, item in ranked[:limit]]


def _format_model_options_prompt(fields: dict, model_options: list[dict]) -> str:
    brand = str(fields.get("brand") or "").strip()
    requested = str(fields.get("model") or "").strip()
    year = fields.get("year")
    scope = " ".join(part for part in [brand, requested, str(year) if year else ""] if part).strip() or "that exact variant"
    if len(model_options) == 1:
        only = model_options[0]
        label = str(only.get("model") or "").strip() or "similar models"
        return (
            f"I couldn't find {scope}. I found {int(only['count'])} {brand} {label} listings in Muscat. "
            "Would you like to see them now?"
        )
    options_txt = ", ".join(f"{item['model']} ({item['count']})" for item in model_options)
    return f"I couldn't find {scope}. We do have {options_txt}. Which one should I show?"


def _format_results_message(fields: dict, total_count: int) -> str:
    brand = str(fields.get("brand") or "").strip()
    model = str(fields.get("model") or "").strip()
    year = fields.get("year")
    if brand and model and year:
        label = f"{brand} {model} {year}"
    elif brand and model:
        label = f"{brand} {model}"
    elif brand:
        label = brand
    else:
        label = "matching cars"
    base = f"I found {total_count} {label} listings in Muscat."
    if brand and not model:
        return f"{base} Which model should I narrow to first? You can also add year."
    if brand and model and not year:
        return f"{base} Want me to narrow it by year, or show the listings now?"
    return base


def _pick_model_option_from_turn(message: str, model_options: list[dict]) -> dict | None:
    if not model_options:
        return None
    if bool(_AFFIRMATIVE_RE.match(message or "")) or bool(_FLEXIBLE_RE.match(message or "")):
        return dict(model_options[0])

    msg_norm = _normalize_token(message or "")
    if not msg_norm:
        return None
    for item in model_options:
        model_name = str(item.get("model") or "")
        query_name = str(item.get("query_model") or "")
        model_norm = _normalize_token(normalize_model_name(model_name))
        query_norm = _normalize_token(normalize_model_name(query_name))
        if msg_norm == model_norm or msg_norm in model_norm or model_norm in msg_norm:
            return dict(item)
        if query_norm and (msg_norm == query_norm or msg_norm in query_norm or query_norm in msg_norm):
            return dict(item)
    return None


def _run_search_with_relaxation(fields: dict, role: str) -> tuple[dict | None, dict]:
    """
    Try strict search first, then relax optional inferred filters.
    Returns (analysis, fields_used).
    """
    base = dict(fields or {})
    brand_value = (base.get("brand") or "").strip()
    base_brand_ids = _find_brand_ids([brand_value]) if brand_value else []
    base = shared_normalize_fields_for_search(base, base_brand_ids)
    attempts = [base]

    if base.get("body_type"):
        body_relaxed = dict(base)
        body_relaxed.pop("body_type", None)
        attempts.append(body_relaxed)

    broad = {k: v for k, v in base.items() if k not in _OPTIONAL_FILTER_KEYS}
    attempts.append(broad)

    seen = set()
    unique_attempts = []
    for attempt in attempts:
        key = tuple(sorted(attempt.items()))
        if key in seen:
            continue
        seen.add(key)
        unique_attempts.append(attempt)

    for attempt in unique_attempts:
        analysis = _run_search(attempt, role)
        if analysis and analysis.get("total_active_ads", 0) > 0:
            return analysis, attempt

    return None, base


def _alt_cache_key(conversation_id: str) -> str:
    return f"agent_v2:alt_choice:{conversation_id}"


def _set_pending_alternative(conversation_id: str, data: dict):
    cache.set(_alt_cache_key(conversation_id), data, timeout=_ALT_SUGGESTION_TTL)


def _get_pending_alternative(conversation_id: str) -> dict | None:
    data = cache.get(_alt_cache_key(conversation_id))
    return data if isinstance(data, dict) else None


def _clear_pending_alternative(conversation_id: str):
    cache.delete(_alt_cache_key(conversation_id))


def _set_session_year(conversation_id: str, year: int):
    """Persist accepted alternative year into agent session state."""
    key = f"agent_v2:{conversation_id}"
    raw_state = cache.get(key)
    if not raw_state:
        return
    try:
        state = json.loads(raw_state) if isinstance(raw_state, str) else raw_state
        fields = dict(state.get("fields") or {})
        fields["year"] = int(year)
        state["fields"] = fields
        cache.set(key, json.dumps(state), timeout=3600)
    except Exception:
        logger.warning("Failed to persist alternative year in session", exc_info=True)


def _set_session_fields(conversation_id: str, updates: dict, remove_keys: tuple[str, ...] = ()):
    """Persist selected model/filters into agent session state."""
    key = f"agent_v2:{conversation_id}"
    raw_state = cache.get(key)
    if not raw_state:
        return
    try:
        state = json.loads(raw_state) if isinstance(raw_state, str) else raw_state
        fields = dict(state.get("fields") or {})
        for rm in remove_keys:
            fields.pop(rm, None)
        for k, v in (updates or {}).items():
            if v is not None:
                fields[k] = v
        state["fields"] = fields
        cache.set(key, json.dumps(state), timeout=3600)
    except Exception:
        logger.warning("Failed to persist session fields", exc_info=True)


def _find_alternative_years(fields: dict) -> list[int]:
    """Find available years for same brand+model when requested year has no matches."""
    if not fields.get("brand") or not fields.get("model"):
        return []

    brand_ids = _find_brand_ids([fields["brand"]])
    if not brand_ids:
        return []

    # Resolve model name against DB so we match the same name used in search
    resolved_model = shared_resolve_model_name_for_brand(brand_ids, fields["model"])

    years_qs = (
        Car.objects.filter(
            is_available=True,
            is_deleted=False,
            brand_id__in=brand_ids,
            model__name__icontains=resolved_model,
        )
        .exclude(year__isnull=True)
        .values_list("year", flat=True)
        .distinct()
        .order_by("year")
    )
    return [int(y) for y in years_qs]


def _pick_best_alternative_year(requested_year: int, alt_years: list[int]) -> int:
    """Pick closest available year; prefer newer year on ties."""
    return min(alt_years, key=lambda y: (abs(y - requested_year), -y))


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
        is_affirmative = bool(_AFFIRMATIVE_RE.match(message))
        is_flexible = bool(_FLEXIBLE_RE.match(message))
        is_any_year = bool(_ANY_YEAR_RE.search(message or ""))
        is_model_list_intent = bool(_MODEL_LIST_INTENT_RE.search(message))

        try:
            pending_alt = _get_pending_alternative(conversation_id)
            if pending_alt:
                pending_kind = str(pending_alt.get("kind") or "year")
                pending_fields = dict(pending_alt.get("fields") or {})
                pending_role = str(pending_alt.get("role") or "buyer")

                if pending_kind == "model":
                    model_options = list(pending_alt.get("model_options") or [])
                    if is_model_list_intent and model_options:
                        return Response({
                                "message": (
                                    f"Available {pending_alt.get('brand')} models in Muscat: "
                                    + ", ".join(f"{i['model']} ({i['count']})" for i in model_options)
                                    + ". Which one should I show?"
                                ),
                            "conversation_id": conversation_id,
                            "has_results": False,
                            "cars": None,
                            "total_count": sum(int(i["count"]) for i in model_options),
                            "ready_to_query": True,
                            "user_role": pending_role,
                            "analysis_data": None,
                        }, status=status.HTTP_200_OK)
                    selected_model = _pick_model_option_from_turn(message, model_options)
                    if not selected_model and is_any_year and model_options:
                        selected_model = dict(model_options[0])
                    if selected_model:
                        selected_query_model = str(selected_model.get("query_model") or selected_model.get("model") or "").strip()
                        selected_label = str(selected_model.get("model") or selected_query_model).strip()
                        pending_fields["model"] = selected_query_model
                        pending_fields.pop("year", None)
                        alt_analysis, _ = _run_search_with_relaxation(pending_fields, pending_role)
                        if alt_analysis and alt_analysis.get("total_active_ads", 0) > 0:
                            _set_session_fields(
                                conversation_id,
                                updates={"model": selected_query_model},
                                remove_keys=("year",),
                            )
                            _clear_pending_alternative(conversation_id)
                            return Response({
                                "message": f"Showing {pending_alt.get('brand')} {selected_label} listings now.",
                                "conversation_id": conversation_id,
                                "has_results": True,
                                "cars": None,
                                "total_count": alt_analysis["total_active_ads"],
                                "ready_to_query": True,
                                "user_role": pending_role,
                                "analysis_data": alt_analysis,
                            }, status=status.HTTP_200_OK)

                        refreshed_options = _find_brand_model_options(
                            pending_fields,
                            token=str(pending_alt.get("requested_model") or pending_fields.get("model") or ""),
                        )
                        if refreshed_options:
                            _set_pending_alternative(conversation_id, {
                                "kind": "model",
                                "brand": pending_alt.get("brand"),
                                "requested_model": pending_alt.get("requested_model"),
                                "fields": {k: v for k, v in pending_fields.items() if k != "model" and k != "year"},
                                "model_options": refreshed_options,
                                "role": pending_role,
                            })
                            return Response({
                                "message": _format_model_options_prompt(
                                    {
                                        "brand": pending_alt.get("brand"),
                                        "model": pending_alt.get("requested_model"),
                                        "year": pending_alt.get("requested_year"),
                                    },
                                    refreshed_options,
                                ),
                                "conversation_id": conversation_id,
                                "has_results": False,
                                "cars": None,
                                "total_count": sum(int(i["count"]) for i in refreshed_options),
                                "ready_to_query": True,
                                "user_role": pending_role,
                                "analysis_data": None,
                            }, status=status.HTTP_200_OK)

                        _clear_pending_alternative(conversation_id)
                        return Response({
                            "message": "I couldn't load listings for that option. Please choose another model.",
                            "conversation_id": conversation_id,
                            "has_results": False,
                            "cars": None,
                            "total_count": 0,
                            "ready_to_query": True,
                            "user_role": pending_role,
                            "analysis_data": None,
                        }, status=status.HTTP_200_OK)

                    # For pending model choices, don't fall through into year-flow handling.
                    if is_affirmative or is_flexible or is_any_year:
                        return Response({
                            "message": "Please pick one of these models so I can show matching listings.",
                            "conversation_id": conversation_id,
                            "has_results": False,
                            "cars": None,
                            "total_count": sum(int(i["count"]) for i in model_options),
                            "ready_to_query": True,
                            "user_role": pending_role,
                            "analysis_data": None,
                        }, status=status.HTTP_200_OK)

                if pending_kind != "model" and (is_affirmative or is_flexible or is_any_year):
                    pending_requested_year = pending_alt.get("requested_year")
                    pending_alt_year = pending_alt.get("alt_year")
                    alt_analysis, _ = _run_search_with_relaxation(pending_fields, pending_role)
                    if alt_analysis and alt_analysis.get("total_active_ads", 0) > 0:
                        if pending_alt_year:
                            _set_session_year(conversation_id, int(pending_alt_year))
                        _clear_pending_alternative(conversation_id)
                        return Response({
                            "message": (
                                f"I couldn't find {pending_alt.get('brand')} {pending_alt.get('model')} "
                                f"{pending_requested_year}. Showing {pending_alt.get('brand')} "
                                f"{pending_alt.get('model')} {pending_alt_year} listings instead."
                            ),
                            "conversation_id": conversation_id,
                            "has_results": True,
                            "cars": None,
                            "total_count": alt_analysis["total_active_ads"],
                            "ready_to_query": True,
                            "user_role": pending_role,
                            "analysis_data": alt_analysis,
                        }, status=status.HTTP_200_OK)

                    _clear_pending_alternative(conversation_id)
                    return Response({
                        "message": "I still couldn't find listings for that alternative year. Please try another year.",
                        "conversation_id": conversation_id,
                        "has_results": False,
                        "cars": None,
                        "total_count": 0,
                        "ready_to_query": True,
                        "user_role": pending_role,
                        "analysis_data": None,
                    }, status=status.HTTP_200_OK)

            # User moved on; clear stale pending suggestion context.
            if pending_alt and not is_affirmative and not is_flexible and not is_any_year:
                _clear_pending_alternative(conversation_id)

            result = process_message(message, conversation_id)
            result["fields"] = _apply_latest_model_hint(result.get("fields") or {}, message)

            response_data = {
                "message": result["message"],
                "conversation_id": conversation_id,
                "has_results": False,
                "cars": None,
                "total_count": 0,
                "ready_to_query": result["ready_to_query"],
                "user_role": result.get("user_role"),
                "analysis_data": None,
            }

            if result["ready_to_query"]:
                try:
                    analysis, used_fields = _run_search_with_relaxation(result["fields"], result.get("user_role", "buyer"))
                    if analysis and analysis["total_active_ads"] > 0:
                        _clear_pending_alternative(conversation_id)
                        response_data["has_results"] = True
                        response_data["analysis_data"] = analysis
                        response_data["total_count"] = analysis["total_active_ads"]
                        response_data["message"] = _format_results_message(used_fields, analysis["total_active_ads"])
                    else:
                        brand = str(used_fields.get("brand") or "").strip()
                        model = str(used_fields.get("model") or "").strip()
                        year = used_fields.get("year")
                        model_options = _find_brand_model_options(used_fields)
                        if brand and model and model_options:
                            _set_pending_alternative(conversation_id, {
                                "kind": "model",
                                "brand": brand,
                                "requested_model": model,
                                "requested_year": int(year) if year else None,
                                "fields": {k: v for k, v in used_fields.items() if k not in {"model", "year"}},
                                "model_options": model_options,
                                "role": result.get("user_role", "buyer"),
                            })
                            response_data["message"] = _format_model_options_prompt(used_fields, model_options)
                            response_data["total_count"] = sum(int(i["count"]) for i in model_options)
                            return Response(response_data, status=status.HTTP_200_OK)
                        alt_years = _find_alternative_years(used_fields)

                        if brand and model and year and alt_years:
                            picked_year = _pick_best_alternative_year(int(year), alt_years)
                            alt_fields = dict(used_fields)
                            alt_fields["year"] = picked_year
                            _set_pending_alternative(conversation_id, {
                                "kind": "year",
                                "brand": brand,
                                "model": model,
                                "requested_year": int(year),
                                "alt_year": int(picked_year),
                                "fields": alt_fields,
                                "role": result.get("user_role", "buyer"),
                            })
                            years_txt = ", ".join(str(y) for y in alt_years)
                            response_data["message"] = (
                                f"I couldn't find {brand} {model} {year}. "
                                f"I do have listings for {years_txt}. Would you like to see those instead?"
                            )
                        elif brand and model and year:
                            response_data["message"] = (
                                f"I couldn't find any {brand} {model} {year} listings right now."
                            )
                        elif brand and model:
                            response_data["message"] = (
                                f"I couldn't find any {brand} {model} listings right now."
                            )
                        else:
                            response_data["message"] = (
                                "No cars found matching those filters. Try adjusting your criteria."
                            )
                except Exception as e:
                    logger.error(f"Search failed: {e}", exc_info=True)
                    response_data["message"] = "I had trouble searching. Could you try again?"
            else:
                try:
                    used_fields = dict(result.get("fields") or {})
                    used_brand = (used_fields.get("brand") or "").strip()
                    used_brand_ids = _find_brand_ids([used_brand]) if used_brand else []
                    used_fields = shared_normalize_fields_for_search(used_fields, used_brand_ids)
                    brand = str(used_fields.get("brand") or "").strip()
                    model = str(used_fields.get("model") or "").strip()
                    role = result.get("user_role", "buyer")

                    # If we already have brand+model, run DB-grounded search immediately
                    # (year is optional unless user explicitly constrains it).
                    if brand and model:
                        query_fields = dict(used_fields)
                        if query_fields.get("year") is None or is_flexible or bool(_ANY_YEAR_RE.search(message or "")):
                            query_fields.pop("year", None)
                        analysis, search_fields = _run_search_with_relaxation(query_fields, role)
                        if analysis and analysis.get("total_active_ads", 0) > 0:
                            _clear_pending_alternative(conversation_id)
                            _set_session_fields(
                                conversation_id,
                                updates={"brand": search_fields.get("brand"), "model": search_fields.get("model")},
                                remove_keys=("year",) if search_fields.get("year") is None else (),
                            )
                            response_data["has_results"] = True
                            response_data["analysis_data"] = analysis
                            response_data["total_count"] = analysis["total_active_ads"]
                            response_data["ready_to_query"] = True
                            response_data["message"] = _format_results_message(search_fields, analysis["total_active_ads"])
                            return Response(response_data, status=status.HTTP_200_OK)

                        model_options = _find_brand_model_options(used_fields)
                        if model_options:
                            _set_pending_alternative(conversation_id, {
                                "kind": "model",
                                "brand": brand,
                                "requested_model": model,
                                "requested_year": used_fields.get("year"),
                                "fields": {k: v for k, v in used_fields.items() if k not in {"model", "year"}},
                                "model_options": model_options,
                                "role": role,
                            })
                            response_data["message"] = _format_model_options_prompt(used_fields, model_options)
                            response_data["total_count"] = sum(int(i["count"]) for i in model_options)
                            return Response(response_data, status=status.HTTP_200_OK)

                    if brand and is_model_list_intent:
                        model_options = _find_brand_model_options(used_fields, token="")
                        if model_options:
                            _set_pending_alternative(conversation_id, {
                                "kind": "model",
                                "brand": brand,
                                "requested_model": "",
                                "requested_year": None,
                                "fields": {k: v for k, v in used_fields.items() if k not in {"model", "year"}},
                                "model_options": model_options,
                                "role": result.get("user_role", "buyer"),
                            })
                            response_data["message"] = (
                                f"Available {brand} models in Muscat: "
                                + ", ".join(f"{i['model']} ({i['count']})" for i in model_options)
                                + ". Which one do you want to see?"
                            )
                            response_data["total_count"] = sum(int(i["count"]) for i in model_options)
                except Exception:
                    logger.warning("Model-list intent handling failed", exc_info=True)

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
            "model": os.getenv("OPENROUTER_MODEL", "openai/gpt-5.2"),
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
        _clear_pending_alternative(str(conversation_id))
        return Response({"message": "Conversation cleared."})
