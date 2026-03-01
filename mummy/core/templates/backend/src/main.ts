/**
 * NestJS Application Entry Point
 * ===============================
 * Bootstraps the application with all middleware and configurations.
 * 
 * @module main
 */
import { NestFactory } from '@nestjs/core';
import { ValidationPipe, VersioningType } from '@nestjs/common';
import { SwaggerModule, DocumentBuilder } from '@nestjs/swagger';
import { ConfigService } from '@nestjs/config';
import helmet from 'helmet';
import compression from 'compression';

import { AppModule } from './app.module';
import { HttpExceptionFilter } from './common/filters/http-exception.filter';
import { TransformInterceptor } from './common/interceptors/transform.interceptor';
import { LoggingInterceptor } from './common/interceptors/logging.interceptor';

/**
 * Bootstrap the NestJS application
 * 
 * Sets up:
 * - Security middleware (Helmet, CORS)
 * - Compression
 * - Global validation pipe
 * - Exception filters
 * - Response transformation
 * - Request logging
 * - API versioning
 * - Swagger documentation
 */
async function bootstrap() {
    const app = await NestFactory.create(AppModule, {
        logger: ['error', 'warn', 'log', 'debug', 'verbose'],
    });

    const configService = app.get(ConfigService);
    const port = configService.get<number>('PORT', 3000);
    const apiPrefix = configService.get<string>('API_PREFIX', 'api/v1');

    // ============================================
    // SECURITY MIDDLEWARE
    // ============================================
    app.use(helmet());
    app.use(compression());

    // CORS Configuration
    // Default includes common frontend development ports
    const defaultCorsOrigins = [
        'http://localhost:3000',    // Same origin (for serving frontend from backend)
        'http://localhost:4200',    // Angular CLI default
        'http://localhost:5173',    // Vite default
        'http://localhost:8080',    // Vue CLI / webpack default
        'http://127.0.0.1:3000',
        'http://127.0.0.1:4200',
        'http://127.0.0.1:5173',
        'http://127.0.0.1:8080',
    ];

    app.enableCors({
        origin: configService.get<string>('CORS_ORIGINS', defaultCorsOrigins.join(',')).split(','),
        methods: ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
        credentials: true,
        allowedHeaders: ['Content-Type', 'Authorization', 'X-Requested-With'],
    });

    // ============================================
    // GLOBAL PIPES
    // ============================================
    app.useGlobalPipes(
        new ValidationPipe({
            whitelist: true, // Strip non-whitelisted properties
            forbidNonWhitelisted: true, // Throw error on non-whitelisted properties
            transform: true, // Transform payloads to DTO instances
            transformOptions: {
                enableImplicitConversion: true, // Enable implicit type conversion
            },
            disableErrorMessages: configService.get('NODE_ENV') === 'production',
        }),
    );

    // ============================================
    // GLOBAL FILTERS & INTERCEPTORS
    // ============================================
    app.useGlobalFilters(new HttpExceptionFilter());
    app.useGlobalInterceptors(new TransformInterceptor());
    app.useGlobalInterceptors(new LoggingInterceptor());

    // ============================================
    // API VERSIONING
    // ============================================
    app.enableVersioning({
        type: VersioningType.URI,
        defaultVersion: '1',
    });

    // ============================================
    // GLOBAL PREFIX
    // ============================================
    app.setGlobalPrefix(apiPrefix);

    // ============================================
    // SWAGGER DOCUMENTATION
    // ============================================
    if (configService.get<boolean>('SWAGGER_ENABLED', true)) {
        const swaggerConfig = new DocumentBuilder()
            .setTitle(configService.get<string>('APP_NAME', 'NestJS API'))
            .setDescription(
                'Enterprise-grade NestJS backend with TypeScript, TypeORM, and strict validation',
            )
            .setVersion(configService.get<string>('APP_VERSION', '1.0.0'))
            .addBearerAuth()
            .addServer(`http://localhost:${port}`)
            .addServer(`https://api.example.com`)
            .build();

        const document = SwaggerModule.createDocument(app, swaggerConfig, {
            ignoreGlobalPrefix: false,
        });

        SwaggerModule.setup(
            configService.get<string>('SWAGGER_PATH', 'api/docs'),
            app,
            document,
            {
                swaggerOptions: {
                    persistAuthorization: true,
                    tagsSorter: 'alpha',
                    operationsSorter: 'alpha',
                },
            },
        );
    }

    // ============================================
    // START SERVER
    // ============================================
    await app.listen(port);

    console.log(`
  ╔════════════════════════════════════════════════════════════════╗
  ║                                                                ║
  ║   🚀 ${configService.get('APP_NAME')} is running!                        
  ║                                                                ║
  ║   📍 Local:   http://localhost:${port}/${apiPrefix}
  ║   📖 Docs:    http://localhost:${port}/${configService.get('SWAGGER_PATH', 'api/docs')}
  ║   🌍 Env:     ${configService.get('NODE_ENV', 'development')}
  ║                                                                ║
  ╚════════════════════════════════════════════════════════════════╝
  `);
}

bootstrap().catch((error) => {
    console.error('Failed to start application:', error);
    process.exit(1);
});
