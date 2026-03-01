/**
 * Auth Service
 * ==============
 * Business logic layer for authentication operations.
 * 
 * @module modules/auth/auth.service
 */
import { Injectable, Logger, UnauthorizedException } from '@nestjs/common';
import { JwtService } from '@nestjs/jwt';
import { ConfigService } from '@nestjs/config';

import { UsersService } from '../users/users.service';
import { User } from '../users/entities/user.entity';
import { RegisterDto } from './dto/register.dto';
import { AuthResponseDto } from './dto/auth-response.dto';
import { UserResponseDto } from '../users/dto/user-response.dto';

/**
 * Auth Service
 * 
 * Handles:
 * - User registration
 * - User login
 * - Token generation
 * - Token validation
 */
@Injectable()
export class AuthService {
    private readonly logger = new Logger(AuthService.name);

    constructor(
        private readonly usersService: UsersService,
        private readonly jwtService: JwtService,
        private readonly configService: ConfigService,
    ) { }

    /**
     * Register a new user
     * 
     * @param registerDto - Registration data
     * @returns Auth response with tokens
     */
    async register(registerDto: RegisterDto): Promise<AuthResponseDto> {
        const createUserDto = {
            email: registerDto.email,
            password: registerDto.password,
            firstName: registerDto.firstName,
            lastName: registerDto.lastName,
            avatarUrl: registerDto.avatarUrl,
        };

        const user = await this.usersService.create(createUserDto);
        const tokens = await this.generateTokens(user);

        this.logger.log(`User registered: ${user.id}`);

        return this.buildAuthResponse(user, tokens);
    }

    /**
     * Login user
     * 
     * @param user - Authenticated user
     * @returns Auth response with tokens
     */
    async login(user: User): Promise<AuthResponseDto> {
        const tokens = await this.generateTokens(user);

        this.logger.log(`User logged in: ${user.id}`);

        return this.buildAuthResponse(user, tokens);
    }

    /**
     * Validate user credentials
     * 
     * @param email - User email
     * @param password - User password
     * @returns User entity if valid, null otherwise
     */
    async validateUser(email: string, password: string): Promise<User | null> {
        const user = await this.usersService.findByEmail(email);

        if (!user) {
            return null;
        }

        const isPasswordValid = await this.usersService.validatePassword(
            password,
            user.password,
        );

        if (!isPasswordValid) {
            return null;
        }

        return user;
    }

    /**
     * Refresh access token
     * 
     * @param refreshToken - Refresh token
     * @returns Auth response with new tokens
     */
    async refreshToken(refreshToken: string): Promise<AuthResponseDto> {
        try {
            const payload = this.jwtService.verify(refreshToken, {
                secret: this.configService.get<string>('jwt.refreshSecret'),
            });

            const user = await this.usersService.findByEmail(payload.email);

            if (!user) {
                throw new UnauthorizedException('User not found');
            }

            const tokens = await this.generateTokens(user);

            return this.buildAuthResponse(user, tokens);
        } catch {
            throw new UnauthorizedException('Invalid refresh token');
        }
    }

    /**
     * Generate access and refresh tokens
     * 
     * @param user - User entity
     * @returns Object with access and refresh tokens
     */
    private async generateTokens(user: User): Promise<{
        accessToken: string;
        refreshToken: string;
    }> {
        const payload = {
            sub: user.id,
            email: user.email,
            role: user.role,
        };

        const accessToken = this.jwtService.sign(payload, {
            secret: this.configService.get<string>('jwt.secret'),
            expiresIn: this.configService.get<number>('jwt.expiration'),
        });

        const refreshToken = this.jwtService.sign(payload, {
            secret: this.configService.get<string>('jwt.refreshSecret'),
            expiresIn: this.configService.get<number>('jwt.refreshExpiration'),
        });

        return { accessToken, refreshToken };
    }

    /**
     * Build auth response DTO
     * 
     * @param user - User entity
     * @param tokens - Access and refresh tokens
     * @returns Auth response DTO
     */
    private buildAuthResponse(
        user: UserResponseDto,
        tokens: { accessToken: string; refreshToken: string },
    ): AuthResponseDto {
        const response = new AuthResponseDto();
        response.accessToken = tokens.accessToken;
        response.refreshToken = tokens.refreshToken;
        response.tokenType = 'Bearer';
        response.expiresIn = this.configService.get<number>('jwt.expiration');
        response.user = user;
        return response;
    }
}
