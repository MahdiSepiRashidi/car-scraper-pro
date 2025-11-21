"""
Django ORM adapter for chat agent's car repository.
"""
import logging
from typing import List
from apps.cars.models import Car
from django.db.models import Q

logger = logging.getLogger(__name__)


class CarQuery:
    """Query object for car searches."""
    
    def __init__(self, car_make: List[str] = None, platforms: List[str] = None,
                 model: List[str] = None, year: List[int] = None,
                 condition: List[str] = None, body_type: List[str] = None,
                 min_price: float = None, max_price: float = None,
                 min_mileage: int = None, max_mileage: int = None,
                 city: List[str] = None, location: List[str] = None,
                 fuel_type: List[str] = None, transmission: List[str] = None,
                 color: List[str] = None, min_seats: int = None, max_seats: int = None):
        self.car_make = car_make or []
        self.platforms = platforms or []
        self.model = model or []
        self.year = year or []
        self.condition = condition or []
        self.body_type = body_type or []
        self.min_price = min_price
        self.max_price = max_price
        self.min_mileage = min_mileage
        self.max_mileage = max_mileage
        self.city = city or []
        self.location = location or []
        self.fuel_type = fuel_type or []
        self.transmission = transmission or []
        self.color = color or []
        self.min_seats = min_seats
        self.max_seats = max_seats


class DjangoCarRepository:
    """Repository that adapts Django ORM to agent's interface."""
    
    def count(self, query: CarQuery) -> int:
        """Count total cars matching query without limits."""
        try:
            qs = self._build_queryset(query)
            return qs.count()
        except Exception as e:
            logger.error(f"Error counting cars: {e}")
            return 0
    
    def _build_queryset(self, query: CarQuery):
        """Build queryset from query (shared logic)."""
        qs = Car.objects.filter(is_available=True)
        
        if query.car_make:
            brand_q = Q()
            for make in query.car_make:
                brand_q |= Q(brand__name__icontains=make)
            qs = qs.filter(brand_q)
        
        if query.platforms:
            qs = qs.filter(platform__name__in=query.platforms)
        
        if query.model:
            model_q = Q()
            for model_name in query.model:
                model_q |= Q(model__name__icontains=model_name)
            qs = qs.filter(model_q)
        
        if query.year:
            qs = qs.filter(year__in=query.year)
        
        if query.condition:
            qs = qs.filter(condition__in=query.condition)
        
        if query.body_type:
            body_q = Q()
            for bt in query.body_type:
                body_q |= Q(body_type__name__icontains=bt)
            qs = qs.filter(body_q)
        
        if query.min_price is not None:
            qs = qs.filter(price__gte=query.min_price)
        
        if query.max_price is not None:
            qs = qs.filter(price__lte=query.max_price)
        
        if query.min_mileage is not None:
            qs = qs.filter(mileage__gte=query.min_mileage)
        
        if query.max_mileage is not None:
            qs = qs.filter(mileage__lte=query.max_mileage)
        
        if query.city:
            city_q = Q()
            for c in query.city:
                city_q |= Q(city__icontains=c)
            qs = qs.filter(city_q)
        
        if query.location:
            location_q = Q()
            for loc in query.location:
                location_q |= Q(location__icontains=loc)
            qs = qs.filter(location_q)
        
        if query.fuel_type:
            qs = qs.filter(fuel_type__in=query.fuel_type)
        
        if query.transmission:
            qs = qs.filter(transmission__in=query.transmission)
        
        if query.color:
            color_q = Q()
            for c in query.color:
                color_q |= Q(color__icontains=c)
            qs = qs.filter(color_q)
        
        if query.min_seats is not None:
            qs = qs.filter(number_of_seats__gte=query.min_seats)
        
        if query.max_seats is not None:
            qs = qs.filter(number_of_seats__lte=query.max_seats)
        
        return qs
    
    def find_all(self, query: CarQuery) -> List:
        """Find cars matching the query (returns top 100 for performance)."""
        try:
            qs = self._build_queryset(query)
            qs = qs.select_related('brand', 'model', 'platform', 'body_type')
            qs = qs.prefetch_related('car_images')  # Prefetch images for efficiency
            
            # Limit to 100 for performance
            qs = qs[:100]
            
            cars = [CarAdapter(car) for car in qs]
            return cars
            
        except Exception as e:
            logger.error(f"Error finding cars: {e}", exc_info=True)
            return []


class CarAdapter:
    """Adapter that makes Django Car model compatible with agent."""
    
    def __init__(self, django_car: Car):
        self._car = django_car
    
    @property
    def id(self):
        return self._car.id
    
    @property
    def car_make(self):
        return self._car.brand.name
    
    @property
    def model(self):
        return self._car.model.name
    
    @property
    def year(self):
        return self._car.year
    
    @property
    def price(self):
        return PriceAdapter(self._car.price, self._car.currency)
    
    @property
    def platform(self):
        return self._car.platform.name
    
    @property
    def url(self):
        return self._car.listing_url
    
    @property
    def city(self):
        return getattr(self._car, 'city', '') or getattr(self._car, 'location', '') or ""
    
    @property
    def car_images(self):
        """Return related car images."""
        return self._car.car_images

    @property
    def image_url(self):
        """Get the main image URL or first image from list."""
        if getattr(self._car, 'main_image_url', None):
            return self._car.main_image_url
        
        images = getattr(self._car, 'images', [])
        if images and isinstance(images, list) and len(images) > 0:
            return images[0]
            
        return None


class PriceAdapter:
    """Adapter for price object."""
    
    def __init__(self, amount, currency):
        self.amount = float(amount)
        self.currency = currency
