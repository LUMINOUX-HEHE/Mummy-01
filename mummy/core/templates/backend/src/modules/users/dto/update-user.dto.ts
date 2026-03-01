/**
 * Update User DTO
 * ================
 * Data Transfer Object for updating an existing user.
 * 
 * @module modules/users/dto/update-user.dto
 */
import { ApiPropertyOptional, PartialType } from '@nestjs/swagger';
import { IsOptional, IsBoolean } from 'class-validator';
import { CreateUserDto } from './create-user.dto';

/**
 * Update User DTO
 * 
 * Extends CreateUserDto with PartialType to make all fields optional.
 * Adds additional fields for updates (isActive).
 */
export class UpdateUserDto extends PartialType(CreateUserDto) {
    @ApiPropertyOptional({
        description: 'Whether the user is active',
        example: true,
    })
    @IsOptional()
    @IsBoolean({ message: 'isActive must be a boolean' })
    isActive?: boolean;
}
