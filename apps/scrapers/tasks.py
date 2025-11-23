"""
Celery tasks for scraping operations.
"""

import logging
from typing import List

from amqp import namedtuple
from celery import shared_task
from django.utils import timezone

from apps.common.exceptions import ScrapingError

from .models import Platform, ScrapingJob
from .services.base_scraper import BaseScraper, ScrapingConfig
from .services.dubizzle_scraper import DubizzleScraper
from .services.opensooq_scraper import OpenSooqScraper
from .services.sooqcars_scraper import SooqCarsScraper

logger = logging.getLogger(__name__)


@shared_task
def run_dubizzle_scraper():
    """Run Dubizzle scraper"""
    config = ScrapingConfig(
        platform_name="dubizzle",
        base_url="https://www.dubizzle.com.om/en/vehicles/cars-for-sale/",
        max_pages=200,
        delay_between_requests=1.0,
        max_retries=3,
    )
    scraper = DubizzleScraper(config)
    scraper.run_scraping()


@shared_task
def run_opensooq_scraper():
    """Run OpenSooq scraper"""
    config = ScrapingConfig(
        platform_name="opensooq",
        base_url="https://om.opensooq.com/en/cars/cars-for-sale",
        max_pages=200,
        delay_between_requests=1.0,
        max_retries=3,
    )
    scraper = OpenSooqScraper(config)
    scraper.run_scraping()


@shared_task
def run_sooqcars_scraper():
    """Run SooqCars scraper"""
    config = ScrapingConfig(
        platform_name="sooqcars",
        base_url="https://app.sooq-cars.com/api/v2/ready-car/filters",
        max_pages=100,
        delay_between_requests=2.0,
        max_retries=3,
    )
    scraper = SooqCarsScraper(config)
    scraper.run_scraping()


@shared_task
def run_scrapers():
    """
    Runs Scrappers for all needed sites every 48 hours
    """
    platform_t = namedtuple( "platform", ( "name", "base_url", "max_pages_per_run", "delay_between_requests", "max_retries",),)
    platforms: List[platform_t] = [
        platform_t(
            name="dubizzle",
            base_url="https://www.dubizzle.com.om/en/vehicles/cars-for-sale/",
            max_pages_per_run=600,
            max_retries=3,
            delay_between_requests=1.0,
        ),
        # platform_t( name="sooqcars", base_url="https://app.sooq-cars.com/api/v2/ready-car/filters", max_pages_per_run=100, max_retries=3, delay_between_requests=2.0,),
        platform_t(
            name="opensooq",
            base_url="https://om.opensooq.com/en/cars/cars-for-sale",
            max_pages_per_run=600,
            max_retries=3,
            delay_between_requests=1.0,
        ),
    ]

    scrapper: BaseScraper | None = None
    for platform in platforms:
        config = ScrapingConfig( platform_name=platform.name, base_url=platform.base_url, max_pages=platform.max_pages_per_run, delay_between_requests=platform.delay_between_requests, max_retries=platform.max_retries,)
        platform_name_normalized = platform.name.lower()
        if "dubizzle" in platform_name_normalized:
            scrapper = DubizzleScraper(config)
        elif "opensooq" in platform_name_normalized:
            scrapper = OpenSooqScraper(config)
        elif "sooqcars" in platform_name_normalized:
            scrapper = SooqCarsScraper(config)

        else:
            raise ScrapingError(
                f"No scraper implementation found for platform: {platform.name}"
            )
        scrapper.run_scraping()


@shared_task
def run_platform_scraper(platform_name: str):
    """
    Run scraper for a specific platform by name.
    """
    try:
        platform = Platform.objects.get(name=platform_name)
        config = ScrapingConfig.from_platform(platform)
        
        platform_name_normalized = platform.name.lower()
        scraper = None
        
        if "dubizzle" in platform_name_normalized:
            scraper = DubizzleScraper(config)
        elif "opensooq" in platform_name_normalized:
            scraper = OpenSooqScraper(config)
        elif "sooqcars" in platform_name_normalized:
            scraper = SooqCarsScraper(config)
        else:
            logger.error(f"No scraper implementation found for platform: {platform_name}")
            return

        scraper.run_scraping()
        
    except Platform.DoesNotExist:
        logger.error(f"Platform {platform_name} not found")
    except Exception as e:
        logger.error(f"Error running scraper for {platform_name}: {e}")

