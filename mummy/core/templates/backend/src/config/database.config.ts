/**
 * Database Configuration
 * ======================
 * Defines database connection settings loaded from environment variables.
 * 
 * IMPORTANT: synchronize is DISABLED by default for production safety.
 * Use TypeORM migrations for schema changes instead.
 * 
 * @module config/database.config
 */
import { registerAs } from '@nestjs/config';

/**
 * Database configuration interface
 * Defines the shape of database settings
 */
export interface DatabaseConfig {
    type: string;
    host: string;
    port: number;
    username: string;
    password: string;
    database: string;
    synchronize: boolean;
    logging: boolean;
    ssl: boolean;
    migrationsRun: boolean;
    migrationsTableName: string;
}

/**
 * Database configuration factory
 * Loads settings from environment variables with defaults
 * 
 * SECURITY: synchronize defaults to false to prevent accidental data loss.
 * Only enable in development with DB_SYNCHRONIZE=true
 */
export const databaseConfig = registerAs(
    'database',
    (): DatabaseConfig => ({
        type: process.env.DB_TYPE || 'postgres',
        host: process.env.DB_HOST || 'localhost',
        port: parseInt(process.env.DB_PORT || '5432', 10),
        username: process.env.DB_USERNAME || 'postgres',
        password: process.env.DB_PASSWORD || 'postgres',
        database: process.env.DB_DATABASE || 'nestjs_db',
        // IMPORTANT: synchronize is disabled by default for production safety
        // Use migrations instead. Only enable in development.
        synchronize: process.env.NODE_ENV === 'development' && process.env.DB_SYNCHRONIZE === 'true',
        logging: process.env.DB_LOGGING === 'true',
        ssl: process.env.DB_SSL === 'true' || process.env.NODE_ENV === 'production',
        // Auto-run migrations on startup (recommended for production)
        migrationsRun: process.env.DB_MIGRATIONS_RUN !== 'false',
        migrationsTableName: process.env.DB_MIGRATIONS_TABLE || 'migrations',
    }),
);
