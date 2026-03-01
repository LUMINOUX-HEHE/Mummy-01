/**
 * API Types
 * =========
 * Shared type definitions for API responses and requests.
 * Used by both frontend and backend to ensure type consistency.
 * 
 * @module api/index
 */

/**
 * Generic API response wrapper
 * Standard response format for all API endpoints
 */
export interface ApiResponse<T> {
    success: boolean;
    data?: T;
    error?: ApiError;
    meta?: ResponseMeta;
}

/**
 * API error structure
 * Standard error format for API responses
 */
export interface ApiError {
    code: string;
    message: string;
    details?: Record<string, unknown>;
    stack?: string; // Only in development
}

/**
 * Response metadata
 * Additional information about the response
 */
export interface ResponseMeta {
    timestamp: string;
    requestId: string;
    duration?: number;
}

/**
 * Pagination parameters
 * Standard pagination for list endpoints
 */
export interface PaginationParams {
    page?: number;
    limit?: number;
    cursor?: string;
}

/**
 * Paginated response
 * Standard format for paginated list responses
 */
export interface PaginatedResponse<T> {
    data: T[];
    pagination: {
        page: number;
        limit: number;
        total: number;
        totalPages: number;
        hasNext: boolean;
        hasPrev: boolean;
    };
}

/**
 * Sort parameters
 * Standard sorting for list endpoints
 */
export interface SortParams {
    sortBy?: string;
    sortOrder?: 'asc' | 'desc';
}

/**
 * Filter parameters
 * Generic filter structure
 */
export interface FilterParams {
    [key: string]: string | number | boolean | undefined;
}

/**
 * HTTP methods
 * Enumeration of supported HTTP methods
 */
export enum HttpMethod {
    GET = 'GET',
    POST = 'POST',
    PUT = 'PUT',
    PATCH = 'PATCH',
    DELETE = 'DELETE',
}

/**
 * API endpoint definition
 * Describes an API endpoint
 */
export interface ApiEndpoint {
    path: string;
    method: HttpMethod;
    description?: string;
    requiresAuth?: boolean;
    roles?: string[];
}

/**
 * Health check response
 * Response from health check endpoint
 */
export interface HealthCheckResponse {
    status: 'healthy' | 'unhealthy' | 'degraded';
    version: string;
    uptime: number;
    checks: {
        database: HealthCheck;
        cache: HealthCheck;
        external?: HealthCheck;
    };
}

/**
 * Health check status
 * Individual health check result
 */
export interface HealthCheck {
    status: 'up' | 'down';
    latency?: number;
    message?: string;
}

/**
 * Validation error
 * Field-level validation error
 */
export interface ValidationError {
    field: string;
    message: string;
    value?: unknown;
}

/**
 * Bulk operation result
 * Result of a bulk operation
 */
export interface BulkOperationResult<T> {
    successful: T[];
    failed: Array<{
        item: unknown;
        error: string;
    }>;
    total: number;
    successCount: number;
    failureCount: number;
}
