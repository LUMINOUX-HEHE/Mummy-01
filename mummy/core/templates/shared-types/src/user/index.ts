/**
 * User Types
 * ==========
 * Shared type definitions for user-related data.
 * Used by both frontend and backend to ensure type consistency.
 * 
 * @module user/index
 */

/**
 * User role enumeration
 * Matches backend UserRole enum exactly
 */
export enum UserRole {
    USER = 'user',
    ADMIN = 'admin',
    MODERATOR = 'moderator',
}

/**
 * User entity
 * Represents a user in the system (excludes sensitive data like password)
 */
export interface User {
    id: string;
    email: string;
    firstName: string;
    lastName: string;
    fullName: string;
    role: UserRole;
    isActive: boolean;
    avatarUrl: string | null;
    createdAt: string;
    updatedAt: string;
}

/**
 * Create user request
 * Used for registering new users
 */
export interface CreateUserRequest {
    email: string;
    password: string;
    firstName: string;
    lastName: string;
    role?: UserRole;
    avatarUrl?: string;
}

/**
 * Update user request
 * Used for updating user profiles
 */
export interface UpdateUserRequest {
    email?: string;
    password?: string;
    firstName?: string;
    lastName?: string;
    avatarUrl?: string;
    isActive?: boolean;
}

/**
 * User query parameters
 * Used for filtering and pagination in user listings
 */
export interface UserQueryParams {
    page?: number;
    limit?: number;
    role?: UserRole;
    isActive?: boolean;
    search?: string;
    sortBy?: 'createdAt' | 'email' | 'firstName' | 'lastName';
    sortOrder?: 'asc' | 'desc';
}

/**
 * User list response
 * Paginated response for user listings
 */
export interface UserListResponse {
    data: User[];
    total: number;
    page: number;
    limit: number;
    totalPages: number;
}
