from django.core.management.base import BaseCommand
from apps.cars.models import Car


class Command(BaseCommand):
    help = 'Update data quality scores for all cars'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force update all scores even if they seem current',
        )

    def handle(self, *args, **options):
        force_update = options['force']

        cars = Car.objects.all()
        self.stdout.write(f"Updating quality scores for {cars.count()} cars...")

        updated_count = 0

        for car in cars:
            old_score = car.data_quality_score

            # Calculate new score
            new_score = self.calculate_quality_score(car)

            # Update if changed or force update
            if force_update or abs(old_score - new_score) > 0.1:
                car.data_quality_score = new_score
                car.save(update_fields=['data_quality_score'])
                updated_count += 1

                self.stdout.write(f"Car {car.id}: {old_score:.1f} → {new_score:.1f}")

        self.stdout.write(
            self.style.SUCCESS(f"Updated quality scores for {updated_count} cars")
        )

    def calculate_quality_score(self, car):
        """Calculate comprehensive data quality score"""
        score = 0

        # Required fields (40 points total)
        required_fields = ['title', 'brand', 'model', 'year', 'price']
        for field in required_fields:
            if hasattr(car, field) and getattr(car, field):
                score += 8

        # Important optional fields (35 points total)
        optional_scores = {
            'description': 10,
            'mileage': 8,
            'phone_number': 8,
            'location': 5,
            'main_image_url': 4
        }

        for field, points in optional_scores.items():
            value = getattr(car, field, None)
            if value and str(value).strip():
                score += points

        # Additional quality factors (25 points total)

        # Description quality
        if car.description:
            desc_len = len(car.description.strip())
            if desc_len > 100:
                score += 8
            elif desc_len > 50:
                score += 5
            elif desc_len > 20:
                score += 2

        # Price reasonableness
        if car.price:
            if 1000 <= car.price <= 50000:  # Sweet spot for OMR
                score += 5
            elif 500 <= car.price <= 100000:  # Acceptable range
                score += 3

        # Year reasonableness
        from django.utils import timezone
        current_year = timezone.now().year
        if car.year and 2000 <= car.year <= current_year:
            score += 5
        elif car.year and 1980 <= car.year <= current_year + 1:
            score += 3

        # Contact completeness
        if car.phone_number and car.location:
            score += 4

        # Multiple images bonus
        if hasattr(car, 'images') and car.images and len(car.images) > 1:
            score += 3

        return min(score, 100.0)  # Cap at 100