"""
Celery tasks for car data processing.
"""
import logging
from typing import List

from celery import shared_task
from django.db import transaction
from django.db.models import Q, Count, Avg
from django.utils import timezone

from apps.cars.services.car_data_processor import CarDataProcessor
from apps.scrapers.models import RawCarData

from .models import Brand, Car, CarModel

logger = logging.getLogger(__name__)


def process_raw_car_data_batch(raw_data_ids: List[int]):
    """Process a batch of raw car data records."""
    try:
        processor = CarDataProcessor()
        queryset = RawCarData.objects.filter(id__in=raw_data_ids)
        stats = processor.process_batch(queryset, batch_size=len(raw_data_ids))
        return {'success': True, 'processed': stats['successful'], 'failed': stats['failed'], 'stats': stats}
    except Exception as e:
        logger.error(f"Batch processing error: {e}", exc_info=True)
        return {'success': False, 'error': str(e), 'processed': 0}


@shared_task(bind=True, max_retries=3)
def process_raw_car_data_task(self, raw_data_id: int):
    """
    Process a single raw car data record.

    Args:
        raw_data_id: ID of RawCarData to process

    Returns:
        Dictionary with processing result
    """
    try:
        raw_data = RawCarData.objects.get(id=raw_data_id)

        if raw_data.is_processed:
            return {'success': True, 'message': 'Already processed', 'car_id': None}

        processor = CarDataProcessor()
        car = processor.process_raw_data(raw_data)

        if car:
            logger.info(f"Successfully processed raw data {raw_data_id} -> Car {car.id}")
            return {
                'success': True,
                'message': 'Processing completed',
                'car_id': car.id,
                'car_title': str(car)
            }
        else:
            logger.warning(f"Failed to process raw data {raw_data_id}")
            return {'success': False, 'message': 'Processing failed', 'car_id': None}

    except Exception as exc:
        error_msg = f"Error processing raw data {raw_data_id}: {str(exc)}"
        logger.error(error_msg, exc_info=True)

        # Retry logic
        if self.request.retries < self.max_retries:
            countdown = 60 * (2 ** self.request.retries)
            logger.info(f"Retrying in {countdown} seconds")
            raise self.retry(countdown=countdown, exc=exc)

        return {'success': False, 'message': error_msg, 'car_id': None}


@shared_task
def process_raw_car_data_batch_task(raw_data_ids: List[int]):
    """
    Process multiple raw car data records in batch.

    Args:
        raw_data_ids: List of RawCarData IDs to process

    Returns:
        Dictionary with batch processing results
    """
    try:
        logger.info(f"Processing batch of {len(raw_data_ids)} raw car data records")

        results = process_raw_car_data_batch(raw_data_ids)

        logger.info(f"Batch processing completed: {results}")
        return results

    except Exception as e:
        error_msg = f"Batch processing failed: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'error': error_msg}


@shared_task
def process_pending_raw_data():
    """
    Process all pending raw car data that hasn't been processed yet.
    This task should be run periodically to catch up on processing.
    """
    try:
        # Get unprocessed raw data
        pending_data = RawCarData.objects.filter(
            is_processed=False
        ).order_by('created_at')

        total_count = pending_data.count()

        if total_count == 0:
            logger.info("No pending raw data to process")
            return {'success': True, 'message': 'No pending data', 'processed': 0}

        logger.info(f"Found {total_count} pending raw data records")

        # Process in batches of 50
        batch_size = 50
        processed_count = 0

        for i in range(0, total_count, batch_size):
            batch = pending_data[i:i + batch_size]
            batch_ids = [item.id for item in batch]

            # Process batch
            results = process_raw_car_data_batch_task(batch_ids)
            processed_count += results.get('processed', 0)

            logger.info(f"Processed batch {i // batch_size + 1}: {results}")

        return {
            'success': True,
            'message': f'Processed {processed_count}/{total_count} records',
            'processed': processed_count,
            'total': total_count
        }

    except Exception as e:
        error_msg = f"Failed to process pending raw data: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'error': error_msg}


@shared_task
def update_brand_and_model_counts():
    """
    Update car counts for all brands and models.
    Should be run periodically to keep statistics current.
    """
    try:
        logger.info("Updating brand and model car counts")

        # Update brand counts
        brands_updated = 0
        for brand in Brand.objects.all():
            old_count = brand.total_cars
            brand.update_car_count()
            if brand.total_cars != old_count:
                brands_updated += 1

        # Update model counts
        models_updated = 0
        for model in CarModel.objects.all():
            old_count = model.total_cars
            model.update_car_count()
            if model.total_cars != old_count:
                models_updated += 1

        logger.info(f"Updated counts: {brands_updated} brands, {models_updated} models")

        return {
            'success': True,
            'brands_updated': brands_updated,
            'models_updated': models_updated
        }

    except Exception as e:
        error_msg = f"Failed to update counts: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'error': error_msg}


@shared_task
def cleanup_old_cars(hours_old: int = 168):
    """
    Mark old cars as unavailable if they haven't been seen recently.

    Args:
        hours_old: Number of hours without being seen to consider a car old (default: 168 = 7 days)
    """
    try:
        cutoff_date = timezone.now() - timezone.timedelta(hours=hours_old)

        old_cars = Car.objects.filter(
            last_seen_at__lt=cutoff_date,
            is_available=True,
            is_deleted=False
        )

        count = old_cars.count()

        if count > 0:
            old_cars.update(is_available=False)
            logger.info(f"Marked {count} old cars as unavailable")
        else:
            logger.info("No old cars found to mark unavailable")

        return {
            'success': True,
            'cars_deactivated': count,
            'cutoff_date': cutoff_date.isoformat()
        }

    except Exception as e:
        error_msg = f"Failed to cleanup old cars: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'error': error_msg}


@shared_task
def cleanup_bad_data():
    """
    Cleanup data integrity issues.
    1. Hide cars with no images (often mistaken for deprecated).
    2. Normalize body types for existing cars (optional/future).
    """
    try:
        logger.info("Starting bad data cleanup")
        
        # 1. Hide cars with no images
        # Check for empty list or null images
        bad_cars = Car.objects.filter(
            is_available=True,
            is_deleted=False
        ).filter(
            Q(images__isnull=True) | 
            Q(images=[]) | 
            Q(images__len=0)
        )
        
        count = bad_cars.count()
        
        if count > 0:
            bad_cars.update(is_available=False)
            logger.info(f"Hidden {count} cars with no images")
        else:
            logger.info("No cars found with missing images")
            
        return {
            'success': True,
            'cars_hidden': count
        }
        
    except Exception as e:
        error_msg = f"Failed to cleanup bad data: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'error': error_msg}


@shared_task
def validate_car_urls_task(limit: int = 5000, platform: str = None, workers: int = 10, timeout: int = 10, delay: float = 0.2):
    """
    Validate car listing URLs and mark 404/removed cars as unavailable.

    Args:
        limit: Max number of cars to validate in one run
        platform: Optional platform filter (dubizzle, opensooq, sooqcars)
        workers: Concurrent workers for URL checks
        timeout: Request timeout in seconds
    """
    try:
        from apps.cars.management.commands.validate_car_urls import Command

        cmd = Command()
        cmd.handle(
            limit=limit,
            platform=platform,
            brand=None,
            model=None,
            workers=workers,
            timeout=timeout,
            delay=delay,
        )

        return {'success': True, 'validated': limit, 'platform': platform or 'all'}

    except Exception as e:
        error_msg = f"Failed to validate car URLs: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'error': error_msg}


@shared_task
def calculate_market_statistics():
    """
    Calculate market statistics like average prices, popular brands, etc.
    """
    try:
        logger.info("Calculating market statistics")

        # Get active cars
        active_cars = Car.objects.filter(is_active=True, price__isnull=False)

        if not active_cars.exists():
            return {'success': True, 'message': 'No active cars with prices found'}

        # Calculate statistics
        from django.db.models import Avg, Count, Max, Min

        stats = active_cars.aggregate(
            total_cars=Count('id'),
            avg_price=Avg('price'),
            min_price=Min('price'),
            max_price=Max('price'),
        )

        # Top brands by count
        top_brands = Brand.objects.filter(
            cars__is_active=True
        ).annotate(
            car_count=Count('cars')
        ).order_by('-car_count')[:10]

        # Popular fuel types
        fuel_stats = active_cars.values('fuel_type').annotate(
            count=Count('id')
        ).order_by('-count')

        # Age distribution
        current_year = timezone.now().year
        age_stats = active_cars.extra(
            select={'age': f'{current_year} - year'}
        ).values('age').annotate(
            count=Count('id')
        ).order_by('age')

        statistics = {
            'total_active_cars': stats['total_cars'],
            'average_price': float(stats['avg_price']) if stats['avg_price'] else 0,
            'price_range': {
                'min': float(stats['min_price']) if stats['min_price'] else 0,
                'max': float(stats['max_price']) if stats['max_price'] else 0,
            },
            'top_brands': [
                {'name': brand.name, 'count': brand.car_count}
                for brand in top_brands
            ],
            'fuel_types': list(fuel_stats),
            'age_distribution': list(age_stats),
            'calculated_at': timezone.now().isoformat()
        }

        logger.info(f"Market statistics calculated: {stats['total_cars']} cars analyzed")

        return {
            'success': True,
            'statistics': statistics
        }

    except Exception as e:
        error_msg = f"Failed to calculate market statistics: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'error': error_msg}


@shared_task
def generate_data_quality_report():
    """
    Generate a report on data quality across all cars.
    """
    try:
        logger.info("Generating data quality report")

        # Get all active cars
        cars = Car.objects.filter(is_available=True)
        total_cars = cars.count()

        if total_cars == 0:
            return {'success': True, 'message': 'No active cars found'}

        # Calculate field completeness
        field_stats = {}
        important_fields = [
            'brand', 'model', 'year', 'price', 'mileage',
            'fuel_type', 'transmission', 'condition', 'location'
        ]

        # Fields that are numeric (can't compare to empty string)
        numeric_fields = ['year', 'price', 'mileage']
        # Fields that are text/string
        text_fields = ['fuel_type', 'transmission', 'condition', 'location']

        for field in important_fields:
            # Count non-null, non-empty values
            if field in ['brand', 'model']:
                # Foreign key fields
                count = cars.filter(**{f'{field}__isnull': False}).count()
            elif field in numeric_fields:
                # Numeric fields - only check for null
                count = cars.exclude(**{f'{field}__isnull': True}).count()
            else:
                # Text fields - check for null and empty string
                count = cars.exclude(**{f'{field}__isnull': True}).exclude(**{field: ''}).count()

            percentage = (count / total_cars) * 100
            field_stats[field] = {
                'count': count,
                'percentage': round(percentage, 1)
            }

        # Calculate overall data quality score
        quality_scores = [car.data_quality_score for car in cars if car.data_quality_score > 0]
        avg_quality_score = sum(quality_scores) / len(quality_scores) if quality_scores else 0

        # Platform comparison
        platform_stats = cars.values('platform__name').annotate(
            car_count=Count('id'),
            avg_quality=Avg('data_quality_score')
        ).order_by('-car_count')

        report = {
            'total_cars': total_cars,
            'average_quality_score': round(avg_quality_score, 1),
            'field_completeness': field_stats,
            'platform_comparison': list(platform_stats),
            'generated_at': timezone.now().isoformat()
        }

        logger.info(f"Data quality report generated for {total_cars} cars")

        return {
            'success': True,
            'report': report
        }

    except Exception as e:
        error_msg = f"Failed to generate data quality report: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'error': error_msg}


@shared_task
def generate_operations_report():
    """
    Generate operations report showing scraper and deprecator status.
    
    Reports:
    - Each scraper: status, cars scraped, success rate, errors
    - Deprecator: status, cars deprecated
    
    Runs every 3 hours.
    """
    try:
        logger.info("Generating operations report")
        
        from django_celery_results.models import TaskResult
        from apps.scrapers.models import ScrapingJob
        from datetime import timedelta
        
        report = {
            'generated_at': timezone.now().isoformat(),
            'scrapers': {},
            'deprecator': {},
            'summary': {}
        }
        
        # Get scraping jobs from last 24 hours
        cutoff = timezone.now() - timedelta(hours=24)
        
        # 1. Scraper Status
        scraper_platforms = ['dubizzle', 'opensooq', 'sooqcars']
        
        for platform_name in scraper_platforms:
            jobs = ScrapingJob.objects.filter(
                platform__name=platform_name,
                created_at__gte=cutoff
            ).order_by('-created_at')
            
            latest_job = jobs.first()
            total_jobs = jobs.count()
            
            if latest_job:
                report['scrapers'][platform_name] = {
                    'status': latest_job.status,
                    'last_run': latest_job.created_at.isoformat(),
                    'cars_found': latest_job.cars_found or 0,
                    'cars_saved': latest_job.cars_saved or 0,
                    'pages_scraped': latest_job.pages_scraped or 0,
                    'success_rate': f"{(latest_job.cars_saved / latest_job.cars_found * 100) if latest_job.cars_found else 0:.1f}%",
                    'errors': latest_job.errors_count or 0,
                    'runs_today': total_jobs
                }
            else:
                report['scrapers'][platform_name] = {
                    'status': 'NO_RUNS',
                    'last_run': None,
                    'cars_found': 0,
                    'cars_saved': 0,
                    'runs_today': 0
                }
        
        # 2. Deprecator Status (from cleanup_old_cars task)
        cleanup_tasks = TaskResult.objects.filter(
            task_name='apps.cars.tasks.cleanup_old_cars',
            date_done__gte=cutoff
        ).order_by('-date_done')
        
        latest_cleanup = cleanup_tasks.first()
        
        if latest_cleanup and latest_cleanup.status == 'SUCCESS':
            try:
                import json
                result_data = json.loads(latest_cleanup.result) if isinstance(latest_cleanup.result, str) else latest_cleanup.result
                report['deprecator'] = {
                    'status': 'SUCCESS',
                    'last_run': latest_cleanup.date_done.isoformat() if latest_cleanup.date_done else None,
                    'cars_deprecated': result_data.get('cars_deactivated', 0),
                    'runs_today': cleanup_tasks.count()
                }
            except (json.JSONDecodeError, TypeError, KeyError, AttributeError):
                report['deprecator'] = {
                    'status': latest_cleanup.status,
                    'last_run': latest_cleanup.date_done.isoformat() if latest_cleanup.date_done else None,
                    'cars_deprecated': 0,
                    'runs_today': cleanup_tasks.count()
                }
        else:
            report['deprecator'] = {
                'status': 'NO_RUNS',
                'last_run': None,
                'cars_deprecated': 0,
                'runs_today': 0
            }
        
        # 3. Summary
        total_cars_scraped = sum(s.get('cars_saved', 0) for s in report['scrapers'].values())
        total_cars_deprecated = report['deprecator'].get('cars_deprecated', 0)
        active_scrapers = sum(1 for s in report['scrapers'].values() if s.get('status') != 'NO_RUNS')
        
        report['summary'] = {
            'total_cars_scraped_24h': total_cars_scraped,
            'total_cars_deprecated_24h': total_cars_deprecated,
            'active_scrap': active_scrapers,
            'total_scrapers': len(scraper_platforms)
        }
        
        import json
        logger.info(f"Full Operations Report: {json.dumps(report, indent=2)}")
        
        logger.info(
            f"Operations report: {total_cars_scraped} cars scraped, "
            f"{total_cars_deprecated} deprecated, {active_scrapers}/{len(scraper_platforms)} scrapers active"
        )
        
        return {
            'success': True,
            'report': report
        }
    
    except Exception as e:
        error_msg = f"Failed to generate operations report: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'error': error_msg}


@shared_task
def fix_body_types_task():
    """
    Fix cars with unknown/null body types by inferring from model names.
    Uses 500+ model->body_type mappings.

    Runs daily.
    """
    try:
        from django.core.management import call_command
        from io import StringIO

        output = StringIO()
        call_command('fix_body_types', stdout=output)
        result = output.getvalue()

        logger.info(f"fix_body_types completed: {result}")
        return {'success': True, 'output': result}
    except Exception as e:
        logger.error(f"fix_body_types failed: {e}", exc_info=True)
        return {'success': False, 'error': str(e)}


@shared_task
def merge_duplicate_models_task():
    """
    Merge duplicate CarModel entries (case variations, brand prefix variations).
    Prevents "Toyota Camry" and "Camry" from being separate entries.

    Runs daily.
    """
    try:
        from django.core.management import call_command
        from io import StringIO

        output = StringIO()
        call_command('merge_duplicate_models', stdout=output)
        result = output.getvalue()

        logger.info(f"merge_duplicate_models completed: {result}")
        return {'success': True, 'output': result}
    except Exception as e:
        logger.error(f"merge_duplicate_models failed: {e}", exc_info=True)
        return {'success': False, 'error': str(e)}
