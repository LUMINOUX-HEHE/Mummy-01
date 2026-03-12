import { Module } from '@nestjs/common';

import { AuthModule } from './modules/auth/auth.module';
import { AuditModule } from './modules/audit/audit.module';
import { HealthModule } from './modules/health/health.module';
import { PlatformModule } from './modules/platform/platform.module';
import { SearchModule } from './modules/search/search.module';
import { UsersModule } from './modules/users/users.module';

@Module({
  imports: [
    PlatformModule,
    AuthModule,
    UsersModule,
    AuditModule,
    SearchModule,
    HealthModule,
  ],
})
export class AppModule {}
