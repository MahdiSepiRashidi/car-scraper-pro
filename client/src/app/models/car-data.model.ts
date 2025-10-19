export interface MakeResponse {
    makes: Make[]
}

export interface BodyTypeResponse {
    body_types: BodyType[];
}

export interface ModelResponse {
    models: Model[];
}

export interface YearResponse {
    years: Year[];
}

export interface Make {
    label: string;
    value: string; 
    count: number;
    logo_url: string;
}

export interface BodyType {
    label: string;
    value: string;
    count: number;
}

export interface Model {
    label: string;
    value: string;
    count: number;
}

export interface Year {
    label: string;
    value: string;
    count: number;
}