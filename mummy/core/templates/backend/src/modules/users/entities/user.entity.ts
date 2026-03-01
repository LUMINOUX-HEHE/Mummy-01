/**
 * User Entity
 * ============
 * TypeORM entity representing a user in the database.
 * 
 * @module modules/users/entities/user.entity
 */
import {
    Entity,
    PrimaryGeneratedColumn,
    Column,
    CreateDateColumn,
    UpdateDateColumn,
    Index,
} from 'typeorm';
import { ApiProperty, ApiHideProperty } from '@nestjs/swagger';

/**
 * User role enumeration
 */
export enum UserRole {
    USER = 'user',
    ADMIN = 'admin',
    MODERATOR = 'moderator',
}

/**
 * User Entity
 * 
 * Represents a user in the system with:
 * - Unique identifier (UUID)
 * - Email (unique, indexed)
 * - Password (hashed)
 * - Profile information
 * - Role-based access
 * - Timestamps
 */
@Entity('users')
export class User {
    @ApiProperty({
        description: 'Unique user identifier',
        example: '123e4567-e89b-12d3-a456-426614174000',
    })
    @PrimaryGeneratedColumn('uuid')
    id: string;

    @ApiProperty({
        description: 'User email address',
        example: 'user@example.com',
    })
    @Index({ unique: true })
    @Column({ type: 'varchar', length: 255, unique: true })
    email: string;

    @ApiHideProperty()
    @Column({ type: 'varchar', length: 255, select: false })
    password: string;

    @ApiProperty({
        description: 'User first name',
        example: 'John',
    })
    @Column({ type: 'varchar', length: 100 })
    firstName: string;

    @ApiProperty({
        description: 'User last name',
        example: 'Doe',
    })
    @Column({ type: 'varchar', length: 100 })
    lastName: string;

    @ApiProperty({
        description: 'User role',
        enum: UserRole,
        example: UserRole.USER,
    })
    @Column({
        type: 'enum',
        enum: UserRole,
        default: UserRole.USER,
    })
    role: UserRole;

    @ApiProperty({
        description: 'Whether the user is active',
        example: true,
    })
    @Column({ type: 'boolean', default: true })
    isActive: boolean;

    @ApiProperty({
        description: 'User avatar URL',
        example: 'https://example.com/avatar.jpg',
        required: false,
    })
    @Column({ type: 'varchar', length: 500, nullable: true })
    avatarUrl: string | null;

    @ApiProperty({
        description: 'Account creation timestamp',
        example: '2024-01-01T00:00:00.000Z',
    })
    @CreateDateColumn({ type: 'timestamptz' })
    createdAt: Date;

    @ApiProperty({
        description: 'Last update timestamp',
        example: '2024-01-01T00:00:00.000Z',
    })
    @UpdateDateColumn({ type: 'timestamptz' })
    updatedAt: Date;

    /**
     * Get user's full name
     */
    get fullName(): string {
        return `${this.firstName} ${this.lastName}`;
    }
}
