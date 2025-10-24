"""
Celery tasks for car data maintenance.
"""
import logging
from datetime import datetime, timedelta

from celery import shared_task
from django.utils import timezone

from .models import Car

logger = logging.getLogger(__name__)


@shared_task
def mark_deprecated_cars():
    """
    Mark cars as deprecated if they haven't been updated recently.
    Cars not updated in the last 7 days are considered deprecated.
    """
    logger.info("Starting deprecated cars check...")
    
    # Calculate cutoff date (7 days ago)
    cutoff_date = timezone.now() - timedelta(days=7)
    
    # Find cars that haven't been updated since cutoff
    old_cars = Car.objects.filter(
        updated_at__lt=cutoff_date,
        is_deleted=False
    )
    
    count = old_cars.count()
    logger.info(f"Found {count} cars not updated since {cutoff_date}")
    
    if count > 0:
        # Mark them as deleted
        updated = old_cars.update(
            is_deleted=True,
            deleted_at=timezone.now()
        )
        logger.info(f"Marked {updated} cars as deprecated")
    else:
        logger.info("No deprecated cars found")
    
    return {
        'checked_at': timezone.now().isoformat(),
        'cutoff_date': cutoff_date.isoformat(),
        'deprecated_count': count
    }


@shared_task
def cleanup_old_deprecated_cars():
    """
    Permanently delete cars that have been deprecated for more than 30 days.
    """
    logger.info("Starting cleanup of old deprecated cars...")
    
    # Calculate cutoff date (30 days ago)
    cutoff_date = timezone.now() - timedelta(days=30)
    
    # Find cars deleted more than 30 days ago
    old_deleted_cars = Car.objects.filter(
        is_deleted=True,
        deleted_at__lt=cutoff_date
    )
    
    count = old_deleted_cars.count()
    logger.info(f"Found {count} cars to permanently delete")
    
    if count > 0:
        old_deleted_cars.delete()
        logger.info(f"Permanently deleted {count} cars")
    else:
        logger.info("No old deprecated cars to delete")
    
    return {
        'cleaned_at': timezone.now().isoformat(),
        'cutoff_date': cutoff_date.isoformat(),
        'deleted_count': count
    }
