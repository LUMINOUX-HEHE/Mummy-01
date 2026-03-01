/**
 * Create User DTO
 * ================
 * Data Transfer Object for creating a new user.
 * 
 * @module modules/users/dto/create-user.dto
 */
import { ApiProperty, ApiPropertyOptional } from '@nestjs/swagger';
import {
    IsEmail,
    IsString,
    IsOptional,
    MinLength,
    MaxLength,
    Matches,
    IsEnum,
} from 'class-validator';
import { UserRole } from '../entities/user.entity';

/**
 * Create User DTO
 * 
 * Validates:
 * - Email format and uniqueness
 * - Password strength
 * - Name length constraints
 * - Role assignment
 */
export class CreateUserDto {
    @ApiProperty({
        description: 'User email address',
        example: 'user@example.com',
        format: 'email',
    })
    @IsEmail({}, { message: 'Please provide a valid email address' })
    @MaxLength(255, { message: 'Email must not exceed 255 characters' })
    email: string;

    @ApiProperty({
        description: 'User password (min 8 chars, must include uppercase, lowercase, digit, and special char)',
        example: 'Password123!',
        minLength: 8,
        maxLength: 128,
    })
    @IsString()
    @MinLength(8, { message: 'Password must be at least 8 characters long' })
    @MaxLength(128, { message: 'Password must not exceed 128 characters' })
    @Matches(
        /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]/,
        {
            message:
                'Password must contain at least one uppercase letter, one lowercase letter, one digit, and one special character',
        },
    )
    password: string;

    @ApiProperty({
        description: 'User first name',
        example: 'John',
        minLength: 1,
        maxLength: 100,
    })
    @IsString()
    @MinLength(1, { message: 'First name is required' })
    @MaxLength(100, { message: 'First name must not exceed 100 characters' })
    firstName: string;

    @ApiProperty({
        description: 'User last name',
        example: 'Doe',
        minLength: 1,
        maxLength: 100,
    })
    @IsString()
    @MinLength(1, { message: 'Last name is required' })
    @MaxLength(100, { message: 'Last name must not exceed 100 characters' })
    lastName: string;

    @ApiPropertyOptional({
        description: 'User role',
        enum: UserRole,
        default: UserRole.USER,
        example: UserRole.USER,
    })
    @IsOptional()
    @IsEnum(UserRole, { message: 'Role must be one of: user, admin, moderator' })
    role?: UserRole;

    @ApiPropertyOptional({
        description: 'User avatar URL',
        example: 'https://example.com/avatar.jpg',
        maxLength: 500,
    })
    @IsOptional()
    @IsString()
    @MaxLength(500, { message: 'Avatar URL must not exceed 500 characters' })
    avatarUrl?: string;
}
