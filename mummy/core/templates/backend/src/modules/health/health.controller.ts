/**
 * Health Controller
 * =================
 * Provides health check endpoints for monitoring and load balancers.
 * 
 * @module modules/health/health.controller
 */
import { Controller, Get } from '@nestjs/common';
import {
    HealthCheck,
    HealthCheckService,
    TypeOrmHealthIndicator,
    MemoryHealthIndicator,
    DiskHealthIndicator,
} from '@nestjs/terminus';
import { ApiTags, ApiOperation, ApiResponse } from '@nestjs/swagger';

/**
 * Health Controller
 * 
 * Endpoints:
 * - GET /health: Full health check
 * - GET /health/live: Liveness probe (Kubernetes)
 * - GET /health/ready: Readiness probe (Kubernetes)
 */
@ApiTags('Health')
@Controller('health')
export class HealthController {
    constructor(
        private health: HealthCheckService,
        private db: TypeOrmHealthIndicator,
        private memory: MemoryHealthIndicator,
        private disk: DiskHealthIndicator,
    ) { }

    /**
     * Full health check
     * Checks database, memory, and disk storage
     */
    @Get()
    @HealthCheck()
    @ApiOperation({ summary: 'Full health check' })
    @ApiResponse({ status: 200, description: 'All services are healthy' })
    @ApiResponse({ status: 503, description: 'One or more services are unhealthy' })
    check() {
        return this.health.check([
            // Database ping check
            () => this.db.pingCheck('database'),
            // Memory check (heap should not exceed 150MB)
            () => this.memory.checkHeap('memory_heap', 150 * 1024 * 1024),
            // Memory check (RSS should not exceed 150MB)
            () => this.memory.checkRSS('memory_rss', 150 * 1024 * 1024),
            // Disk check (storage should have at least 1GB free)
            () => this.disk.checkStorage('disk', { thresholdPercent: 0.9, path: '/' }),
        ]);
    }

    /**
     * Liveness probe
     * Used by Kubernetes to determine if the container should be restarted
     */
    @Get('live')
    @ApiOperation({ summary: 'Liveness probe' })
    @ApiResponse({ status: 200, description: 'Service is alive' })
    liveness() {
        return { status: 'ok', timestamp: new Date().toISOString() };
    }

    /**
     * Readiness probe
     * Used by Kubernetes to determine if the container is ready to accept traffic
     */
    @Get('ready')
    @HealthCheck()
    @ApiOperation({ summary: 'Readiness probe' })
    @ApiResponse({ status: 200, description: 'Service is ready' })
    @ApiResponse({ status: 503, description: 'Service is not ready' })
    readiness() {
        return this.health.check([
            () => this.db.pingCheck('database'),
        ]);
    }
}
