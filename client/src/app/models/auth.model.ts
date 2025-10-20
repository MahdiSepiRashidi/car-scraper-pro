export interface RegisterRequest {
    email: string;
    password: string;
}

export interface LoginRequest {
    email: string;
    password: string;
    remember_me: boolean; 
}

export interface RegisterResponse {
    message: string;
    token: string;
}

export interface LoginResponse {
    user: User;
    token: Token;
}

export interface AuthResponse {
    message: string;
    jwt: string;
    email: string;
}

export interface User {
    email: string;
    is_email_verified: boolean;
    status: string;
    last_login_at: Date;
    created_at: Date;
}

export interface Token {
    access_token: string;
    access_token_expire_at: Date;
    refresh_token: string;
    refresh_token_expire_at: Date;
}

export interface ApiErrorMessage {
    message: string;
}