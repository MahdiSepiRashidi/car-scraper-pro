"""
Script to schedule the operations report task.
Run this once to set up the periodic task.
"""
from django_celery_beat.models import PeriodicTask, IntervalSchedule
import json

# Create 3-hour interval
schedule, created = IntervalSchedule.objects.get_or_create(
    every=3,
    period=IntervalSchedule.HOURS,
)

# Create or update the periodic task
task, created = PeriodicTask.objects.get_or_create(
    name='generate-operations-report',
    defaults={
        'interval': schedule,
        'task': 'apps.cars.tasks.generate_operations_report',
        'enabled': True,
    }
)

if not created:
    task.interval = schedule
    task.enabled = True
    task.save()

print(f"✓ Operations report task {'created' if created else 'updated'}")
print(f"  Schedule: Every {schedule.every} {schedule.period}")
print(f"  Task: {task.task}")
print(f"  Enabled: {task.enabled}")
