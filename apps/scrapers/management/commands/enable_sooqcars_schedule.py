from __future__ import annotations

from django.core.management.base import BaseCommand
from django_celery_beat.models import IntervalSchedule, PeriodicTask


class Command(BaseCommand):
    help = (
        "Enable Celery Beat scheduling for the SooqCars scraper (DatabaseScheduler). "
        "Optionally disables other scraper periodic tasks."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--interval-hours",
            type=int,
            default=3,
            help="Run interval in hours (default: 3).",
        )
        parser.add_argument(
            "--keep-other-scrapers",
            action="store_true",
            default=False,
            help="Do not disable Dubizzle/OpenSooq periodic tasks.",
        )

    def handle(self, *args, **options):
        interval_hours: int = options["interval_hours"]
        disable_other_scrapers: bool = not options["keep_other_scrapers"]

        sooqcars_task = "apps.scrapers.tasks.run_sooqcars_scraper"
        periodic_name = "scrape-sooqcars"

        interval, _ = IntervalSchedule.objects.get_or_create(
            every=interval_hours,
            period=IntervalSchedule.HOURS,
        )

        periodic_task, created = PeriodicTask.objects.update_or_create(
            name=periodic_name,
            defaults={
                "task": sooqcars_task,
                "interval": interval,
                "enabled": True,
                "queue": "scraping",
                "priority": 5,
                "description": f"SooqCars scraper every {interval_hours} hours",
            },
        )

        if disable_other_scrapers:
            other_tasks = [
                "apps.scrapers.tasks.run_dubizzle_scraper",
                "apps.scrapers.tasks.run_opensooq_scraper",
            ]
            disabled = (
                PeriodicTask.objects.filter(task__in=other_tasks)
                .exclude(name=periodic_name)
                .update(enabled=False)
            )
            self.stdout.write(
                self.style.SUCCESS(
                    f"Enabled '{periodic_task.name}' ({'created' if created else 'updated'}); "
                    f"disabled {disabled} other scraper task(s)."
                )
            )
            return

        self.stdout.write(
            self.style.SUCCESS(
                f"Enabled '{periodic_task.name}' ({'created' if created else 'updated'})."
            )
        )
