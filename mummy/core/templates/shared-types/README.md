# @mummy/shared-types

Shared TypeScript type definitions for MUMMY frontend and backend applications.

## Installation

```bash
# In frontend or backend project
npm install @mummy/shared-types
# or
yarn add @mummy/shared-types
# or
pnpm add @mummy/shared-types
```

## Usage

### Import all types

```typescript
import { User, AuthResponse, ApiResponse, UserRole } from '@mummy/shared-types';
```

### Import from specific modules

```typescript
// User types
import { User, UserRole, CreateUserRequest } from '@mummy/shared-types/user';

// Auth types
import { AuthResponse, LoginRequest, AuthState } from '@mummy/shared-types/auth';

// API types
import { ApiResponse, PaginatedResponse, ApiError } from '@mummy/shared-types/api';
```

## Available Types

### User Types (`@mummy/shared-types/user`)

- `UserRole` - User role enumeration (USER, ADMIN, MODERATOR)
- `User` - User entity (excludes sensitive data)
- `CreateUserRequest` - Request for creating a user
- `UpdateUserRequest` - Request for updating a user
- `UserQueryParams` - Query parameters for user listings
- `UserListResponse` - Paginated user list response

### Auth Types (`@mummy/shared-types/auth`)

- `LoginRequest` - Login credentials
- `RegisterRequest` - Registration data
- `AuthResponse` - Authentication response with tokens
- `TokenPayload` - Decoded JWT token contents
- `RefreshTokenRequest` - Token refresh request
- `PasswordResetRequest` - Password reset initiation
- `PasswordResetConfirm` - Password reset confirmation
- `ChangePasswordRequest` - Password change request
- `AuthState` - Frontend authentication state

### API Types (`@mummy/shared-types/api`)

- `ApiResponse<T>` - Generic API response wrapper
- `ApiError` - Standard error format
- `ResponseMeta` - Response metadata
- `PaginationParams` - Pagination parameters
- `PaginatedResponse<T>` - Paginated list response
- `SortParams` - Sorting parameters
- `FilterParams` - Generic filter structure
- `HttpMethod` - HTTP methods enumeration
- `ApiEndpoint` - API endpoint definition
- `HealthCheckResponse` - Health check response
- `ValidationError` - Field-level validation error
- `BulkOperationResult<T>` - Bulk operation result

## Development

### Build

```bash
npm run build
```

### Type Check

```bash
npm run typecheck
```

### Watch Mode

```bash
npm run dev
```

## Versioning

This package follows [Semantic Versioning](https://semver.org/). Breaking changes to types will result in a major version bump.

## Best Practices

1. **Single Source of Truth**: Always import types from this package rather than defining them locally.
2. **Backend DTOs**: Backend DTOs should extend or implement these shared types.
3. **Frontend Interfaces**: Frontend interfaces should use these types directly.
4. **Version Alignment**: Keep the shared-types version aligned across all consuming packages.

## Example: Backend Integration

```typescript
// backend/src/modules/users/dto/user-response.dto.ts
import { User as SharedUser, UserRole } from '@mummy/shared-types';
import { ApiProperty } from '@nestjs/swagger';

// Implement the shared interface
export class UserResponseDto implements Omit<SharedUser, 'createdAt' | 'updatedAt'> {
    @ApiProperty()
    id: string;

    @ApiProperty()
    email: string;

    @ApiProperty()
    firstName: string;

    @ApiProperty()
    lastName: string;

    @ApiProperty()
    fullName: string;

    @ApiProperty({ enum: UserRole })
    role: UserRole;

    @ApiProperty()
    isActive: boolean;

    @ApiProperty({ nullable: true })
    avatarUrl: string | null;

    @ApiProperty()
    createdAt: Date;

    @ApiProperty()
    updatedAt: Date;
}
```

## Example: Frontend Integration

```typescript
// frontend/src/services/userService.ts
import { User, UserListResponse, ApiResponse } from '@mummy/shared-types';
import { apiClient } from './apiClient';

export const userService = {
    async getUsers(page = 1, limit = 10): Promise<UserListResponse> {
        const response = await apiClient.get<ApiResponse<User[]>>('/users', {
            params: { page, limit }
        });
        return response.data.data as UserListResponse;
    },

    async getUser(id: string): Promise<User> {
        const response = await apiClient.get<ApiResponse<User>>(`/users/${id}`);
        return response.data.data!;
    }
};
```

## License

MIT
