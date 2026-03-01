/**
 * HTTP Exception Filter
 * =====================
 * Global exception filter that catches all HTTP exceptions and formats responses.
 * 
 * @module common/filters/http-exception.filter
 */
import {
    ExceptionFilter,
    Catch,
    ArgumentsHost,
    HttpException,
    HttpStatus,
    Logger,
} from '@nestjs/common';
import { Request, Response } from 'express';

/**
 * Standard error response interface
 */
interface ErrorResponse {
    statusCode: number;
    message: string;
    error: string;
    timestamp: string;
    path: string;
    method: string;
    details?: Record<string, unknown>[];
}

/**
 * Global HTTP Exception Filter
 * 
 * Catches all exceptions and returns a standardized error response.
 * Handles:
 * - HttpException (NestJS exceptions)
 * - Generic Error (unexpected errors)
 */
@Catch()
export class HttpExceptionFilter implements ExceptionFilter {
    private readonly logger = new Logger(HttpExceptionFilter.name);

    catch(exception: unknown, host: ArgumentsHost): void {
        const ctx = host.switchToHttp();
        const response = ctx.getResponse<Response>();
        const request = ctx.getRequest<Request>();

        let status: number;
        let message: string;
        let error: string;
        let details: Record<string, unknown>[] | undefined;

        if (exception instanceof HttpException) {
            status = exception.getStatus();
            const exceptionResponse = exception.getResponse();

            if (typeof exceptionResponse === 'string') {
                message = exceptionResponse;
                error = exception.name;
            } else if (typeof exceptionResponse === 'object' && exceptionResponse !== null) {
                const responseObj = exceptionResponse as Record<string, unknown>;
                message = (responseObj.message as string) || exception.message;
                error = (responseObj.error as string) || exception.name;

                // Handle validation errors (array of messages)
                if (Array.isArray(responseObj.message)) {
                    message = 'Validation failed';
                    details = responseObj.message.map((msg) => ({ message: msg }));
                }
            } else {
                message = exception.message;
                error = exception.name;
            }
        } else if (exception instanceof Error) {
            status = HttpStatus.INTERNAL_SERVER_ERROR;
            message = exception.message;
            error = 'Internal Server Error';

            // Log unexpected errors with stack trace
            this.logger.error(
                `Unexpected error: ${exception.message}`,
                exception.stack,
            );
        } else {
            status = HttpStatus.INTERNAL_SERVER_ERROR;
            message = 'An unexpected error occurred';
            error = 'Internal Server Error';
        }

        const errorResponse: ErrorResponse = {
            statusCode: status,
            message,
            error,
            timestamp: new Date().toISOString(),
            path: request.url,
            method: request.method,
        };

        if (details) {
            errorResponse.details = details;
        }

        // Log the error
        this.logger.error(
            `${request.method} ${request.url} - ${status} - ${message}`,
        );

        response.status(status).json(errorResponse);
    }
}
