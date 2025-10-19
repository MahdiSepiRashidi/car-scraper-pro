"""
Field mappers package.

This package contains field mapping utilities that convert raw scraped data
from each platform into a standardized internal format. Each platform has
its own mapper that handles the specific data formats and field names.

Mappers:
    BaseMapper: Abstract base class for all mappers
    DubizzleMapper: Field mapper for Dubizzle data
    OpenSooqMapper: Field mapper for OpenSooq data
    SooqCarsMapper: Field mapper for SooqCars data
"""

from .base_mapper import BaseFieldMapper
from .dubizzle_mapper import DubizzleFieldMapper
from .opensooq_mapper import OpenSooqFieldMapper
from .sooqcars_mapper import SooqCarsFieldMapper

__all__ = [
    'BaseFieldMapper',
    'DubizzleFieldMapper', 
    'OpenSooqFieldMapper',
    'SooqCarsFieldMapper',
]