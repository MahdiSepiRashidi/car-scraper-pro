import { CarResponse, AnalysisResponse } from "./car-response-model";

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
    message: string;
    has_results: boolean;
    cars?: CarResponse[];
    total_count?: number;
    analysis_data?: AnalysisResponse | null;
}