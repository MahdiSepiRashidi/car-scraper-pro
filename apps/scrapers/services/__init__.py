"""
Scraper services package.

This package contains the scraper service implementations for different
car listing platforms. Each platform has its own scraper service that
handles the specific requirements and data extraction methods.

Services:
    BaseScraper: Abstract base class for all scrapers
    DubizzleScraper: Scraper for Dubizzle platform
    OpenSooqScraper: Scraper for OpenSooq platform  
    SooqCarsScraper: Scraper for SooqCars platform
"""

from .base_scraper import BaseScraper, ScrapingConfig, ScrapingResult
from .dubizzle_scraper import DubizzleScraper
from .opensooq_scraper import OpenSooqScraper
from .sooqcars_scraper import SooqCarsScraper

__all__ = [
    'BaseScraper',
    'ScrapingConfig', 
    'ScrapingResult',
    'DubizzleScraper',
    'OpenSooqScraper',
    'SooqCarsScraper',
]