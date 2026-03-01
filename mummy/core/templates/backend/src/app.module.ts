/**
 * Application Root Module
 * =======================
 * Main module that imports all feature modules and configures global providers.
 * 
 * @module AppModule
 */
import { Module } from '@nestjs/common';
import { ConfigModule, ConfigService } from '@nestjs/config';
import { TypeOrmModule } from '@nestjs/typeorm';
import { ThrottlerModule, ThrottlerGuard } from '@nestjs/throttler';
import { APP_GUARD } from '@nestjs/core';

// Configuration
import { appConfig, databaseConfig, jwtConfig } from './config';

// Modules
import { HealthModule } from './modules/health/health.module';
import { UsersModule } from './modules/users/users.module';
import { AuthModule } from './modules/auth/auth.module';

/**
 * Root Application Module
 * 
 * Imports:
 * - ConfigModule: Environment configuration
 * - TypeOrmModule: Database connection
 * - ThrottlerModule: Rate limiting (globally applied via ThrottlerGuard)
 * - Feature modules: Health, Users, Auth
 */
@Module({
    imports: [
        // ============================================
        // CONFIGURATION
        // ============================================
        ConfigModule.forRoot({
            isGlobal: true,
            load: [appConfig, databaseConfig, jwtConfig],
            envFilePath: ['.env', '.env.local', '.env.development'],
            cache: true,
        }),

        // ============================================
        // DATABASE
        // ============================================
        TypeOrmModule.forRootAsync({
            imports: [ConfigModule],
            inject: [ConfigService],
            useFactory: (configService: ConfigService) => ({
                type: 'postgres',
                host: configService.get<string>('DB_HOST'),
                port: configService.get<number>('DB_PORT'),
                username: configService.get<string>('DB_USERNAME'),
                password: configService.get<string>('DB_PASSWORD'),
                database: configService.get<string>('DB_DATABASE'),
                entities: [__dirname + '/**/*.entity{.ts,.js}'],
                synchronize: configService.get<boolean>('DB_SYNCHRONIZE', false),
                logging: configService.get<boolean>('DB_LOGGING', false),
                ssl: configService.get<boolean>('DB_SSL', false)
                    ? { rejectUnauthorized: false }
                    : false,
                poolSize: 10,
                extra: {
                    max: 20,
                    idleTimeoutMillis: 30000,
                    connectionTimeoutMillis: 2000,
                },
            }),
        }),

        // ============================================
        // RATE LIMITING
        // ============================================
        ThrottlerModule.forRoot([
            {
                ttl: 60000, // 1 minute
                limit: 100, // 100 requests per minute
            },
        ]),

        // ============================================
        // FEATURE MODULES
        // ============================================
        HealthModule,
        UsersModule,
        AuthModule,
    ],
    controllers: [],
    providers: [
        // Global rate limiting guard - applies to all endpoints
        {
            provide: APP_GUARD,
            useClass: ThrottlerGuard,
        },
    ],
})
export class AppModule { }
