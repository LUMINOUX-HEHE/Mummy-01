/**
 * Logging Interceptor
 * ===================
 * Interceptor that logs all incoming requests and outgoing responses.
 * 
 * @module common/interceptors/logging.interceptor
 */
import {
    Injectable,
    NestInterceptor,
    ExecutionContext,
    CallHandler,
    Logger,
} from '@nestjs/common';
import { Observable } from 'rxjs';
import { tap } from 'rxjs/operators';
import { Request, Response } from 'express';

/**
 * Logging Interceptor
 * 
 * Logs:
 * - Request method, URL, and body
 * - Response time
 * - Response status code
 */
@Injectable()
export class LoggingInterceptor implements NestInterceptor {
    private readonly logger = new Logger('HTTP');

    intercept(context: ExecutionContext, next: CallHandler): Observable<unknown> {
        const request = context.switchToHttp().getRequest<Request>();
        const response = context.switchToHttp().getResponse<Response>();

        const { method, url, body } = request;
        const startTime = Date.now();

        // Log incoming request
        this.logger.log(
            `→ ${method} ${url} ${body ? JSON.stringify(body) : ''}`,
        );

        return next.handle().pipe(
            tap({
                next: () => {
                    const endTime = Date.now();
                    const duration = endTime - startTime;

                    // Log outgoing response
                    this.logger.log(
                        `← ${method} ${url} ${response.statusCode} ${duration}ms`,
                    );
                },
                error: (error: Error) => {
                    const endTime = Date.now();
                    const duration = endTime - startTime;

                    // Log error response
                    this.logger.error(
                        `← ${method} ${url} ${error.message} ${duration}ms`,
                    );
                },
            }),
        );
    }
}
