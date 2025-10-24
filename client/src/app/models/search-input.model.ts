import { CountryCode, Role } from "./types";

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