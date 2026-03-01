/**
 * Login DTO
 * ==========
 * Data Transfer Object for user login.
 * 
 * @module modules/auth/dto/login.dto
 */
import { ApiProperty } from '@nestjs/swagger';
import { IsEmail, IsString, MinLength } from 'class-validator';

/**
 * Login DTO
 * 
 * Validates:
 * - Email format
 * - Password presence
 */
export class LoginDto {
    @ApiProperty({
        description: 'User email address',
        example: 'user@example.com',
        format: 'email',
    })
    @IsEmail({}, { message: 'Please provide a valid email address' })
    email: string;

    @ApiProperty({
        description: 'User password',
        example: 'Password123!',
        minLength: 1,
    })
    @IsString()
    @MinLength(1, { message: 'Password is required' })
    password: string;
}
