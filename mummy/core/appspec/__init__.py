"""Compiler-oriented AppSpec subsystem for MUMMY."""

from .schema import build_app_spec, summarize_app_spec
from .appspec_validator import validate_app_spec
from .module_pack_registry import resolve_module_packs
from .compatibility_solver import solve_module_pack_compatibility
from .compiler import compile_app_spec, summarize_compiler_plan
from .certification_pipeline import run_certification_pipeline, summarize_certification_pipeline
from .certification_runtime import (
    build_certification_runtime_plan,
    execute_certification_runtime,
    summarize_certification_runtime,
)

__all__ = [
    "build_app_spec",
    "summarize_app_spec",
    "validate_app_spec",
    "resolve_module_packs",
    "solve_module_pack_compatibility",
    "compile_app_spec",
    "summarize_compiler_plan",
    "run_certification_pipeline",
    "summarize_certification_pipeline",
    "build_certification_runtime_plan",
    "execute_certification_runtime",
    "summarize_certification_runtime",
]
