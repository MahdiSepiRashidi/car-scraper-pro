import { ChatResponse } from "./chat-model";

export type Bubble = {
    role: 'user' | 'agent';
    text: string | undefined;
    meta?: Partial<ChatResponse>;
}