export interface CarSearchInput {
    role: Role;
    country: CountryCode;
    city: string;
    category: 'cars';
    makes: string[];
    bodyType: string[];
    models: string[];
    years: (string | number)[] | null;
}

export type Role = 'buyer' | 'seller' | 'renter';
export type CountryCode = 'SA' | 'AE' | 'OM' | 'QA' | 'BH' | 'KW';
export type Country = { code: CountryCode; name: string; flag: string };

