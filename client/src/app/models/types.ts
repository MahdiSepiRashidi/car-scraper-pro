import { ChatResponse } from "./chat-model";

export type Bubble = {
    role: 'user' | 'agent';
    text: string | undefined;
    meta?: Partial<ChatResponse>;
}

export type RequirementId = 'len' | 'upper' | 'num' | 'spec';

export type UICountry = Pick<Country, 'code' | 'name'>;

export type Role = 'buyer' | 'seller' | 'renter';
export type CountryCode = 'SA' | 'AE' | 'OM' | 'QA' | 'BH' | 'KW';
export type Country = { code: CountryCode; name: string; flag: string };