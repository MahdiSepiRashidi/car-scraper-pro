import re
from difflib import SequenceMatcher

from apps.cars.models import Car


def normalize_token(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").strip().lower())


def resolve_model_name_for_brand(brand_ids: list[int], model_hint: str, year: int | None = None) -> str:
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

    norm_to_name = {normalize_token(name): name for name in model_names}
    hint_norm = normalize_token(model_hint)

    if hint_norm in norm_to_name:
        return norm_to_name[hint_norm]

    if re.fullmatch(r"[a-z]", hint_norm):
        pref = f"model{hint_norm}"
        for model_norm, model_name in norm_to_name.items():
            if model_norm == pref:
                return model_name
        return model_hint

    candidates = [hint_norm]
    if re.fullmatch(r"\d{1,3}", hint_norm):
        candidates.extend([f"t{hint_norm[-1]}", f"x{hint_norm}"])
        if hint_norm.startswith("1") and len(hint_norm) > 1:
            candidates.append(f"t{hint_norm[1:]}")

    for c in candidates:
        if c in norm_to_name:
            return norm_to_name[c]

    if hint_norm in {"modelx", "models", "modely", "model3"}:
        return model_hint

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


def normalize_fields_for_search(fields: dict, brand_ids: list[int]) -> dict:
    """
    Normalize extracted search fields against current inventory for matched brands.
    """
    normalized = dict(fields or {})
    brand = (normalized.get("brand") or "").strip()
    model = (normalized.get("model") or "").strip()
    year = normalized.get("year")

    if not brand or not model or not brand_ids:
        return normalized

    resolved_model = resolve_model_name_for_brand(brand_ids, model, year)
    normalized["model"] = resolved_model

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
