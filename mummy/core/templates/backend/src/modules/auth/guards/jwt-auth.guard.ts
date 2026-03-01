/**
 * JWT Auth Guard
 * ===============
 * Guard that protects routes requiring JWT authentication.
 * 
 * @module modules/auth/guards/jwt-auth.guard
 */
import { Injectable, ExecutionContext } from '@nestjs/common';
import { AuthGuard } from '@nestjs/passport';

/**
 * JWT Auth Guard
 * 
 * Use this guard to protect routes that require authentication.
 * 
 * @example
 * @UseGuards(JwtAuthGuard)
 * @Get('profile')
 * getProfile(@CurrentUser() user: User) {}
 */
@Injectable()
export class JwtAuthGuard extends AuthGuard('jwt') {
    canActivate(context: ExecutionContext) {
        return super.canActivate(context);
    }
}
