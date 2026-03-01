/**
 * Auth Types
 * ==========
 * Shared type definitions for authentication-related data.
 * Used by both frontend and backend to ensure type consistency.
 * 
 * @module auth/index
 */

import { User, UserRole } from '../user';

/**
 * Login request
 * Credentials for user authentication
 */
export interface LoginRequest {
    email: string;
    password: string;
    rememberMe?: boolean;
}

/**
 * Register request
 * Data for creating a new user account
 */
export interface RegisterRequest {
    email: string;
    password: string;
    confirmPassword: string;
    firstName: string;
    lastName: string;
    acceptTerms: boolean;
}

/**
 * Auth response
 * Response after successful authentication
 */
export interface AuthResponse {
    user: User;
    accessToken: string;
    refreshToken: string;
    expiresIn: number;
}

/**
 * Token payload
 * Decoded JWT token contents
 */
export interface TokenPayload {
    sub: string;
    email: string;
    role: UserRole;
    iat: number;
    exp: number;
}

/**
 * Refresh token request
 * Request to refresh an access token
 */
export interface RefreshTokenRequest {
    refreshToken: string;
}

/**
 * Password reset request
 * Request to initiate password reset
 */
export interface PasswordResetRequest {
    email: string;
}

/**
 * Password reset confirmation
 * Request to confirm password reset with token
 */
export interface PasswordResetConfirm {
    token: string;
    newPassword: string;
    confirmPassword: string;
}

/**
 * Change password request
 * Request to change password (authenticated)
 */
export interface ChangePasswordRequest {
    currentPassword: string;
    newPassword: string;
    confirmPassword: string;
}

/**
 * Auth state
 * Current authentication state for frontend
 */
export interface AuthState {
    isAuthenticated: boolean;
    user: User | null;
    accessToken: string | null;
    refreshToken: string | null;
    loading: boolean;
    error: string | null;
}
