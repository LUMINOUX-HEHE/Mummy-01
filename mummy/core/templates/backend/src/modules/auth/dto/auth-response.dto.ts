/**
 * Auth Response DTO
 * ==================
 * Data Transfer Object for authentication responses.
 * 
 * @module modules/auth/dto/auth-response.dto
 */
import { ApiProperty } from '@nestjs/swagger';
import { UserResponseDto } from '../../users/dto/user-response.dto';

/**
 * Auth Response DTO
 * 
 * Contains:
 * - Access token
 * - Refresh token
 * - Token type
 * - Expiration time
 * - User data
 */
export class AuthResponseDto {
    @ApiProperty({
        description: 'JWT access token',
        example: 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...',
    })
    accessToken: string;

    @ApiProperty({
        description: 'JWT refresh token',
        example: 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...',
    })
    refreshToken: string;

    @ApiProperty({
        description: 'Token type',
        example: 'Bearer',
    })
    tokenType: string;

    @ApiProperty({
        description: 'Access token expiration in seconds',
        example: 3600,
    })
    expiresIn: number;

    @ApiProperty({
        description: 'User data',
        type: UserResponseDto,
    })
    user: UserResponseDto;
}
