import re

from apps.cars.models import Brand, CarModel


def normalize_for_matching(text: str) -> str:
    """Normalize text for fuzzy containment matching."""
    return re.sub(r"[\s\-]", "", (text or "").lower())


def get_matching_brand_ids(brand_names: list[str]) -> list[int]:
    """Resolve brand names to Brand IDs using normalized fuzzy matching."""
    ids: list[int] = []
    for brand_name in brand_names:
        if not brand_name:
            continue
        normalized_input = normalize_for_matching(brand_name)
        raw_input = brand_name.lower()
        for brand in Brand.objects.all():
            normalized_name = normalize_for_matching(brand.name)
            normalized_slug = normalize_for_matching(brand.slug or "")
            if (
                normalized_input in normalized_name
                or normalized_name in normalized_input
                or normalized_input in normalized_slug
                or raw_input in brand.name.lower()
                or (brand.slug and raw_input == brand.slug.lower())
            ):
                ids.append(brand.id)
    return ids


def get_matching_model_ids(model_names: list[str]) -> list[int]:
    """Resolve model names to CarModel IDs using normalized fuzzy matching."""
    ids: list[int] = []
    for model_name in model_names:
        if not model_name:
            continue
        normalized_search = normalize_for_matching(model_name)
        raw_input = model_name.lower()
        for model in CarModel.objects.all():
            normalized_name = normalize_for_matching(model.name)
            if (
                normalized_search in normalized_name
                or normalized_name in normalized_search
                or raw_input in model.name.lower()
            ):
                ids.append(model.id)
    return ids
