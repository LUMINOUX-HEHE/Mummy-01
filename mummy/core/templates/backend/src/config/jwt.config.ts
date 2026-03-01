/**
 * JWT Configuration
 * =================
 * Defines JWT authentication settings loaded from environment variables.
 * 
 * @module config/jwt.config
 */
import { registerAs } from '@nestjs/config';

/**
 * JWT configuration interface
 * Defines the shape of JWT settings
 */
export interface JwtConfig {
    secret: string;
    expiration: number;
    refreshSecret: string;
    refreshExpiration: number;
    bcryptSaltRounds: number;
}

/**
 * JWT configuration factory
 * Loads settings from environment variables with defaults
 */
export const jwtConfig = registerAs(
    'jwt',
    (): JwtConfig => ({
        secret: process.env.JWT_SECRET || 'your-super-secret-jwt-key-change-in-production',
        expiration: parseInt(process.env.JWT_EXPIRATION || '3600', 10), // 1 hour
        refreshSecret: process.env.JWT_REFRESH_SECRET || 'your-super-secret-refresh-key-change-in-production',
        refreshExpiration: parseInt(process.env.JWT_REFRESH_EXPIRATION || '604800', 10), // 7 days
        bcryptSaltRounds: parseInt(process.env.BCRYPT_SALT_ROUNDS || '10', 10),
    }),
);
