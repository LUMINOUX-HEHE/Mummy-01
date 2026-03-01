/**
 * Roles Decorator
 * ================
 * Decorator for specifying required roles for route access.
 * 
 * @module modules/auth/decorators/roles.decorator
 */
import { SetMetadata } from '@nestjs/common';
import { UserRole } from '../../users/entities/user.entity';

/**
 * Roles metadata key
 */
export const ROLES_KEY = 'roles';

/**
 * Roles Decorator
 * 
 * Specifies required roles for route access.
 * Must be used with RolesGuard.
 * 
 * @example
 * @UseGuards(JwtAuthGuard, RolesGuard)
 * @Roles(UserRole.ADMIN)
 * @Get('admin')
 * getAdminData() {}
 * 
 * @example
 * @UseGuards(JwtAuthGuard, RolesGuard)
 * @Roles(UserRole.ADMIN, UserRole.MODERATOR)
 * @Get('moderate')
 * getModeratorData() {}
 */
export const Roles = (...roles: UserRole[]) => SetMetadata(ROLES_KEY, roles);
