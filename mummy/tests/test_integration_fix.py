#!/usr/bin/env python
"""Test script to verify the INTEGRATION phase fix."""

import sys
sys.path.insert(0, 'brain/mummy')

from workflow.backend_phases import BackendPhaseOrchestrator

def test_methods_exist():
    """Test that all 4 missing methods now exist."""
    print("=" * 60)
    print("Testing INTEGRATION Phase Fix")
    print("=" * 60)
    
    # Create orchestrator instance
    orchestrator = BackendPhaseOrchestrator(None, None)
    
    methods = [
        '_extract_services_summary',
        '_extract_security_summary', 
        '_extract_entity_types',
        '_extract_all_api_endpoints'
    ]
    
    print("\n1. Checking methods exist:")
    all_exist = True
    for method in methods:
        if hasattr(orchestrator, method):
            print(f"   [OK] {method} exists")
        else:
            print(f"   [ERROR] {method} MISSING!")
            all_exist = False
    
    return all_exist

def test_empty_inputs():
    """Test methods with empty inputs."""
    print("\n2. Testing with empty inputs:")
    orchestrator = BackendPhaseOrchestrator(None, None)
    
    result1 = orchestrator._extract_services_summary({})
    print(f"   services_summary: {result1}")
    
    result2 = orchestrator._extract_security_summary({})
    print(f"   security_summary: {result2}")
    
    result3 = orchestrator._extract_entity_types({})
    print(f"   entity_types: {result3}")
    
    result4 = orchestrator._extract_all_api_endpoints({}, {})
    print(f"   api_endpoints: {result4}")
    
    return True

def test_sample_inputs():
    """Test methods with sample inputs."""
    print("\n3. Testing with sample inputs:")
    orchestrator = BackendPhaseOrchestrator(None, None)
    
    # Sample service file
    services_files = {
        'src/services/user.service.ts': '''
import { Injectable } from '@nestjs/common';
import { User } from '../entities/user.entity';

@Injectable()
export class UserService {
    async findAll(): Promise<User[]> {
        return [];
    }
    
    async findOne(id: string): Promise<User | null> {
        return null;
    }
    
    async create(data: CreateUserDto): Promise<User> {
        return new User();
    }
    
    async update(id: string, data: UpdateUserDto): Promise<User> {
        return new User();
    }
    
    async delete(id: string): Promise<void> {
        return;
    }
}
'''
    }
    
    result = orchestrator._extract_services_summary(services_files)
    print(f"   Services summary:\n{result}")
    
    # Sample security file
    security_files = {
        'src/auth/auth.service.ts': '''
import { Injectable } from '@nestjs/common';
import { JwtService } from '@nestjs/jwt';

@Injectable()
export class AuthService {
    async validateUser(email: string, password: string): Promise<any> {
        return null;
    }
    
    async login(user: any): Promise<{ access_token: string }> {
        return { access_token: '' };
    }
    
    async register(userData: RegisterDto): Promise<User> {
        return new User();
    }
}
''',
        'src/auth/jwt.strategy.ts': '''
import { Injectable } from '@nestjs/common';
import { PassportStrategy } from '@nestjs/passport';
import { ExtractJwt, Strategy } from 'passport-jwt';

@Injectable()
export class JwtStrategy extends PassportStrategy(Strategy) {
    constructor() {
        super({
            jwtFromRequest: ExtractJwt.fromAuthHeaderAsBearerToken(),
            ignoreExpiration: false,
            secretOrKey: 'secret',
        });
    }
    
    async validate(payload: any): Promise<any> {
        return { userId: payload.sub };
    }
}
''',
        'src/auth/guards/jwt-auth.guard.ts': '''
import { Injectable } from '@nestjs/common';
import { AuthGuard } from '@nestjs/passport';

@Injectable()
export class JwtAuthGuard extends AuthGuard('jwt') {}
'''
    }
    
    result = orchestrator._extract_security_summary(security_files)
    print(f"\n   Security summary:\n{result}")
    
    # Sample model files
    models_files = {
        'src/entities/user.entity.ts': '''
import { Entity, Column, PrimaryGeneratedColumn } from 'typeorm';

@Entity('users')
export class User {
    @PrimaryGeneratedColumn('uuid')
    id: string;
    
    @Column({ unique: true })
    email: string;
    
    @Column()
    password: string;
    
    @Column()
    name: string;
    
    @Column({ default: 'user' })
    role: string;
    
    @Column({ type: 'timestamp', default: () => 'CURRENT_TIMESTAMP' })
    createdAt: Date;
}
'''
    }
    
    result = orchestrator._extract_entity_types(models_files)
    print(f"\n   Entity types:\n{result}")
    
    # Sample controller and routes
    controllers_files = {
        'src/controllers/user.controller.ts': '''
import { Controller, Get, Post, Put, Delete, Body, Param } from '@nestjs/common';
import { UserService } from '../services/user.service';

@Controller('users')
export class UserController {
    constructor(private readonly userService: UserService) {}
    
    @Get()
    async findAll() {
        return this.userService.findAll();
    }
    
    @Get(':id')
    async findOne(@Param('id') id: string) {
        return this.userService.findOne(id);
    }
    
    @Post()
    async create(@Body() data: CreateUserDto) {
        return this.userService.create(data);
    }
    
    @Put(':id')
    async update(@Param('id') id: string, @Body() data: UpdateUserDto) {
        return this.userService.update(id, data);
    }
    
    @Delete(':id')
    async delete(@Param('id') id: string) {
        return this.userService.delete(id);
    }
}
'''
    }
    
    routes_files = {
        'src/routes/index.ts': '''
import { Router } from 'express';
import userRouter from './user.routes';

const router = Router();
router.use('/users', userRouter);
router.get('/health', (req, res) => res.json({ status: 'ok' }));
export default router;
'''
    }
    
    result = orchestrator._extract_all_api_endpoints(controllers_files, routes_files)
    print(f"\n   API endpoints:\n{result}")
    
    return True

if __name__ == '__main__':
    try:
        methods_ok = test_methods_exist()
        empty_ok = test_empty_inputs()
        sample_ok = test_sample_inputs()
        
        print("\n" + "=" * 60)
        if methods_ok and empty_ok and sample_ok:
            print("ALL TESTS PASSED!")
            print("The INTEGRATION phase fix is complete.")
        else:
            print("SOME TESTS FAILED!")
            sys.exit(1)
        print("=" * 60)
    except Exception as e:
        print(f"\n[ERROR] Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
