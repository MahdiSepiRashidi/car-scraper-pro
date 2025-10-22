import { CarResponse } from "./car-response-model";

export interface ChatRequest {
    message: string;
    conversation_id: string;
}

export interface Req {
    message: string;
}

export interface ExctractedParams {
    car_make?: string[];
    model?: string[];
    year: string[];
    platforms: string[];
}

export interface ChatResponse {
    conversation_id: string;
    response_type: ResponseType;
    message: string;
    extracted_params?: ExctractedParams;
    missing_fields?: string;
    cars?: CarResponse[];
    total_count?: number;
}