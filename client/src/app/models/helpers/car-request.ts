export class CarSearchRequest {
    body_condition: string = '';
    body_types: string[] = [];
    car_makes: string[] = [];
    category: string = '';
    city: string = '';
    condition: string = '';
    exterior_color: string = ''
    fuel: string = '';
    interior_color: string = '';
    kilometers: Kilometers | undefined;
    models: string[] = [];
    neighborhood: string = '';
    number_of_seats: number | undefined;
    paint: string = "";
    technology_options: string = '';
    transmission: string = '';
    trim: string = '';
    years: number[] | null = [];
    platforms: string[] = [];
    exterior_options: string = '';
    interior_options: string = '';
    country: string = '';
    role: string = '';
}

export class Kilometers {
    min: number | undefined;
    max: number | undefined;
}

/*
{
  "body_condition": "other",
  "body_type": "sedan",
  "car_make": "toyota", *
  "category": "cars and bikes", page 1
  "city": "muscat",
  "condition": "used",
  "exterior_color": "white", 
  "exterior_options": null, ?
  "fuel": "hybrid",
  "interior_color": "nardo grey",
  "interior_options": null, ?
  "kilometers": { *
    "min": 100000,
    "max": 150000
  },
  "model": "camry", *
  "neighborhood": "al-hail",
  "number_of_seats": 5,
  "paint": "partially_repainted", *
  "technology_options": null, ?
  "transmission": "automatic", ?
  "trim": "le", * 
  "year": 2020, * ?
  "platform": "opensooq"  * 
}

class BodyCondition(Enum):
    EXCELLENT = "excellent"
    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"
    OTHER = "other"

class KilometersEnum(Enum):
    ZERO = Kilometers(min=0, max=999)
    VERY_LOW = Kilometers(min=1000, max=10000)
    LOW = Kilometers(min=10000, max=50000)
    MEDIUM = Kilometers(min=50000, max=100000)
    HIGH = Kilometers(min=100000, max=150000)
    VERY_HIGH = Kilometers(min=150000, max=200000)  
    EXTREMELY_HIGH = Kilometers(min=200000, max=400000)

class PaintCondition(Enum):
    ORIGINAL = "original"
    PARTIALLY_REPAINTED = "partially_repainted"
    TOTALLY_REPAINTED = "totally_repainted"
    OTHER = "other"

    @classmethod
    def from_str(cls, name: str):
        name = name.strip().lower()
        if name == "opensooq":
            return cls.OPENSOOQ
        elif name == "dubizzle":
            return cls.DUBIZZLE
        elif name=="sooqcars":
            return cls.SOOQCARS
*/