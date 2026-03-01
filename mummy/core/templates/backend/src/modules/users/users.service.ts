/**
 * Users Service
 * ==============
 * Business logic layer for user operations.
 * 
 * @module modules/users/users.service
 */
import {
    Injectable,
    NotFoundException,
    ConflictException,
    Logger,
} from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import * as bcrypt from 'bcrypt';

import { UsersRepository } from './users.repository';
import { User, UserRole } from './entities/user.entity';
import { CreateUserDto } from './dto/create-user.dto';
import { UpdateUserDto } from './dto/update-user.dto';
import { UserResponseDto } from './dto/user-response.dto';

/**
 * Users Service
 * 
 * Handles business logic for:
 * - User creation
 * - User updates
 * - User retrieval
 * - User deletion
 * - Password hashing
 */
@Injectable()
export class UsersService {
    private readonly logger = new Logger(UsersService.name);

    constructor(
        private readonly usersRepository: UsersRepository,
        private readonly configService: ConfigService,
    ) { }

    /**
     * Create a new user
     * 
     * @param createUserDto - User creation data
     * @returns Created user response
     * @throws ConflictException if email already exists
     */
    async create(createUserDto: CreateUserDto): Promise<UserResponseDto> {
        const { email, password, ...rest } = createUserDto;

        // Check if email already exists
        const existingUser = await this.usersRepository.findByEmail(email);
        if (existingUser) {
            throw new ConflictException('Email already exists');
        }

        // Hash password
        const saltRounds = this.configService.get<number>('jwt.bcryptSaltRounds', 10);
        const hashedPassword = await bcrypt.hash(password, saltRounds);

        // Create user
        const user = this.usersRepository.create({
            ...rest,
            email: email.toLowerCase(),
            password: hashedPassword,
        });

        const savedUser = await this.usersRepository.save(user);

        this.logger.log(`User created: ${savedUser.id}`);

        return this.toResponseDto(savedUser);
    }

    /**
     * Find all users
     * 
     * @returns Array of user responses
     */
    async findAll(): Promise<UserResponseDto[]> {
        const users = await this.usersRepository.find({
            order: { createdAt: 'DESC' },
        });

        return users.map((user) => this.toResponseDto(user));
    }

    /**
     * Find a user by ID
     * 
     * @param id - User UUID
     * @returns User response
     * @throws NotFoundException if user not found
     */
    async findOne(id: string): Promise<UserResponseDto> {
        const user = await this.usersRepository.findById(id);

        if (!user) {
            throw new NotFoundException(`User with ID ${id} not found`);
        }

        return this.toResponseDto(user);
    }

    /**
     * Find a user by email (includes password for auth)
     * 
     * @param email - User email
     * @returns User entity with password
     */
    async findByEmail(email: string): Promise<User | null> {
        return this.usersRepository
            .createQueryBuilder('user')
            .where('user.email = :email', { email: email.toLowerCase() })
            .addSelect('user.password')
            .getOne();
    }

    /**
     * Update a user
     * 
     * @param id - User UUID
     * @param updateUserDto - Update data
     * @returns Updated user response
     * @throws NotFoundException if user not found
     * @throws ConflictException if email already exists
     */
    async update(id: string, updateUserDto: UpdateUserDto): Promise<UserResponseDto> {
        const user = await this.usersRepository.findById(id);

        if (!user) {
            throw new NotFoundException(`User with ID ${id} not found`);
        }

        // Check email uniqueness if updating email
        if (updateUserDto.email && updateUserDto.email !== user.email) {
            const emailExists = await this.usersRepository.emailExists(updateUserDto.email);
            if (emailExists) {
                throw new ConflictException('Email already exists');
            }
        }

        // Hash password if updating
        if (updateUserDto.password) {
            const saltRounds = this.configService.get<number>('jwt.bcryptSaltRounds', 10);
            updateUserDto.password = await bcrypt.hash(updateUserDto.password, saltRounds);
        }

        // Update user
        Object.assign(user, {
            ...updateUserDto,
            email: updateUserDto.email?.toLowerCase() ?? user.email,
        });

        const updatedUser = await this.usersRepository.save(user);

        this.logger.log(`User updated: ${id}`);

        return this.toResponseDto(updatedUser);
    }

    /**
     * Delete a user
     * 
     * @param id - User UUID
     * @throws NotFoundException if user not found
     */
    async remove(id: string): Promise<void> {
        const user = await this.usersRepository.findById(id);

        if (!user) {
            throw new NotFoundException(`User with ID ${id} not found`);
        }

        await this.usersRepository.remove(user);

        this.logger.log(`User deleted: ${id}`);
    }

    /**
     * Validate user password
     * 
     * @param plainPassword - Plain text password
     * @param hashedPassword - Hashed password
     * @returns True if password matches
     */
    async validatePassword(
        plainPassword: string,
        hashedPassword: string,
    ): Promise<boolean> {
        return bcrypt.compare(plainPassword, hashedPassword);
    }

    /**
     * Convert User entity to UserResponseDto
     * 
     * @param user - User entity
     * @returns User response DTO
     */
    private toResponseDto(user: User): UserResponseDto {
        const response = new UserResponseDto();
        response.id = user.id;
        response.email = user.email;
        response.firstName = user.firstName;
        response.lastName = user.lastName;
        response.fullName = user.fullName;
        response.role = user.role;
        response.isActive = user.isActive;
        response.avatarUrl = user.avatarUrl;
        response.createdAt = user.createdAt;
        response.updatedAt = user.updatedAt;
        return response;
    }
}
