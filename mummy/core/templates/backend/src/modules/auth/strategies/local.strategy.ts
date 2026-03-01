/**
 * Local Strategy
 * ===============
 * Passport strategy for email/password authentication.
 * 
 * @module modules/auth/strategies/local.strategy
 */
import { Injectable, UnauthorizedException } from '@nestjs/common';
import { PassportStrategy } from '@nestjs/passport';
import { Strategy } from 'passport-local';

import { AuthService } from '../auth.service';

/**
 * Local Strategy
 * 
 * Validates email and password credentials.
 */
@Injectable()
export class LocalStrategy extends PassportStrategy(Strategy) {
    constructor(private readonly authService: AuthService) {
        super({
            usernameField: 'email',
            passwordField: 'password',
        });
    }

    /**
     * Validate credentials
     * 
     * @param email - User email
     * @param password - User password
     * @returns User entity if valid
     * @throws UnauthorizedException if credentials invalid
     */
    async validate(email: string, password: string) {
        const user = await this.authService.validateUser(email, password);

        if (!user) {
            throw new UnauthorizedException('Invalid credentials');
        }

        return user;
    }
}
