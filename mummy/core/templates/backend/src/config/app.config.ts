/**
 * Application Configuration
 * =========================
 * Defines application-level settings loaded from environment variables.
 * 
 * @module config/app.config
 */
import { registerAs } from '@nestjs/config';

/**
 * Application configuration interface
 * Defines the shape of application settings
 */
export interface AppConfig {
    nodeEnv: 'development' | 'staging' | 'production' | 'test';
    port: number;
    name: string;
    version: string;
    apiPrefix: string;
    corsOrigins: string[];
    rateLimitTtl: number;
    rateLimitMax: number;
    swaggerEnabled: boolean;
    swaggerPath: string;
    logLevel: string;
    logFormat: string;
}

/**
 * Application configuration factory
 * Loads settings from environment variables with defaults
 */
export const appConfig = registerAs(
    'app',
    (): AppConfig => ({
        // Environment
        nodeEnv: (process.env.NODE_ENV as AppConfig['nodeEnv']) || 'development',

        // Server
        port: parseInt(process.env.PORT || '3000', 10),
        name: process.env.APP_NAME || 'NestJS Backend API',
        version: process.env.APP_VERSION || '1.0.0',
        apiPrefix: process.env.API_PREFIX || 'api/v1',

        // CORS
        corsOrigins: (process.env.CORS_ORIGINS || 'http://localhost:3000')
            .split(',')
            .map((origin) => origin.trim()),

        // Rate Limiting
        rateLimitTtl: parseInt(process.env.RATE_LIMIT_TTL || '60', 10),
        rateLimitMax: parseInt(process.env.RATE_LIMIT_MAX || '100', 10),

        // Swagger
        swaggerEnabled: process.env.SWAGGER_ENABLED === 'true',
        swaggerPath: process.env.SWAGGER_PATH || 'api/docs',

        // Logging
        logLevel: process.env.LOG_LEVEL || 'info',
        logFormat: process.env.LOG_FORMAT || 'json',
    }),
);
