"""
Celery configuration for carscraperpro project.

This module sets up Celery for handling background tasks such as web scraping,
data processing, and scheduled maintenance jobs.
"""

import os
import logging

from celery import Celery
from django.conf import settings

# Set the default Django settings module for the 'celery' program.
# This ensures that Celery can find the Django project settings.
# In production, this should be overridden by the DJANGO_SETTINGS_MODULE environment variable.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "carscraperpro.settings.development")

app = Celery("carscraperpro")

# Using a string here means the worker doesn't have to serialize
# the configuration object to child processes.
# - namespace='CELERY' means all celery-related configuration keys
#   should have a `CELERY_` prefix.
app.config_from_object("django.conf:settings", namespace="CELERY")

# Load task modules from all registered Django app configs.
app.autodiscover_tasks()

# Configure logging
logger = logging.getLogger(__name__)

app.conf.task_routes = {
    "apps.scrapers.tasks.*": {"queue": "default"},
    "apps.cars.tasks.*": {
        "queue": "data_processing"
    },
    "apps.common.tasks.*": {
        "queue": "maintenance"
    },
}

app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=4,
    result_expires=3600,  # 1H
    result_backend_transport_options={
        "master_name": "mymaster",
        "visibility_timeout": 3600,
    },
    beat_schedule={
        "scrape-dubizzle": {
            "task": "apps.scrapers.tasks.run_dubizzle_scraper",
            "schedule": 10800.0,  # every 3 hours
            "options": {"queue": "scraping", "priority": 5},
        },
        "scrape-opensooq": {
            "task": "apps.scrapers.tasks.run_opensooq_scraper",
            "schedule": 10800.0,  # every 3 hours
            "options": {"queue": "scraping", "priority": 5},
        },
        "scrape-sooqcars": {
            "task": "apps.scrapers.tasks.run_sooqcars_scraper",
            "schedule": 10800.0,  # every 3 hours
            "options": {"queue": "scraping", "priority": 5},
        },
        "check-disk-health": {
            "task": "apps.common.tasks.check_disk_health",
            "schedule": 3600.0,  # every 1 hour
            "options": {"queue": "default", "priority": 9},
        },
        "cleanup-old-cars": {
            "task": "apps.cars.tasks.cleanup_old_cars",
            "schedule": 86400.0,  # daily
            "options": {"queue": "maintenance", "priority": 3},
            "kwargs": {"hours_old": 720},
        },
        "generate-data-quality-report": {
            "task": "apps.cars.tasks.generate_data_quality_report",
            "schedule": 86400.0,  # daily
            "options": {"queue": "maintenance", "priority": 2},
        },
        "generate-operations-report": {
            "task": "apps.cars.tasks.generate_operations_report",
            "schedule": 86400.0,  # daily
            "options": {"queue": "maintenance", "priority": 2},
        },
    },
    enable_utc=True,
    worker_log_format="[%(asctime)s: %(levelname)s/%(processName)s] %(message)s",
    worker_task_log_format="[%(asctime)s: %(levelname)s/%(processName)s][%(task_name)s(%(task_id)s)] %(message)s",
    task_soft_time_limit=9000,  # 2.5h soft limit
    task_time_limit=10800,  # 3h hard limit
    task_max_retries=3,
    task_default_retry_delay=60,
)


@app.task(bind=True)
def debug_task(self):
    """Debug task for testing Celery configuration."""
    logger.info(f"Request: {self.request!r}")
    return "Debug task completed successfully"


# Additional Celery signals for monitoring and logging
from celery.signals import task_failure, task_postrun, task_prerun, worker_ready


@task_prerun.connect
def task_prerun_handler(signal, sender, task_id, task, args, kwargs, **kw):
    """Log task start."""
    logger.info(f"Task {task.name}[{task_id}] started")


@task_postrun.connect
def task_postrun_handler(
    signal, sender, task_id, task, args, kwargs, retval, state, **kw
):
    """Log task completion."""
    logger.info(f"Task {task.name}[{task_id}] completed with state: {state}")


@task_failure.connect
def task_failure_handler(
    signal, sender, task_id, exception, args, kwargs, traceback, einfo, **kw
):
    """Log task failures."""
    logger.error(f"Task {sender.name}[{task_id}] failed: {exception}", exc_info=True)


@worker_ready.connect
def worker_ready_handler(signal, sender, **kw):
    """Log when worker is ready."""
    logger.info(f"Celery worker {sender} is ready")

