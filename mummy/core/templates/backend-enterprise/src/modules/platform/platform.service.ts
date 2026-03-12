import { Injectable } from '@nestjs/common';

@Injectable()
export class PlatformService {
  getCapabilities() {
    return {
      tenancy: true,
      rbac: true,
      audit: true,
      integrations: ['oauth', 'stripe', 'redis', 'elasticsearch'],
    };
  }
}
