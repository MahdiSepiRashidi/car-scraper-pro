"""
Script to schedule the URL validation task.
Run this once to set up the periodic task.
"""
import json
from django_celery_beat.models import PeriodicTask, IntervalSchedule

# Create 6-hour interval
schedule, created = IntervalSchedule.objects.get_or_create(
    every=6,
    period=IntervalSchedule.HOURS,
)

task_name = 'validate-car-urls'
task_path = 'apps.cars.tasks.validate_car_urls_task'
task_kwargs = {
    'limit': 500,
    'platform': None,
    'workers': 3,
    'timeout': 10,
    'delay': 0.5,
}

task, created = PeriodicTask.objects.get_or_create(
    name=task_name,
    defaults={
        'interval': schedule,
        'task': task_path,
        'kwargs': json.dumps(task_kwargs),
        'enabled': True,
    }
)

if not created:
    task.interval = schedule
    task.task = task_path
    task.kwargs = json.dumps(task_kwargs)
    task.enabled = True
    task.save()

print(f"✓ URL validation task {'created' if created else 'updated'}")
print(f"  Schedule: Every {schedule.every} {schedule.period}")
print(f"  Task: {task.task}")
print(f"  Enabled: {task.enabled}")
