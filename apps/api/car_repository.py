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
                 min_price: float = None, max_price: float = None):
        self.car_make = car_make or []
        self.platforms = platforms or []
        self.model = model or []
        self.year = year or []
        self.condition = condition or []
        self.body_type = body_type or []
        self.min_price = min_price
        self.max_price = max_price


class DjangoCarRepository:
    """Repository that adapts Django ORM to agent's interface."""
    
    def find_all(self, query: CarQuery) -> List:
        """Find cars matching the query."""
        try:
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
            
            qs = qs.select_related('brand', 'model', 'platform', 'body_type')
            qs = qs[:1000]
            
            cars = [CarAdapter(car) for car in qs]
            logger.info(f"Found {len(cars)} cars")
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


class PriceAdapter:
    """Adapter for price object."""
    
    def __init__(self, amount, currency):
        self.amount = float(amount)
        self.currency = currency
