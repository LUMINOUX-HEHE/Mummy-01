/**
 * Current User Decorator
 * =======================
 * Decorator to extract the current user from the request.
 * 
 * @module modules/auth/decorators/current-user.decorator
 */
import { createParamDecorator, ExecutionContext } from '@nestjs/common';
import { User } from '../../users/entities/user.entity';

/**
 * Current User Decorator
 * 
 * Extracts the authenticated user from the request.
 * 
 * @example
 * @Get('profile')
 * getProfile(@CurrentUser() user: User) {
 *   return user;
 * }
 * 
 * @example
 * @Get('profile')
 * getProfile(@CurrentUser('id') userId: string) {
 *   return userId;
 * }
 */
export const CurrentUser = createParamDecorator(
    (data: keyof User | undefined, ctx: ExecutionContext) => {
        const request = ctx.switchToHttp().getRequest();
        const user = request.user as User;

        if (!user) {
            return null;
        }

        return data ? user[data] : user;
    },
);
