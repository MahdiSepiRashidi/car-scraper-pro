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

import requests
from django.core.cache import cache
from django.db import models
from django.db.models import Avg, Case, Count, Q, Value, When
from django.utils.timezone import now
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
_ALT_SUGGESTION_TTL = 600
_OPTIONAL_FILTER_KEYS = ("body_type", "fuel_type", "transmission", "color", "min_mileage", "max_mileage")
_AFFIRMATIVE_RE = re.compile(
    r"^\s*(yes|yep|yeah|yup|ok|okay|sure|please do|go ahead|show me|show them)\s*[.!]?\s*$",
    re.IGNORECASE,
)
_DEFAULT_CITY = "Muscat"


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


def _normalize_token(value: str) -> str:
    return re.sub(r"[\s\-_]", "", (value or "").strip().lower())


def _resolve_model_name_for_brand(brand_ids: list[int], model_hint: str, year: int | None = None) -> str:
    """Map noisy model hints to real DB model names for a brand."""
    model_hint = (model_hint or "").strip()
    if not model_hint:
        return model_hint

    qs = Car.objects.filter(
        is_available=True,
        is_deleted=False,
        brand_id__in=brand_ids,
    )
    if year:
        qs = qs.filter(year=int(year))

    model_names = list(
        qs.exclude(model__name__isnull=True)
        .exclude(model__name__exact="")
        .values_list("model__name", flat=True)
        .distinct()
    )
    if not model_names:
        return model_hint

    norm_to_name = {_normalize_token(name): name for name in model_names}
    hint_norm = _normalize_token(model_hint)

    if hint_norm in norm_to_name:
        return norm_to_name[hint_norm]

    candidates = [hint_norm]
    if re.fullmatch(r"\d{1,3}", hint_norm):
        candidates.extend([f"t{hint_norm[-1]}", f"x{hint_norm}"])
        if hint_norm.startswith("1") and len(hint_norm) > 1:
            candidates.append(f"t{hint_norm[1:]}")

    for c in candidates:
        if c in norm_to_name:
            return norm_to_name[c]

    scored = sorted(
        (
            (
                SequenceMatcher(None, hint_norm, model_norm).ratio(),
                model_name,
            )
            for model_norm, model_name in norm_to_name.items()
        ),
        key=lambda x: x[0],
        reverse=True,
    )
    if scored and scored[0][0] >= 0.72:
        return scored[0][1]

    return model_hint


def _normalize_fields_for_search(fields: dict) -> dict:
    """Normalize extracted fields against inventory to reduce wrong matches."""
    normalized = dict(fields or {})
    brand = (normalized.get("brand") or "").strip()
    model = (normalized.get("model") or "").strip()
    year = normalized.get("year")

    if not brand or not model:
        return normalized

    brand_ids = _find_brand_ids([brand])
    if not brand_ids:
        return normalized

    resolved_model = _resolve_model_name_for_brand(brand_ids, model, year)
    normalized["model"] = resolved_model

    # Body type is frequently inferred; drop it when it conflicts with actual inventory.
    body_type = (normalized.get("body_type") or "").strip()
    if body_type:
        has_matching_body_type = Car.objects.filter(
            is_available=True,
            is_deleted=False,
            brand_id__in=brand_ids,
            model__name__icontains=resolved_model,
            body_type__name__icontains=body_type,
        ).exists()
        if not has_matching_body_type:
            normalized.pop("body_type", None)

    return normalized


def _build_filtered_qs(fields: dict, require_brand: bool = True):
    qs = Car.objects.filter(is_available=True, is_deleted=False)

    city = str(fields.get("city") or _DEFAULT_CITY).strip()
    if city:
        qs = qs.filter(Q(city__icontains=city) | Q(location__icontains=city))

    brand_ids = _find_brand_ids([fields["brand"]]) if fields.get("brand") else []
    if fields.get("brand"):
        if brand_ids:
            qs = qs.filter(brand_id__in=brand_ids)
        else:
            return None
    elif require_brand:
        return None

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

    return qs


def _count_partial_matches(fields: dict) -> tuple[int | None, dict]:
    normalized = _normalize_fields_for_search(fields)
    if not normalized.get("brand"):
        return None, normalized
    qs = _build_filtered_qs(normalized, require_brand=True)
    if qs is None:
        return 0, normalized
    return qs.count(), normalized


def _extract_family_token(user_message: str, fields: dict) -> str | None:
    raw_message = str(user_message or "").strip()
    msg_token = re.sub(r"[^a-z0-9]+", "", raw_message.lower())
    if msg_token:
        # Prefer a fresh, explicit shorthand turn (e.g., "S", "S-500")
        # over possibly stale model state from earlier turns.
        if len(msg_token) <= 6 and (len(msg_token) <= 2 or bool(re.search(r"\d", msg_token))):
            return msg_token

    model_hint = str((fields or {}).get("model") or "").strip()
    model_hint_token = re.sub(r"[^a-z0-9]+", "", model_hint.lower())
    class_match = re.fullmatch(r"([a-z])class", model_hint_token)
    if class_match:
        return class_match.group(1)

    raw = model_hint or raw_message
    token = re.sub(r"[^a-z0-9]+", "", raw.lower())
    if not token:
        return None
    # Use family lookup only for short / shorthand-like tokens (S, S500, X5, etc.).
    if len(token) <= 6 and (len(token) <= 2 or bool(re.search(r"\d", token))):
        return token
    return None


def _model_prefix_variants(token: str) -> list[str]:
    variants = {token}
    m = re.fullmatch(r"([a-z]+)(\d+)", token)
    if m:
        variants.add(f"{m.group(1)} {m.group(2)}")
        variants.add(f"{m.group(1)}-{m.group(2)}")
    return sorted(variants)


def _split_alpha_numeric_token(token: str) -> tuple[str, str]:
    m = re.fullmatch(r"([a-z]+)(\d+)", token or "")
    if not m:
        return "", ""
    return m.group(1), m.group(2)


def _find_model_family_matches(token: str, brand: str | None = None, limit: int = 6) -> dict:
    if not token:
        return {"total": 0, "matches": []}

    qs = Car.objects.filter(is_available=True, is_deleted=False)
    city = _DEFAULT_CITY
    qs = qs.filter(Q(city__icontains=city) | Q(location__icontains=city))

    if brand:
        brand_ids = _find_brand_ids([brand])
        if brand_ids:
            qs = qs.filter(brand_id__in=brand_ids)

    prefix_q = Q()
    for variant in _model_prefix_variants(token):
        prefix_q |= Q(model__name__istartswith=variant)
    qs = qs.filter(prefix_q)

    total = qs.count()
    if total == 0:
        return {"total": 0, "matches": []}

    top = list(
        qs.values("brand__name", "model__name")
        .annotate(total=Count("id"))
        .order_by("-total", "brand__name", "model__name")[:limit]
    )
    return {"total": total, "matches": top}


def _format_family_matches_prompt(token: str, family: dict) -> str:
    total = int(family.get("total") or 0)
    matches = family.get("matches") or []
    if not total or not matches:
        return ""

    top_text = ", ".join(
        f"{item.get('brand__name')} {item.get('model__name')} ({item.get('total')})"
        for item in matches
    )
    return (
        f"I searched models starting with '{token.upper()}' and found {total} listings in Muscat. "
        f"Top matches: {top_text}. Which one should I show?"
    )


def _find_model_family_with_fallback(token: str, brand: str | None = None) -> tuple[str, dict]:
    if not token:
        return token, {"total": 0, "matches": []}

    alpha, digits = _split_alpha_numeric_token(token)
    alpha_digit_prefix = f"{alpha}{digits[:2]}" if alpha and digits else ""

    attempts: list[tuple[str, str | None]] = []
    # Try the strongest interpretation first.
    attempts.append((token, brand))

    # For rich shorthand (C200), only broaden within brand context.
    if brand and alpha_digit_prefix and alpha_digit_prefix != token:
        attempts.append((alpha_digit_prefix, brand))
    if brand and alpha and alpha != token:
        attempts.append((alpha, brand))

    # Single-letter fallback is intentionally limited: it can be too broad
    # for rich alphanumeric tokens (e.g., C200).
    allow_single_letter_fallback = (not digits and len(token) <= 2) or (bool(brand) and len(token) <= 2)
    if allow_single_letter_fallback and len(token) > 1:
        attempts.append((token[0], brand))

    seen = set()
    for tk, br in attempts:
        key = (tk, br or "")
        if key in seen:
            continue
        seen.add(key)
        family = _find_model_family_matches(tk, br)
        if family.get("total", 0) > 0:
            return tk, family
    return token, {"total": 0, "matches": []}


def _append_turn_count_message(base_message: str, total_count: int, fields: dict) -> str:
    if total_count < 0:
        return base_message

    brand = str(fields.get("brand") or "").strip()
    model = str(fields.get("model") or "").strip()
    year = fields.get("year")
    if brand and model and year:
        scope = f"{brand} {model} {year}"
    elif brand and model:
        scope = f"{brand} {model}"
    elif brand:
        scope = f"{brand}"
    else:
        scope = "matching"

    if total_count == 0:
        return (
            f"{base_message} I can't see any {scope} listings in Muscat yet. "
            f"Please add more detail so I can narrow or adjust the search."
        )

    return (
        f"{base_message} Right now I can see {total_count} {scope} listings in Muscat. "
        f"Do you want to see them now, or add more details?"
    )


def _append_ready_count_message(base_message: str, total_count: int, fields: dict) -> str:
    brand = str(fields.get("brand") or "").strip()
    model = str(fields.get("model") or "").strip()
    year = fields.get("year")
    parts = [brand, model, str(year) if year else ""]
    label = " ".join(p for p in parts if p).strip() or "cars"
    return f"{base_message} I found {total_count} {label} listings in Muscat."


def _run_search(fields: dict, role: str) -> dict:
    """Execute car search from agent-extracted fields. Returns analysis_data dict."""
    qs = _build_filtered_qs(fields, require_brand=True)
    if qs is None:
        return None  # no brand match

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
        "platforms": list(
            cars_limited and
            {c.platform.name for c in cars_limited if hasattr(c, "platform") and c.platform}
            or ["All"]
        ),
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


def _run_search_with_relaxation(fields: dict, role: str) -> tuple[dict | None, dict]:
    """
    Try strict search first, then relax optional inferred filters.
    Returns (analysis, fields_used).
    """
    base = _normalize_fields_for_search(fields)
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


def _find_alternative_years(fields: dict) -> list[int]:
    """Find available years for same filters (minus year), scoped to current city."""
    if not fields.get("brand") or not fields.get("model"):
        return []

    normalized = _normalize_fields_for_search(fields)
    base_fields = dict(normalized)
    base_fields.pop("year", None)
    qs = _build_filtered_qs(base_fields, require_brand=True)
    if qs is None:
        return []

    years_qs = (
        qs
        .exclude(year__isnull=True)
        .values_list("year", flat=True)
        .distinct()
        .order_by("-year")
    )
    return [int(y) for y in years_qs]


def _format_available_years_prompt(fields: dict, total_count: int, years: list[int]) -> str:
    brand = str(fields.get("brand") or "").strip()
    model = str(fields.get("model") or "").strip()
    label = " ".join(p for p in [brand, model] if p).strip() or "this car"
    years_text = ", ".join(str(y) for y in years[:8])
    return (
        f"I can see {total_count} {label} listings in Muscat. "
        f"Available years include: {years_text}. Which year do you want?"
    )


def _pick_best_alternative_year(requested_year: int, alt_years: list[int]) -> int:
    """Pick closest available year; prefer newer year on ties."""
    return min(alt_years, key=lambda y: (abs(y - requested_year), -y))


class MultiAgentChatViewSet(viewsets.ViewSet):
    """Car search chat agent."""

    # The public chat API is intentionally unauthenticated, so avoid
    # SessionAuthentication's CSRF enforcement instead of exempting the view.
    authentication_classes = []
    permission_classes = [AllowAny]

    @action(detail=False, methods=["post"], url_path="message", permission_classes=[AllowAny])
    def send_message(self, request):
        # Handle empty/whitespace input gracefully
        raw_msg = (request.data.get("message") or "").strip()
        if not raw_msg:
            return Response({
                "message": "I didn't catch that — could you tell me what car you're looking for?",
                "conversation_id": str(request.data.get("conversation_id") or uuid.uuid4()),
                "has_results": False, "cars": None, "total_count": 0,
                "ready_to_query": False, "user_role": "buyer", "analysis_data": None,
            }, status=status.HTTP_200_OK)

        serializer = ChatMessageRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"error": "Invalid request", "details": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        message = serializer.validated_data["message"]
        conversation_id = str(serializer.validated_data.get("conversation_id") or uuid.uuid4())

        try:
            pending_alt = _get_pending_alternative(conversation_id)
            if pending_alt and bool(_AFFIRMATIVE_RE.match(message)):
                pending_fields = dict(pending_alt.get("fields") or {})
                pending_role = str(pending_alt.get("role") or "buyer")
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
            if pending_alt and not bool(_AFFIRMATIVE_RE.match(message)):
                _clear_pending_alternative(conversation_id)

            result = process_message(message, conversation_id)

            response_data = {
                "message": result["message"],
                "conversation_id": conversation_id,
                "has_results": False,
                "cars": None,
                "total_count": 0,
                "ready_to_query": result["ready_to_query"],
                "user_role": result.get("user_role") or "buyer",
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
                        response_data["message"] = _append_ready_count_message(
                            response_data["message"],
                            analysis["total_active_ads"],
                            used_fields,
                        )
                    else:
                        brand = str(used_fields.get("brand") or "").strip()
                        model = str(used_fields.get("model") or "").strip()
                        year = used_fields.get("year")
                        alt_years = _find_alternative_years(used_fields)

                        if brand and model and year and alt_years:
                            picked_year = _pick_best_alternative_year(int(year), alt_years)
                            alt_fields = dict(used_fields)
                            alt_fields["year"] = picked_year
                            _set_pending_alternative(conversation_id, {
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
                    partial_count, used_fields = _count_partial_matches(result["fields"])
                    family_token = _extract_family_token(message, used_fields)
                    if partial_count is not None:
                        response_data["total_count"] = partial_count
                        turn_type = str(result.get("turn_type") or "normal")
                        brand = str(used_fields.get("brand") or "").strip()
                        model = str(used_fields.get("model") or "").strip()
                        year = used_fields.get("year")
                        if brand and model and year is None and turn_type != "meta":
                            if partial_count == 0:
                                response_data["message"] = (
                                    f"I can't see any {brand} {model} listings in Muscat right now. "
                                    "If you want, tell me a year and I'll double-check, or share another model."
                                )
                            else:
                                years = _find_alternative_years(used_fields)
                                if years:
                                    response_data["message"] = _format_available_years_prompt(
                                        used_fields,
                                        partial_count,
                                        years,
                                    )
                                else:
                                    response_data["message"] = (
                                        f"I can see {partial_count} {brand} {model} listings in Muscat. "
                                        "Which year do you want?"
                                    )
                        else:
                            response_data["message"] = _append_turn_count_message(
                                response_data["message"],
                                partial_count,
                                used_fields,
                            )
                        if partial_count == 0 and family_token:
                            display_token, family = _find_model_family_with_fallback(family_token, brand or None)
                            if family.get("total", 0) > 0:
                                response_data["total_count"] = int(family["total"])
                                response_data["message"] = _format_family_matches_prompt(display_token, family)
                    elif family_token:
                        display_token, family = _find_model_family_with_fallback(family_token, None)
                        if family.get("total", 0) > 0:
                            response_data["total_count"] = int(family["total"])
                            response_data["message"] = _format_family_matches_prompt(display_token, family)
                except Exception as e:
                    logger.error(f"Partial count search failed: {e}", exc_info=True)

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
        return Response({"message": "Conversation cleared."})
