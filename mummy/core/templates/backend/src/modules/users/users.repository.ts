/**
 * Users Repository
 * =================
 * Data access layer for user operations.
 * 
 * @module modules/users/users.repository
 */
import { Injectable } from '@nestjs/common';
import { DataSource, Repository, SelectQueryBuilder } from 'typeorm';
import { User, UserRole } from './entities/user.entity';

/**
 * Users Repository
 * 
 * Provides data access methods for User entity.
 * Implements the Repository pattern for separation of concerns.
 */
@Injectable()
export class UsersRepository extends Repository<User> {
    constructor(private dataSource: DataSource) {
        super(User, dataSource.createEntityManager());
    }

    /**
     * Find a user by email
     * 
     * @param email - User email address
     * @returns User entity or null
     */
    async findByEmail(email: string): Promise<User | null> {
        return this.findOne({
            where: { email: email.toLowerCase() },
        });
    }

    /**
     * Find a user by ID
     * 
     * @param id - User UUID
     * @returns User entity or null
     */
    async findById(id: string): Promise<User | null> {
        return this.findOne({
            where: { id },
        });
    }

    /**
     * Find all active users
     * 
     * @returns Array of active users
     */
    async findAllActive(): Promise<User[]> {
        return this.find({
            where: { isActive: true },
            order: { createdAt: 'DESC' },
        });
    }

    /**
     * Find users by role
     * 
     * @param role - User role
     * @returns Array of users with the specified role
     */
    async findByRole(role: UserRole): Promise<User[]> {
        return this.find({
            where: { role },
            order: { createdAt: 'DESC' },
        });
    }

    /**
     * Check if email exists
     * 
     * @param email - Email to check
     * @returns True if email exists
     */
    async emailExists(email: string): Promise<boolean> {
        const count = await this.count({
            where: { email: email.toLowerCase() },
        });
        return count > 0;
    }

    /**
     * Update user's last login timestamp
     * 
     * @param id - User UUID
     */
    async updateLastLogin(id: string): Promise<void> {
        await this.update(id, {
            updatedAt: new Date(),
        });
    }

    /**
     * Activate/Deactivate a user
     * 
     * @param id - User UUID
     * @param isActive - Active status
     */
    async setActiveStatus(id: string, isActive: boolean): Promise<void> {
        await this.update(id, { isActive });
    }

    /**
     * Create paginated query builder
     * 
     * @param alias - Query builder alias
     * @returns Query builder for pagination
     */
    createPaginatedQueryBuilder(alias: string): SelectQueryBuilder<User> {
        return this.createQueryBuilder(alias)
            .orderBy(`${alias}.createdAt`, 'DESC');
    }
}
