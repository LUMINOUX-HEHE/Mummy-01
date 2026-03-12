import { Controller, Get } from '@nestjs/common';

@Controller('platform')
export class PlatformController {
  @Get('ready')
  readiness() {
    return {
      status: 'ok',
      capabilities: ['tenancy', 'rbac', 'audit', 'search'],
    };
  }
}
