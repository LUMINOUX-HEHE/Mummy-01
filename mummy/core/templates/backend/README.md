# NestJS Enterprise Backend Template

A comprehensive, enterprise-grade NestJS backend template with TypeScript, TypeORM, and strict validation.

## 🎯 Template Principles

| Principle | Description |
|-----------|-------------|
| **Deterministic** | Consistent naming conventions, predictable file structure, no hidden magic |
| **Type-Safe** | Full TypeScript strict mode, class-validator DTOs, TypeORM typed entities |
| **Strict Validation** | Request/response validation with class-validator, custom decorators |
| **Clear Separation** | Entities (models) / DTOs (schemas) / Services (logic) / Controllers (routes) |
| **Phase-Friendly** | Incremental build: config → entities → DTOs → services → controllers |
| **LLM-Friendly** | Predictable structure, clear naming, documented patterns |
| **Testable** | Dependency injection, mockable services, isolated unit tests |
| **Scalable** | Modular architecture, repository pattern, async operations |

## 📁 Project Structure

```
src/
├── main.ts                    # Application entry point
├── app.module.ts              # Root module
├── config/                    # Configuration
│   ├── index.ts
│   ├── app.config.ts
│   ├── database.config.ts
│   └── jwt.config.ts
├── common/                    # Shared utilities
│   ├── filters/
│   │   └── http-exception.filter.ts
│   └── interceptors/
│       ├── logging.interceptor.ts
│       └── transform.interceptor.ts
└── modules/                   # Feature modules
    ├── health/
    │   ├── health.module.ts
    │   └── health.controller.ts
    ├── users/
    │   ├── entities/
    │   │   └── user.entity.ts
    │   ├── dto/
    │   │   ├── create-user.dto.ts
    │   │   ├── update-user.dto.ts
    │   │   └── user-response.dto.ts
    │   ├── users.module.ts
    │   ├── users.controller.ts
    │   ├── users.service.ts
    │   └── users.repository.ts
    └── auth/
        ├── dto/
        │   ├── login.dto.ts
        │   ├── register.dto.ts
        │   └── auth-response.dto.ts
        ├── strategies/
        │   ├── jwt.strategy.ts
        │   └── local.strategy.ts
        ├── guards/
        │   ├── jwt-auth.guard.ts
        │   ├── local-auth.guard.ts
        │   └── roles.guard.ts
        ├── decorators/
        │   ├── current-user.decorator.ts
        │   └── roles.decorator.ts
        ├── auth.module.ts
        ├── auth.controller.ts
        └── auth.service.ts
```

## 🚀 Quick Start

### Prerequisites

- Node.js 18+
- PostgreSQL 14+
- npm or yarn

### Installation

```bash
# Install dependencies
npm install

# Copy environment file
cp .env.example .env

# Configure your database in .env
# DB_HOST=localhost
# DB_PORT=5432
# DB_USERNAME=postgres
# DB_PASSWORD=postgres
# DB_DATABASE=nestjs_db

# Run database migrations (if using)
npm run migration:run

# Start development server
npm run start:dev
```

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `NODE_ENV` | Environment | `development` |
| `PORT` | Server port | `3000` |
| `DB_HOST` | Database host | `localhost` |
| `DB_PORT` | Database port | `5432` |
| `DB_USERNAME` | Database username | `postgres` |
| `DB_PASSWORD` | Database password | `postgres` |
| `DB_DATABASE` | Database name | `nestjs_db` |
| `JWT_SECRET` | JWT signing secret | (change in production) |
| `JWT_EXPIRATION` | Token expiration (seconds) | `3600` |

## 📚 API Documentation

Once running, access Swagger documentation at:
- **Local**: http://localhost:3000/api/docs
- **ReDoc**: http://localhost:3000/api/redoc

## 🔐 Authentication

### Register

```bash
POST /api/v1/auth/register
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "Password123!",
  "firstName": "John",
  "lastName": "Doe"
}
```

### Login

```bash
POST /api/v1/auth/login
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "Password123!"
}
```

### Protected Routes

```bash
GET /api/v1/auth/me
Authorization: Bearer <access_token>
```

## 🧪 Testing

```bash
# Unit tests
npm run test

# E2E tests
npm run test:e2e

# Test coverage
npm run test:cov
```

## 📦 Scripts

| Script | Description |
|--------|-------------|
| `npm run start` | Start server |
| `npm run start:dev` | Start in development mode with watch |
| `npm run build` | Build for production |
| `npm run lint` | Run ESLint |
| `npm run test` | Run unit tests |
| `npm run test:e2e` | Run E2E tests |
| `npm run migration:generate` | Generate migration |
| `npm run migration:run` | Run migrations |

## 🏗️ Architecture Patterns

### Repository Pattern

Data access is abstracted through repository classes:

```typescript
// users.repository.ts
@Injectable()
export class UsersRepository extends Repository<User> {
  async findByEmail(email: string): Promise<User | null> {
    return this.findOne({ where: { email } });
  }
}
```

### Service Layer

Business logic is isolated in service classes:

```typescript
// users.service.ts
@Injectable()
export class UsersService {
  async create(dto: CreateUserDto): Promise<UserResponseDto> {
    // Validation, hashing, business logic
  }
}
```

### DTO Validation

Request validation using class-validator:

```typescript
export class CreateUserDto {
  @IsEmail()
  email: string;

  @MinLength(8)
  @Matches(/^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)/)
  password: string;
}
```

### Guards & Decorators

Role-based access control:

```typescript
@UseGuards(JwtAuthGuard, RolesGuard)
@Roles(UserRole.ADMIN)
@Get('admin')
getAdminData() {}
```

## 📝 License

MIT
