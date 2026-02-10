from __future__ import annotations

from django.db import migrations


def enable_sooqcars_periodic_task(apps, schema_editor):
    IntervalSchedule = apps.get_model("django_celery_beat", "IntervalSchedule")
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")

    interval, _ = IntervalSchedule.objects.get_or_create(
        every=3,
        period=IntervalSchedule.HOURS,
    )

    PeriodicTask.objects.update_or_create(
        name="scrape-sooqcars",
        defaults={
            "task": "apps.scrapers.tasks.run_sooqcars_scraper",
            "interval": interval,
            "enabled": True,
            "queue": "scraping",
            "priority": 5,
            "description": "SooqCars scraper every 3 hours (auto-managed by migration)",
        },
    )

    # Keep other scrapers off unless explicitly enabled later.
    PeriodicTask.objects.filter(
        task__in=[
            "apps.scrapers.tasks.run_dubizzle_scraper",
            "apps.scrapers.tasks.run_opensooq_scraper",
        ]
    ).update(enabled=False)


class Migration(migrations.Migration):
    dependencies = [
        ("scrapers", "0001_initial"),
        ("django_celery_beat", "0018_improve_crontab_helptext"),
    ]

    operations = [
        migrations.RunPython(enable_sooqcars_periodic_task, migrations.RunPython.noop),
    ]

