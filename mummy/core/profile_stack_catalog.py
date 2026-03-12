"""
Project profiles and bounded supported-stack catalog.

The prompt may select features and approved variants, but implementation is
restricted to supported combinations so the workflow behaves like a compiler
instead of an unconstrained stack generator.
"""

from __future__ import annotations

from copy import deepcopy
from enum import Enum
from typing import Any, Dict, List


class ProjectProfile(str, Enum):
    SOLO = "solo"
    STARTUP = "startup"
    ENTERPRISE = "enterprise"


PROFILE_STACK_CATALOG: Dict[str, Dict[str, Any]] = {
    ProjectProfile.SOLO.value: {
        "name": "Solo",
        "description": "Opinionated low-ops stack for individual developers.",
        "defaults": {
            "frontend_framework": "react",
            "css_framework": "tailwind",
            "backend_framework": "supabase",
            "backend_language": "TypeScript",
            "database": "postgres",
            "managed_backend": True,
            "use_typescript": True,
            "cache": None,
            "search": None,
            "billing": None,
        },
        "allowed_frontend_frameworks": ["react"],
        "allowed_backend_frameworks": ["supabase", "firebase"],
        "allowed_storage": ["local"],
        "allowed_api_contracts": ["openapi"],
        "allowed_integrations": ["oauth"],
        "required_integrations": [],
        "required_subsystems": ["openapi"],
    },
    ProjectProfile.STARTUP.value: {
        "name": "Startup",
        "description": "Scalable default stack for product startups.",
        "defaults": {
            "frontend_framework": "react",
            "css_framework": "tailwind",
            "backend_framework": "nestjs",
            "backend_language": "TypeScript",
            "database": "postgres",
            "cache": "redis",
            "billing": "stripe",
            "storage": "local",
            "use_typescript": True,
        },
        "allowed_frontend_frameworks": ["react"],
        "allowed_backend_frameworks": ["nestjs"],
        "allowed_storage": ["local", "s3"],
        "allowed_api_contracts": ["openapi"],
        "allowed_integrations": ["oauth", "stripe", "redis"],
        "required_integrations": ["openapi"],
        "required_subsystems": ["openapi"],
    },
    ProjectProfile.ENTERPRISE.value: {
        "name": "Enterprise",
        "description": "Strict contract-first stack with adapters and compliance gates.",
        "defaults": {
            "frontend_framework": "react",
            "css_framework": "tailwind",
            "backend_framework": "nestjs",
            "backend_language": "TypeScript",
            "database": "postgres",
            "cache": "redis",
            "search": "elasticsearch",
            "storage": "s3",
            "use_typescript": True,
            "openapi": True,
            "graphql": True,
            "sso": True,
        },
        "allowed_frontend_frameworks": ["react"],
        "allowed_backend_frameworks": ["nestjs"],
        "allowed_storage": ["local", "s3", "gcs"],
        "allowed_api_contracts": ["openapi", "graphql"],
        "allowed_integrations": [
            "oauth",
            "stripe",
            "slack",
            "teams",
            "push",
            "s3",
            "gcs",
            "redis",
            "elasticsearch",
            "graphql",
            "webrtc",
        ],
        "required_integrations": ["openapi", "oauth", "redis"],
        "required_subsystems": ["openapi", "graphql", "redis"],
    },
}


UNSUPPORTED_STACK_KEYWORDS: Dict[str, List[str]] = {
    "laravel": ["laravel"],
    "django": ["django"],
    "fastapi": ["fastapi", "fast api"],
    "express": ["express", "expressjs", "express.js"],
    "vue": ["vue", "vuejs", "vue.js", "nuxt"],
    "angular": ["angular", "@angular"],
    "svelte": ["svelte", "sveltekit"],
    "mongodb": ["mongodb", "mongo"],
    "mysql": ["mysql"],
    "kafka": ["kafka"],
}


BACKEND_TRIGGER_KEYWORDS: List[str] = [
    "backend",
    "back-end",
    "back end",
    "full stack",
    "full-stack",
    "fullstack",
    "rest api",
    "restful api",
    "graphql",
    "api server",
    "api backend",
    "server side",
    "server-side",
    "serverside",
    "api",
    "apis",
    "secure api",
    "api integration",
    "nestjs",
    "nest.js",
    "nest js",
    "express",
    "expressjs",
    "express.js",
    "django",
    "flask",
    "fastapi",
    "fast api",
    "spring boot",
    "springboot",
    "spring framework",
    "ruby on rails",
    "rails api",
    "laravel",
    "symfony",
    "postgresql",
    "postgres",
    "mysql",
    "mongodb",
    "prisma orm",
    "sqlite",
    "redis",
    "typeorm",
    "database",
    "databases",
    "data storage",
    "authentication",
    "authorization",
    "auth",
    "login system",
    "user authentication",
    "role-based",
    "role based",
    "jwt",
    "oauth",
    "session management",
    "data processing",
    "data management",
    "crud",
    "create read update delete",
    "user management",
    "user data",
    "user accounts",
    "data security",
    "audit logging",
    "audit log",
    "encryption",
    "secure storage",
    "access control",
    "integrate with",
    "integration with",
    "third-party",
    "external api",
    "external service",
    "machine learning",
    "ml model",
    "ai model",
    "nlp",
    "natural language processing",
    "predictive model",
    "model training",
    "model inference",
    "enterprise",
    "enterprise-grade",
    "scalable",
    "multi-tenant",
    "multi user",
    "workflow",
    "document processing",
    "file upload",
    "file storage",
    "platform",
    "system",
    "service",
    "microservice",
    "web application",
    "web app",
    "application",
]


BACKEND_ONLY_KEYWORDS: List[str] = [
    "backend only",
    "back-end only",
    "api only",
    "server only",
    "just backend",
    "just back-end",
    "only backend",
    "only back-end",
    "no frontend",
    "no front-end",
    "without frontend",
    "without front-end",
]


SUPPORTED_VARIANT_KEYWORDS: Dict[str, Dict[str, List[str]]] = {
    ProjectProfile.SOLO.value: {
        "backend_framework:supabase": ["supabase"],
        "backend_framework:firebase": ["firebase"],
    },
    ProjectProfile.STARTUP.value: {
        "storage:s3": ["s3", "aws s3", "amazon s3"],
        "storage:local": ["local storage"],
        "billing:stripe": ["stripe"],
    },
    ProjectProfile.ENTERPRISE.value: {
        "storage:s3": ["s3", "aws s3", "amazon s3"],
        "storage:gcs": ["gcs", "google cloud storage"],
        "search:elasticsearch": ["elasticsearch", "elastic"],
        "graphql:True": ["graphql"],
        "openapi:True": ["openapi", "swagger"],
        "sso:True": ["sso", "single sign-on", "single sign on"],
        "realtime:webrtc": ["webrtc", "voice", "video", "call"],
    },
}


def detect_project_profile(user_prompt: str) -> str:
    prompt_lower = (user_prompt or "").lower()
    enterprise_signals = [
        "enterprise",
        "multi-tenant",
        "rbac",
        "sso",
        "audit log",
        "system health",
        "billing",
        "elasticsearch",
        "webrtc",
    ]
    startup_signals = [
        "startup",
        "saas",
        "subscription",
        "stripe",
        "analytics",
        "team",
    ]

    if any(signal in prompt_lower for signal in enterprise_signals):
        return ProjectProfile.ENTERPRISE.value
    if any(signal in prompt_lower for signal in startup_signals):
        return ProjectProfile.STARTUP.value
    return ProjectProfile.SOLO.value


def infer_prompt_execution_scope(user_prompt: str) -> Dict[str, Any]:
    prompt_lower = (user_prompt or "").lower()
    matched_backend_keyword = next(
        (keyword for keyword in BACKEND_TRIGGER_KEYWORDS if keyword in prompt_lower),
        None,
    )
    matched_backend_only_keyword = next(
        (keyword for keyword in BACKEND_ONLY_KEYWORDS if keyword in prompt_lower),
        None,
    )
    needs_backend = matched_backend_keyword is not None
    needs_frontend = True
    needs_database = needs_backend

    if matched_backend_only_keyword:
        needs_frontend = False
        needs_backend = True
        needs_database = True

    return {
        "needs_backend": needs_backend,
        "needs_frontend": needs_frontend,
        "needs_database": needs_database,
        "matched_backend_keyword": matched_backend_keyword,
        "matched_backend_only_keyword": matched_backend_only_keyword,
    }


def resolve_profile_stack(
    user_prompt: str,
    profile: str,
    detected_tech_stack: Dict[str, Any],
) -> Dict[str, Any]:
    prompt_lower = (user_prompt or "").lower()
    catalog = deepcopy(PROFILE_STACK_CATALOG.get(profile, PROFILE_STACK_CATALOG[ProjectProfile.SOLO.value]))
    resolved_stack = deepcopy(catalog.get("defaults", {}))
    resolved_stack.update({
        "project_profile": profile,
        "supported_profile": profile,
        "supported_catalog_name": catalog.get("name", profile),
    })

    requested_variants: Dict[str, Any] = {}
    for variant_key, keywords in SUPPORTED_VARIANT_KEYWORDS.get(profile, {}).items():
        if any(keyword in prompt_lower for keyword in keywords):
            field_name, raw_value = variant_key.split(":", 1)
            requested_variants[field_name] = raw_value

    for field_name, raw_value in requested_variants.items():
        if raw_value in {"True", "False"}:
            resolved_stack[field_name] = raw_value == "True"
        else:
            resolved_stack[field_name] = raw_value

    unsupported_requests: List[str] = []
    supported_backend_frameworks = set(catalog.get("allowed_backend_frameworks", []))
    supported_frontend_frameworks = set(catalog.get("allowed_frontend_frameworks", []))

    requested_backend = detected_tech_stack.get("backend_framework") if detected_tech_stack.get("needs_backend", True) else None
    requested_frontend = detected_tech_stack.get("frontend_framework") if detected_tech_stack.get("needs_frontend", True) else None
    if requested_backend and requested_backend not in supported_backend_frameworks and requested_backend not in {"", None}:
        unsupported_requests.append(f"backend framework '{requested_backend}' is not supported for profile '{profile}'")
    if requested_frontend and requested_frontend not in supported_frontend_frameworks and requested_frontend not in {"", None}:
        unsupported_requests.append(f"frontend framework '{requested_frontend}' is not supported for profile '{profile}'")

    for stack_name, keywords in UNSUPPORTED_STACK_KEYWORDS.items():
        if any(keyword in prompt_lower for keyword in keywords):
            if stack_name == "vue" and requested_frontend in supported_frontend_frameworks:
                continue
            unsupported_requests.append(f"requested stack '{stack_name}' is outside the supported catalog")

    requested_storage = resolved_stack.get("storage")
    if requested_storage and requested_storage not in set(catalog.get("allowed_storage", [])):
        unsupported_requests.append(f"storage '{requested_storage}' is not supported for profile '{profile}'")

    if profile == ProjectProfile.ENTERPRISE.value:
        resolved_stack["openapi"] = True
        resolved_stack["sso"] = True if "sso" in prompt_lower or resolved_stack.get("sso") else True
        resolved_stack["graphql"] = "graphql" in prompt_lower or resolved_stack.get("graphql", False)
        resolved_stack["search"] = "elasticsearch" if "elasticsearch" in prompt_lower or resolved_stack.get("search") == "elasticsearch" else None
        resolved_stack["storage"] = "gcs" if "gcs" in prompt_lower else resolved_stack.get("storage", "s3")
    elif profile == ProjectProfile.STARTUP.value:
        resolved_stack["graphql"] = False
        resolved_stack["openapi"] = True
    else:
        resolved_stack["graphql"] = False
        resolved_stack["openapi"] = True

    resolved_stack["allowed_backend_frameworks"] = list(catalog.get("allowed_backend_frameworks", []))
    resolved_stack["allowed_frontend_frameworks"] = list(catalog.get("allowed_frontend_frameworks", []))
    resolved_stack["allowed_storage"] = list(catalog.get("allowed_storage", []))
    resolved_stack["allowed_api_contracts"] = list(catalog.get("allowed_api_contracts", []))
    resolved_stack["allowed_integrations"] = list(catalog.get("allowed_integrations", []))
    resolved_stack["required_integrations"] = list(catalog.get("required_integrations", []))
    resolved_stack["required_subsystems"] = list(catalog.get("required_subsystems", []))

    return {
        "profile": profile,
        "resolved_stack": resolved_stack,
        "requested_variants": requested_variants,
        "unsupported_requests": sorted(set(unsupported_requests)),
    }
