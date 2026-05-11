export interface AnalysisResponse {
    role: string | undefined;
    country: string | undefined;
    car_make: string[] | undefined;
    model: string[] | undefined;
    trim: string[] | undefined;
    body_type: string[] | undefined;
    year: number[] | undefined;
    year_buckets: number[] | undefined;
    platforms: string[];
    body_condition: string | undefined;
    paint: string | undefined;
    category: string[] | undefined;
    past_3_months_stats: MonthsStats;
    total_active_ads: number;
    recommended_cars?: CarResponse[];
    cars: CarResponse[];
}

export interface MonthsStats {
    total_listings: number;
    average_price: number;
    price_range: PriceRange;
    mileage_range: MileageRange;
    avg_time_to_removed_days?: number | null;
    avg_time_to_removed_text?: string;
}

export interface ActiveListings {
    total_active: number;
    price_range: PriceRange;
    mileage_range: MileageRange;
}

export interface PriceRange {
    min: number;
    middle: number;
    max: number;
}

export interface MileageRange {
    min: number;
    middle: number;
    max: number;
}

export interface CarSearchResponse {
    total: number;
    insights: Insight;
    cars: CarResponse[];
}

export interface CarResponse {
    id?: number;
    title?: string;
    images?: string[];
    location?: string;
    body_condition: string;
    body_type: string;
    car_license: string;
    car_make: string;
    category: string;
    city: string;
    condition: string;
    engine_size_cc: string;
    exterior_color: string;
    fuel: string;
    insurance: string;
    interior_color: string;
    kilometers: Kilometers;
    model: string;
    neighborhood: string;
    number_of_seats: number;
    paint: string;
    posted_at: string;
    price: Price;
    technology_options: string;
    transmission: string;
    trim: string;
    url: string;
    year: number;
    platform: string;
    is_best_deal: boolean;
    average_price?: number;
    discount_percentage?: number;
}

export interface Kilometers {
    min: number;
    max: number;
}


export interface Price {
    amount: number;
    currency: string;
}

export interface Insight { 
    average_price: number;
    median_price: number;
    min_price: number;
    max_price: number;
}
