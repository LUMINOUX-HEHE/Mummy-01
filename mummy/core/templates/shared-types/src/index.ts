/**
 * Shared Types
 * ============
 * Main entry point for shared TypeScript types.
 * Re-exports all type modules for convenient importing.
 * 
 * @module @mummy/shared-types
 * 
 * @example
 * // Import all types
 * import { User, AuthResponse, ApiResponse } from '@mummy/shared-types';
 * 
 * @example
 * // Import from specific module
 * import { User, UserRole } from '@mummy/shared-types/user';
 * import { AuthResponse, LoginRequest } from '@mummy/shared-types/auth';
 * import { ApiResponse, PaginatedResponse } from '@mummy/shared-types/api';
 */

// User types
export * from './user';

// Auth types
export * from './auth';

// API types
export * from './api';

// Version info
export const SHARED_TYPES_VERSION = '1.0.0';
