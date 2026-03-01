/**
 * Migration: Create User Table
 * ============================
 * Initial migration to create the users table with all required fields.
 * 
 * @migration 1700000000000-CreateUserTable
 */
import { MigrationInterface, QueryRunner, Table, TableIndex } from 'typeorm';

export class CreateUserTable1700000000000 implements MigrationInterface {
    name = 'CreateUserTable1700000000000';

    public async up(queryRunner: QueryRunner): Promise<void> {
        await queryRunner.createTable(
            new Table({
                name: 'users',
                columns: [
                    {
                        name: 'id',
                        type: 'uuid',
                        isPrimary: true,
                        generationStrategy: 'uuid',
                        default: 'uuid_generate_v4()',
                    },
                    {
                        name: 'email',
                        type: 'varchar',
                        length: '255',
                        isUnique: true,
                        isNullable: false,
                    },
                    {
                        name: 'password',
                        type: 'varchar',
                        length: '255',
                        isNullable: false,
                    },
                    {
                        name: 'first_name',
                        type: 'varchar',
                        length: '100',
                        isNullable: false,
                    },
                    {
                        name: 'last_name',
                        type: 'varchar',
                        length: '100',
                        isNullable: false,
                    },
                    {
                        name: 'role',
                        type: 'enum',
                        enum: ['user', 'admin', 'moderator'],
                        default: "'user'",
                    },
                    {
                        name: 'is_active',
                        type: 'boolean',
                        default: true,
                    },
                    {
                        name: 'avatar_url',
                        type: 'varchar',
                        length: '500',
                        isNullable: true,
                    },
                    {
                        name: 'created_at',
                        type: 'timestamp',
                        default: 'CURRENT_TIMESTAMP',
                    },
                    {
                        name: 'updated_at',
                        type: 'timestamp',
                        default: 'CURRENT_TIMESTAMP',
                        onUpdate: 'CURRENT_TIMESTAMP',
                    },
                ],
            }),
            true,
        );

        // Create index on email for faster lookups
        await queryRunner.createIndex(
            'users',
            new TableIndex({
                name: 'IDX_users_email',
                columnNames: ['email'],
                isUnique: true,
            }),
        );

        // Create index on role for filtering
        await queryRunner.createIndex(
            'users',
            new TableIndex({
                name: 'IDX_users_role',
                columnNames: ['role'],
            }),
        );
    }

    public async down(queryRunner: QueryRunner): Promise<void> {
        await queryRunner.dropIndex('users', 'IDX_users_role');
        await queryRunner.dropIndex('users', 'IDX_users_email');
        await queryRunner.dropTable('users');
    }
}
