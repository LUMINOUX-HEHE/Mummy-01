/**
 * JWT Strategy
 * =============
 * Passport strategy for JWT authentication.
 * 
 * @module modules/auth/strategies/jwt.strategy
 */
import { Injectable, UnauthorizedException } from '@nestjs/common';
import { PassportStrategy } from '@nestjs/passport';
import { ExtractJwt, Strategy } from 'passport-jwt';
import { ConfigService } from '@nestjs/config';

import { UsersService } from '../../users/users.service';
import { User } from '../../users/entities/user.entity';

/**
 * JWT Payload interface
 */
export interface JwtPayload {
    sub: string; // User ID
    email: string;
    role: string;
    iat?: number;
    exp?: number;
}

/**
 * JWT Strategy
 * 
 * Validates JWT tokens and extracts user information.
 */
@Injectable()
export class JwtStrategy extends PassportStrategy(Strategy) {
    constructor(
        private readonly configService: ConfigService,
        private readonly usersService: UsersService,
    ) {
        super({
            jwtFromRequest: ExtractJwt.fromAuthHeaderAsBearerToken(),
            ignoreExpiration: false,
            secretOrKey: configService.get<string>('jwt.secret'),
        });
    }

    /**
     * Validate JWT payload
     * 
     * @param payload - JWT payload
     * @returns User entity
     * @throws UnauthorizedException if user not found or inactive
     */
    async validate(payload: JwtPayload): Promise<User> {
        const user = await this.usersService.findByEmail(payload.email);

        if (!user) {
            throw new UnauthorizedException('User not found');
        }

        if (!user.isActive) {
            throw new UnauthorizedException('User account is deactivated');
        }

        return user;
    }
}
