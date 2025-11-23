"""
Landing wizard API endpoints for multi-step car search.
"""
import re
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from django.db.models import Q
from apps.cars.models import Car, Brand


def get_matching_brand_ids(car_make):
    """Get brand IDs that match the given car make (normalized matching)."""
    if not car_make:
        return []
    normalized_make = re.sub(r'[\s\-]', '', car_make.lower())
    brand_ids = []
    for brand in Brand.objects.all():
        normalized_name = re.sub(r'[\s\-]', '', brand.name.lower())
        normalized_slug = re.sub(r'[\s\-]', '', brand.slug.lower()) if brand.slug else ''
        if (normalized_make in normalized_name or
            normalized_name in normalized_make or
            normalized_make in normalized_slug or
            car_make.lower() in brand.name.lower() or
            car_make.lower() == brand.slug.lower()):
            brand_ids.append(brand.id)
    return brand_ids


@api_view(['GET'])
@permission_classes([AllowAny])
def get_makes(request):
    """Get available car makes/brands."""
    # Base queryset
    queryset = Car.objects.filter(is_available=True)
    
    # Get distinct brands
    makes = queryset.values_list('brand__name', flat=True).distinct().order_by('brand__name')
    makes = [m for m in makes if m]  # Remove nulls
    
    # Format response to match frontend expectation
    makes_list = [{'value': m, 'label': m} for m in makes]
    
    return Response({
        'makes': makes_list,
        'count': len(makes_list)
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def get_body_types(request):
    """Get available body types filtered by brand and role."""
    car_make = request.GET.get('car_make', '').strip()
    role = request.GET.get('role', 'buyer')
    
    # Base queryset
    queryset = Car.objects.filter(is_available=True)
    
    # Filter by brand if provided (normalized matching)
    if car_make:
        brand_ids = get_matching_brand_ids(car_make)
        if brand_ids:
            queryset = queryset.filter(brand_id__in=brand_ids)

    # Get distinct body types (body_type is ForeignKey to BodyType model)
    body_types = queryset.values_list('body_type__name', flat=True).distinct().order_by('body_type__name')
    body_types = [bt for bt in body_types if bt]  # Remove nulls
    
    return Response({
        'body_types': body_types,
        'count': len(body_types)
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def get_models(request):
    """Get available models filtered by brand and body type."""
    car_make = request.GET.get('car_make', '').strip()
    body_type = request.GET.get('body_type', '').strip()
    
    # Treat 'undefined' string as empty (frontend sends this)
    if body_type == 'undefined':
        body_type = ''
    
    # Base queryset
    queryset = Car.objects.filter(is_available=True)
    
    # Filter by brand (normalized matching)
    if car_make:
        brand_ids = get_matching_brand_ids(car_make)
        if brand_ids:
            queryset = queryset.filter(brand_id__in=brand_ids)

    # Filter by body type only if not undefined (body_type is ForeignKey)
    if body_type:
        queryset = queryset.filter(body_type__name__iexact=body_type)

    # Get distinct models
    models = queryset.values_list('model__name', flat=True).distinct().order_by('model__name')
    models = [m for m in models if m]  # Remove nulls
    
    return Response({
        'models': models,
        'count': len(models)
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def get_years(request):
    """Get available years filtered by brand, model, and body type."""
    car_make = request.GET.get('car_make', '').strip()
    body_type = request.GET.get('body_type', '').strip()
    model = request.GET.get('model', '').strip()
    
    # Treat 'undefined' string as empty
    if body_type == 'undefined':
        body_type = ''
    if model == 'undefined':
        model = ''
    
    # Base queryset
    queryset = Car.objects.filter(is_available=True, year__isnull=False)
    
    # Filter by brand (normalized matching)
    if car_make:
        brand_ids = get_matching_brand_ids(car_make)
        if brand_ids:
            queryset = queryset.filter(brand_id__in=brand_ids)

    # Filter by body type only if not undefined (body_type is ForeignKey)
    if body_type:
        queryset = queryset.filter(body_type__name__iexact=body_type)

    # Filter by model only if not undefined
    if model:
        queryset = queryset.filter(model__name__iexact=model)
    
    # Get distinct years
    years = queryset.values_list('year', flat=True).distinct().order_by('-year')
    years = [y for y in years if y]  # Remove nulls
    
    return Response({
        'years': list(years),
        'count': len(years)
    })
