from apps.cars.models import Car, Brand
from apps.scrapers.tasks import run_scrapers
from extract_cars import  main


if not Car.objects.count() or Brand.objects.count():
    main()
    run_scrapers()
