/**
 * Local Auth Guard
 * =================
 * Guard for email/password authentication.
 * 
 * @module modules/auth/guards/local-auth.guard
 */
import { Injectable } from '@nestjs/common';
import { AuthGuard } from '@nestjs/passport';

/**
 * Local Auth Guard
 * 
 * Use this guard for login endpoint.
 * 
 * @example
 * @UseGuards(LocalAuthGuard)
 * @Post('login')
 * login(@CurrentUser() user: User) {}
 */
@Injectable()
export class LocalAuthGuard extends AuthGuard('local') { }
