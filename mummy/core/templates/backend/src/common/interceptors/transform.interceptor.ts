/**
 * Transform Interceptor
 * =====================
 * Interceptor that transforms all successful responses to a standard format.
 * 
 * @module common/interceptors/transform.interceptor
 */
import {
    Injectable,
    NestInterceptor,
    ExecutionContext,
    CallHandler,
} from '@nestjs/common';
import { Observable } from 'rxjs';
import { map } from 'rxjs/operators';
import { Request } from 'express';

/**
 * Standard success response interface
 */
export interface Response<T> {
    success: true;
    data: T;
    timestamp: string;
    path: string;
}

/**
 * Transform Interceptor
 * 
 * Wraps all successful responses in a standard format:
 * {
 *   success: true,
 *   data: <original response>,
 *   timestamp: <ISO timestamp>,
 *   path: <request path>
 * }
 */
@Injectable()
export class TransformInterceptor<T>
    implements NestInterceptor<T, Response<T>> {
    intercept(
        context: ExecutionContext,
        next: CallHandler,
    ): Observable<Response<T>> {
        const request = context.switchToHttp().getRequest<Request>();

        return next.handle().pipe(
            map((data) => ({
                success: true as const,
                data,
                timestamp: new Date().toISOString(),
                path: request.url,
            })),
        );
    }
}
