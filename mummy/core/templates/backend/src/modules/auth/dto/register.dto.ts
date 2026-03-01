/**
 * Register DTO
 * ==============
 * Data Transfer Object for user registration.
 * 
 * @module modules/auth/dto/register.dto
 */
import { ApiProperty, ApiPropertyOptional } from '@nestjs/swagger';
import {
    IsEmail,
    IsString,
    IsOptional,
    MinLength,
    MaxLength,
    Matches,
} from 'class-validator';

/**
 * Register DTO
 * 
 * Validates:
 * - Email format
 * - Password strength
 * - Name constraints
 */
export class RegisterDto {
    @ApiProperty({
        description: 'User email address',
        example: 'user@example.com',
        format: 'email',
    })
    @IsEmail({}, { message: 'Please provide a valid email address' })
    @MaxLength(255)
    email: string;

    @ApiProperty({
        description: 'User password (min 8 chars, must include uppercase, lowercase, digit, and special char)',
        example: 'Password123!',
        minLength: 8,
        maxLength: 128,
    })
    @IsString()
    @MinLength(8, { message: 'Password must be at least 8 characters long' })
    @MaxLength(128)
    @Matches(
        /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]/,
        {
            message:
                'Password must contain uppercase, lowercase, digit, and special character',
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
    @MinLength(1)
    @MaxLength(100)
    firstName: string;

    @ApiProperty({
        description: 'User last name',
        example: 'Doe',
        minLength: 1,
        maxLength: 100,
    })
    @IsString()
    @MinLength(1)
    @MaxLength(100)
    lastName: string;

    @ApiPropertyOptional({
        description: 'User avatar URL',
        example: 'https://example.com/avatar.jpg',
    })
    @IsOptional()
    @IsString()
    @MaxLength(500)
    avatarUrl?: string;
}
