from apps.cars.models import Car, Brand
from apps.scrapers.tasks import run_scrapers
from extract_cars import  main


# Only run initial data import if database is completely empty
if not Car.objects.exists() and not Brand.objects.exists():
    main()
    run_scrapers()
