from mummy.core.profile_stack_catalog import ProjectProfile
from mummy.core.template_manager import TemplateManager


def test_template_manager_discovers_enterprise_templates():
    manager = TemplateManager()
    templates = manager.discover_templates()

    assert "react-enterprise-shell" in templates
    assert "react-product-shell" in templates
    assert "nestjs-enterprise-platform" in templates


def test_fullstack_template_recommendation_prefers_enterprise_pair():
    manager = TemplateManager()
    recommendation = manager.get_fullstack_template_recommendation(
        user_prompt=(
            "Build an enterprise project management platform with RBAC, SSO, "
            "GraphQL, Stripe, Elasticsearch, Redis, S3, and audit logs."
        ),
        tech_stack={
            "frontend_framework": "react",
            "backend_framework": "nestjs",
            "css_framework": "tailwind",
            "use_typescript": True,
            "needs_backend": True,
            "needs_database": True,
        },
        project_profile=ProjectProfile.ENTERPRISE.value,
    )

    assert recommendation["frontend_template"] == "react-enterprise-shell"
    assert recommendation["backend_template"] == "nestjs-enterprise-platform"
    assert recommendation["auto_apply_fullstack"] is True


def test_enterprise_template_inheritance_merges_base_and_overlay(temp_project_root):
    manager = TemplateManager()
    result = manager.apply_template("react-enterprise-shell", temp_project_root / "frontend")

    assert (temp_project_root / "frontend" / "package.json").exists()
    assert (temp_project_root / "frontend" / "src" / "platform" / "AppShell.tsx").exists()
    assert "react-enterprise-shell" in result["applied_templates"]
    assert "react-typescript-starter" in result["applied_templates"]


def test_frontend_only_product_prompt_prefers_product_shell_without_backend():
    manager = TemplateManager()
    recommendation = manager.get_fullstack_template_recommendation(
        user_prompt=(
            "Build a frontend-only SaaS dashboard with analytics, kanban, settings, "
            "workspace navigation, and collaboration widgets. No backend needed."
        ),
        tech_stack={
            "frontend_framework": "react",
            "css_framework": "tailwind",
            "use_typescript": True,
            "needs_frontend": True,
            "needs_backend": False,
            "needs_database": False,
        },
        project_profile=ProjectProfile.STARTUP.value,
    )

    assert recommendation["frontend_template"] == "react-product-shell"
    assert recommendation["backend_template"] is None
    assert recommendation["auto_apply_fullstack"] is False
    assert recommendation["auto_apply_frontend_only"] is True


def test_product_shell_inheritance_merges_base_and_overlay(temp_project_root):
    manager = TemplateManager()
    result = manager.apply_template("react-product-shell", temp_project_root / "frontend")

    assert (temp_project_root / "frontend" / "package.json").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "product" / "ProductShell.tsx").exists()
    assert "react-product-shell" in result["applied_templates"]
    assert "react-typescript-starter" in result["applied_templates"]


def test_template_scope_policy_tracks_hashes_and_prunes_safe_files(temp_project_root):
    manager = TemplateManager()
    target_dir = temp_project_root / "frontend"
    result = manager.apply_template("react-enterprise-shell", target_dir)

    assert "src/App.tsx" in result["file_hashes"]

    policy = manager.build_template_scope_policy(
        "react-enterprise-shell",
        "Build a coffee shop landing page with menu, testimonials, and contact form.",
        {"project_profile": ProjectProfile.SOLO.value},
    )
    prune_report = manager.apply_template_scope_policy(target_dir, policy)

    assert any(item["path"] == "src/App.tsx" for item in policy["must_transform"])
    assert "src/platform/routing/ProtectedRoute.tsx" in prune_report["pruned_files"]
    assert not (target_dir / "src" / "platform" / "routing" / "ProtectedRoute.tsx").exists()
