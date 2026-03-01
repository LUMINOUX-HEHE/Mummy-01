/**
 * TypeORM Data Source
 * ====================
 * Database connection configuration for migrations.
 * 
 * IMPORTANT: This file is used by the TypeORM CLI for running migrations.
 * It should NOT be used directly in the application (use app.module.ts instead).
 * 
 * @module database/data-source
 */
import { DataSource, DataSourceOptions } from 'typeorm';
import * as dotenv from 'dotenv';

// Load environment variables
dotenv.config();

/**
 * Database connection options
 * Configured for production-safe migrations
 */
const dataSourceOptions: DataSourceOptions = {
    type: 'postgres',
    host: process.env.DB_HOST || 'localhost',
    port: parseInt(process.env.DB_PORT || '5432', 10),
    username: process.env.DB_USERNAME || 'postgres',
    password: process.env.DB_PASSWORD || 'postgres',
    database: process.env.DB_DATABASE || 'nestjs_db',

    // SSL configuration for production
    ssl: process.env.DB_SSL === 'true' || process.env.NODE_ENV === 'production'
        ? { rejectUnauthorized: false }
        : false,

    // Migration settings
    migrations: ['src/database/migrations/*.ts'],
    migrationsTableName: process.env.DB_MIGRATIONS_TABLE || 'migrations',
    migrationsRun: false, // Let the application handle this

    // Entity settings
    entities: ['src/modules/**/*.entity.ts'],

    // Development settings
    synchronize: false, // ALWAYS false - use migrations
    logging: process.env.DB_LOGGING === 'true',

    // Pool settings
    poolSize: parseInt(process.env.DB_POOL_SIZE || '10', 10),
    extra: {
        max: parseInt(process.env.DB_POOL_SIZE || '10', 10),
        idleTimeoutMillis: 30000,
        connectionTimeoutMillis: 5000,
    },
};

/**
 * Data source instance for TypeORM CLI
 */
export const AppDataSource = new DataSource(dataSourceOptions);

// Export for CLI usage
export default AppDataSource;
