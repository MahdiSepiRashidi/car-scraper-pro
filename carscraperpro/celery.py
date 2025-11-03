"""
Celery configuration for carscraperpro project.

This module sets up Celery for handling background tasks such as web scraping,
data processing, and scheduled maintenance jobs.
"""

import os

from celery import Celery
from django.conf import settings

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "carscraperpro.settings.development")

app = Celery("carscraperpro")

app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
app.conf.task_routes = {
    "apps.scrapers.tasks.*": {"queue": "default"},
    "apps.cars.tasks.*": {
        "queue": "data_processing"
    },  # TODO: I don't see a need for these tasks
    "apps.common.tasks.*": {
        "queue": "maintenance"
    },  # TODO: I don't see a need for these tasks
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
        "cleanup-old-cars": {
            "task": "apps.cars.tasks.cleanup_old_cars",
            "schedule": 86400.0,  # daily
            "options": {"queue": "maintenance", "priority": 3},
            "kwargs": {"days_old": 30},
        },
    },
    beat_schedule_timezone=settings.TIME_ZONE,
    enable_utc=True,
    worker_log_format="[%(asctime)s: %(levelname)s/%(processName)s] %(message)s",
    worker_task_log_format="[%(asctime)s: %(levelname)s/%(processName)s][%(task_name)s(%(task_id)s)] %(message)s",
    task_soft_time_limit=9000,  # 2.5h soft limit
    task_time_limit=10800,  # 3h hard limit
    task_max_retries=3,
    task_default_retry_delay=60,
)

# TODO: we don't need this, just keeping them in case
app.conf.task_annotations = {
    # "apps.scrapers.tasks.run_dubizzle_scraping": {
    #     "rate_limit": "1/m",  # Max 1 task per minute
    #     "time_limit": 3600,  # 1 hour limit
    #     "soft_time_limit": 1800,  # 30 minutes soft limit
    # },
}


@app.task(bind=True)
def debug_task(self):
    """Debug task for testing Celery configuration."""
    print(f"Request: {self.request!r}")
    return "Debug task completed successfully"


# Additional Celery signals for monitoring and logging
from celery.signals import task_failure, task_postrun, task_prerun, worker_ready


@task_prerun.connect
def task_prerun_handler(signal, sender, task_id, task, args, kwargs, **kw):
    """Log task start."""
    print(f"Task {task.name}[{task_id}] started")


@task_postrun.connect
def task_postrun_handler(
    signal, sender, task_id, task, args, kwargs, retval, state, **kw
):
    """Log task completion."""
    print(f"Task {task.name}[{task_id}] completed with state: {state}")


@task_failure.connect
def task_failure_handler(
    signal, sender, task_id, exception, args, kwargs, traceback, einfo, **kw
):
    """Log task failures."""
    print(f"Task {sender.name}[{task_id}] failed: {exception}")


@worker_ready.connect
def worker_ready_handler(signal, sender, **kw):
    """Log when worker is ready."""
    print(f"Celery worker {sender} is ready")

