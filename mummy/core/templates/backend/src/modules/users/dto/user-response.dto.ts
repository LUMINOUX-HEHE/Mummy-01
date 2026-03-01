/**
 * User Response DTO
 * ==================
 * Data Transfer Object for user responses (excludes sensitive data).
 * 
 * @module modules/users/dto/user-response.dto
 */
import { ApiProperty } from '@nestjs/swagger';
import { UserRole } from '../entities/user.entity';

/**
 * User Response DTO
 * 
 * Safe user data for API responses.
 * Excludes password and other sensitive fields.
 */
export class UserResponseDto {
    @ApiProperty({
        description: 'Unique user identifier',
        example: '123e4567-e89b-12d3-a456-426614174000',
    })
    id: string;

    @ApiProperty({
        description: 'User email address',
        example: 'user@example.com',
    })
    email: string;

    @ApiProperty({
        description: 'User first name',
        example: 'John',
    })
    firstName: string;

    @ApiProperty({
        description: 'User last name',
        example: 'Doe',
    })
    lastName: string;

    @ApiProperty({
        description: 'User full name',
        example: 'John Doe',
    })
    fullName: string;

    @ApiProperty({
        description: 'User role',
        enum: UserRole,
        example: UserRole.USER,
    })
    role: UserRole;

    @ApiProperty({
        description: 'Whether the user is active',
        example: true,
    })
    isActive: boolean;

    @ApiProperty({
        description: 'User avatar URL',
        example: 'https://example.com/avatar.jpg',
        nullable: true,
    })
    avatarUrl: string | null;

    @ApiProperty({
        description: 'Account creation timestamp',
        example: '2024-01-01T00:00:00.000Z',
    })
    createdAt: Date;

    @ApiProperty({
        description: 'Last update timestamp',
        example: '2024-01-01T00:00:00.000Z',
    })
    updatedAt: Date;
}
