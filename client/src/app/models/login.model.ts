export type LoginMethod = 'email' | 'phone';

export interface Login {
    method: LoginMethod;
    identifier: string;
    password: string;
}