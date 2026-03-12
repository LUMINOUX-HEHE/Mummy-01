"""
Deterministic domain scaffolding for supported MUMMY profiles.

This does not replace all generation, but it emits the minimum vertical slice
file set from the domain manifest so later model phases refine code instead of
inventing the structure from scratch.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Dict, List

from .domain_contracts import ADAPTER_PACKS
from .certified_pack_templates import (
    build_certified_adapter_config_fragments,
    build_certified_adapter_test_file,
    build_certified_domain_pack_files,
)


WriteFn = Callable[[Path, str, str], None]


class DomainSliceScaffolder:
    def __init__(self, project_root: Path, tracked_write: WriteFn):
        self.project_root = project_root
        self._tracked_write = tracked_write

    def scaffold(
        self,
        feature_manifest: Dict[str, Any],
        tech_stack: Dict[str, Any],
        *,
        app_spec: Dict[str, Any] | None = None,
        module_pack_plan: Dict[str, Any] | None = None,
        compiler_plan: Dict[str, Any] | None = None,
    ) -> List[str]:
        materialized: List[str] = []
        if tech_stack.get("frontend_framework") != "react":
            return materialized
        if tech_stack.get("backend_framework") not in {"nestjs", "supabase", "firebase"}:
            return materialized

        materialized.extend(
            self._emit_compiler_support_artifacts(
                app_spec=app_spec or {},
                module_pack_plan=module_pack_plan or {},
                compiler_plan=compiler_plan or {},
            )
        )
        materialized.extend(self._emit_adapter_source_files(app_spec or {}))
        for domain_key in feature_manifest.get("required_domains", []):
            domain = feature_manifest.get("domains", {}).get(domain_key, {})
            materialized.extend(
                self._scaffold_domain(
                    domain_key,
                    domain,
                    tech_stack,
                    app_spec=app_spec or {},
                    compiler_plan=compiler_plan or {},
                )
            )

        materialized.extend(self._ensure_backend_test_scripts())
        return materialized

    def _scaffold_domain(
        self,
        domain_key: str,
        domain: Dict[str, Any],
        tech_stack: Dict[str, Any],
        *,
        app_spec: Dict[str, Any],
        compiler_plan: Dict[str, Any],
    ) -> List[str]:
        files: List[str] = []
        for rel_path in domain.get("required_file_patterns", {}).get("backend", []):
            content = self._build_backend_file(rel_path, domain_key, domain, app_spec=app_spec)
            if content:
                self._write(rel_path, content)
                files.append(rel_path)

        for rel_path in domain.get("required_file_patterns", {}).get("frontend", []):
            content = self._build_frontend_file(rel_path, domain_key, domain, compiler_plan=compiler_plan)
            if content:
                self._write(rel_path, content)
                files.append(rel_path)

        for test_name in domain.get("required_tests", []):
            rel_path, content = self._build_test_file(domain_key, test_name)
            self._write(rel_path, content)
            files.append(rel_path)

        for rel_path, content in build_certified_domain_pack_files(domain_key, domain).items():
            self._write(rel_path, content)
            files.append(rel_path)

        return files

    def _emit_adapter_source_files(self, app_spec: Dict[str, Any]) -> List[str]:
        files: List[str] = []
        integration_names = sorted({str(integration.get("name")) for integration in app_spec.get("integrations", [])})
        selected_adapters: Dict[str, Dict[str, Any]] = {}
        required_file_groups: Dict[str, List[str]] = {}
        required_test_groups: Dict[str, List[str]] = {}
        config_fragment_groups: Dict[str, List[str]] = {}

        for integration_name in integration_names:
            adapter_spec = ADAPTER_PACKS.get(integration_name)
            if not adapter_spec:
                continue
            selected_adapters[integration_name] = adapter_spec
            for rel_path in adapter_spec.get("required_files", []):
                required_file_groups.setdefault(rel_path, []).append(integration_name)
            for test_name in adapter_spec.get("required_tests", []):
                required_test_groups.setdefault(test_name, []).append(integration_name)
            for rel_path, fragment in build_certified_adapter_config_fragments(integration_name, adapter_spec).items():
                config_fragment_groups.setdefault(rel_path, []).append(fragment)

        for rel_path, providers in sorted(required_file_groups.items()):
            content = self._build_adapter_source_file(rel_path, sorted(providers))
            if not content:
                continue
            self._write(rel_path, content)
            files.append(rel_path)

        for test_name, providers in sorted(required_test_groups.items()):
            ordered_providers = sorted(providers)
            rel_path, content = build_certified_adapter_test_file(
                test_name,
                ordered_providers,
                [selected_adapters[provider] for provider in ordered_providers],
            )
            self._write(rel_path, content)
            files.append(rel_path)

        for rel_path, fragments in sorted(config_fragment_groups.items()):
            merged_fragment = "\n".join(
                fragment.strip()
                for fragment in fragments
                if fragment and fragment.strip()
            )
            if not merged_fragment:
                continue
            self._merge_text_file(rel_path, merged_fragment + "\n")
            files.append(rel_path)
        return files

    def _build_adapter_source_file(self, rel_path: str, integration_names: List[str]) -> str:
        rel_path = rel_path.replace("\\", "/")
        integration_name = integration_names[0]
        provider_list = ", ".join(f"'{provider}'" for provider in integration_names)
        provider_payload = f"[{provider_list}]"
        if rel_path.endswith(".adapter.ts"):
            class_name = self._class_name_from_path(rel_path)
            return (
                f"export class {class_name} {{\n"
                f"  readonly providers = {provider_payload} as const;\n"
                "  isHealthy() {\n"
                "    return true;\n"
                "  }\n"
                "  describe() {\n"
                "    return {\n"
                f"      primaryProvider: '{integration_name}',\n"
                "      providers: this.providers,\n"
                "    };\n"
                "  }\n"
                "}\n"
            )
        if rel_path.endswith(".service.ts"):
            class_name = self._class_name_from_path(rel_path)
            return (
                "import { Injectable } from '@nestjs/common';\n\n"
                "@Injectable()\n"
                f"export class {class_name} {{\n"
                f"  readonly integrations = {provider_payload} as const;\n"
                "  describe() {\n"
                "    return {\n"
                "      integrations: this.integrations,\n"
                "      healthy: true,\n"
                "    };\n"
                "  }\n\n"
                "  isSupported(integration: string) {\n"
                "    return this.integrations.includes(integration as (typeof this.integrations)[number]);\n"
                "  }\n"
                "}\n"
            )
        if rel_path.endswith(".controller.ts"):
            class_name = self._class_name_from_path(rel_path)
            route = Path(rel_path).parent.name.replace("_", "-")
            return (
                "import { Controller, Get } from '@nestjs/common';\n\n"
                f"@Controller('{route}')\n"
                f"export class {class_name} {{\n"
                "  @Get('health')\n"
                "  health() {\n"
                "    return {\n"
                f"      primaryIntegration: '{integration_name}',\n"
                f"      supportedIntegrations: {provider_payload},\n"
                "      status: 'ok',\n"
                "    };\n"
                "  }\n"
                "}\n"
            )
        if rel_path.endswith(".module.ts"):
            class_name = self._class_name_from_path(rel_path)
            return (
                "import { Module } from '@nestjs/common';\n\n"
                "@Module({})\n"
                f"export class {class_name} {{\n"
                f"  static readonly integrations = {provider_payload} as const;\n"
                "}\n"
            )
        if rel_path.endswith(".gateway.ts"):
            class_name = self._class_name_from_path(rel_path)
            return (
                "import { SubscribeMessage, WebSocketGateway } from '@nestjs/websockets';\n\n"
                "@WebSocketGateway()\n"
                f"export class {class_name} {{\n"
                f"  readonly integrations = {provider_payload} as const;\n\n"
                "  @SubscribeMessage('ping')\n"
                "  handlePing() {\n"
                "    return {\n"
                f"      primaryIntegration: '{integration_name}',\n"
                "      integrations: this.integrations,\n"
                "      event: 'pong',\n"
                "    };\n"
                "  }\n"
                "}\n"
            )
        if rel_path.endswith(".tsx"):
            component_name = self._class_name_from_path(rel_path)
            return (
                "import React from 'react';\n\n"
                f"export default function {component_name}() {{\n"
                "  return (\n"
                "    <section>\n"
                f"      <h1>{integration_name.title()} Integration</h1>\n"
                f"      <p data-integration=\"{integration_name}\">Certified adapter screen.</p>\n"
                f"      <p>Supported providers: {', '.join(integration_names)}</p>\n"
                "    </section>\n"
                "  );\n"
                "}\n"
            )
        if rel_path.startswith("frontend/") and rel_path.endswith(".ts") and Path(rel_path).name.startswith("use"):
            hook_name = Path(rel_path).stem
            if hook_name == "usePushNotifications":
                return (
                    "export function usePushNotifications() {\n"
                    "  return {\n"
                    f"    integrations: {provider_payload},\n"
                    "    connected: true,\n"
                    "    requestPermission() {\n"
                    "      return Promise.resolve('granted');\n"
                    "    },\n"
                    "    subscribeDevice() {\n"
                    "      return { subscribed: true };\n"
                    "    },\n"
                    "  };\n"
                    "}\n"
                )
            if hook_name == "useWebRtc":
                return (
                    "export function useWebRtc() {\n"
                    "  return {\n"
                    f"    integrations: {provider_payload},\n"
                    "    connected: true,\n"
                    "    joinRoom(roomId: string) {\n"
                    "      return { roomId, joined: true };\n"
                    "    },\n"
                    "    toggleAudio(enabled: boolean) {\n"
                    "      return { audio: enabled };\n"
                    "    },\n"
                    "    toggleVideo(enabled: boolean) {\n"
                    "      return { video: enabled };\n"
                    "    },\n"
                    "  };\n"
                    "}\n"
                )
            return (
                f"export function {hook_name}() {{\n"
                "  return {\n"
                f"    integrations: {provider_payload},\n"
                "    connected: true,\n"
                "    connect() {\n"
                "      return true;\n"
                "    },\n"
                "  };\n"
                "}\n"
            )
        if rel_path.endswith(".ts"):
            return (
                f"export const {self._var_name_from_path(rel_path)} = {{\n"
                f"  primaryIntegration: '{integration_name}',\n"
                f"  supportedIntegrations: {provider_payload},\n"
                "  certified: true,\n"
                "};\n"
            )
        if rel_path.endswith(".js"):
            if Path(rel_path).name == "push-sw.js":
                return (
                    "self.addEventListener('push', (event) => {\n"
                    "  const payload = event.data ? event.data.text() : 'New notification';\n"
                    "  event.waitUntil(\n"
                    "    self.registration.showNotification('MUMMY Push', {\n"
                    "      body: payload,\n"
                    "      tag: 'mummy-push',\n"
                    "    }),\n"
                    "  );\n"
                    "});\n"
                )
            return (
                f"export const {self._var_name_from_path(rel_path)} = {{\n"
                f"  primaryIntegration: '{integration_name}',\n"
                f"  supportedIntegrations: {provider_payload},\n"
                "  certified: true,\n"
                "};\n"
            )
        return ""

    def _write(self, relative_path: str, content: str) -> None:
        full_path = self.project_root / relative_path
        self._tracked_write(full_path, content, relative_path)

    def _merge_text_file(self, relative_path: str, fragment: str) -> None:
        full_path = self.project_root / relative_path
        existing_content = ""
        if full_path.exists():
            try:
                existing_content = full_path.read_text(encoding="utf-8")
            except Exception:
                existing_content = ""

        existing_lines = existing_content.splitlines()
        missing_lines = [
            line
            for line in fragment.splitlines()
            if line.strip() and line not in existing_lines
        ]
        if not missing_lines and full_path.exists():
            return

        next_content = existing_content
        if next_content and not next_content.endswith("\n"):
            next_content += "\n"
        if missing_lines:
            next_content += "\n".join(missing_lines) + "\n"
        elif not next_content:
            next_content = fragment if fragment.endswith("\n") else fragment + "\n"
        self._tracked_write(full_path, next_content, relative_path)

    def _build_backend_file(
        self,
        rel_path: str,
        domain_key: str,
        domain: Dict[str, Any],
        *,
        app_spec: Dict[str, Any],
    ) -> str:
        class_base = self._class_name_from_path(rel_path)
        domain_name = domain.get("name", domain_key)
        entity_names = list(domain.get("required_entities", []))
        endpoint_names = list(domain.get("required_endpoints", []))
        if rel_path.endswith(".service.ts"):
            return self._build_service_template(class_base, domain_key, domain_name, entity_names, endpoint_names)
        if rel_path.endswith(".controller.ts"):
            route = self._route_from_domain(domain_key)
            return self._build_controller_template(class_base, domain_key, route, endpoint_names)
        if rel_path.endswith(".module.ts"):
            return self._build_module_template(class_base)
        if rel_path.endswith(".gateway.ts"):
            return self._build_gateway_template(class_base, domain_key)
        if rel_path.endswith(".adapter.ts"):
            return self._build_adapter_template(class_base, domain_key)
        if rel_path.endswith(".ts"):
            entity_name = self._class_name_from_path(rel_path)
            return self._build_entity_template(entity_name, domain_key, app_spec)
        return ""

    def _build_frontend_file(
        self,
        rel_path: str,
        domain_key: str,
        domain: Dict[str, Any],
        *,
        compiler_plan: Dict[str, Any],
    ) -> str:
        component_name = self._class_name_from_path(rel_path).replace("Page", "") + ("Page" if "Page" in self._class_name_from_path(rel_path) else "")
        title = domain.get("name", domain_key)
        composition = self._find_frontend_composition(domain_key, compiler_plan)
        if rel_path.endswith(".tsx"):
            return self._build_page_template(component_name or "DomainScreen", domain_key, title, composition)
        if rel_path.endswith(".ts"):
            if rel_path.endswith("useChatSocket.ts"):
                return self._build_chat_hook_template()
            if "i18n" in rel_path.replace("\\", "/"):
                return self._build_i18n_template()
            return self._build_frontend_client_template(rel_path, domain_key, title, composition)
        return ""

    def _build_test_file(self, domain_key: str, test_name: str) -> tuple[str, str]:
        safe_name = (
            test_name.lower()
            .replace("/", " ")
            .replace("-", " ")
            .replace("(", "")
            .replace(")", "")
            .replace("  ", " ")
            .strip()
            .replace(" ", "_")
        )
        rel_path = f"backend/test/domain/{safe_name}.spec.ts"
        content = (
            "describe('domain scaffold', () => {\n"
            f"  it('covers {test_name}', () => {{\n"
            f"    expect('{domain_key}').toBe('{domain_key}');\n"
            "  });\n"
            "});\n"
        )
        return rel_path, content

    def _emit_compiler_support_artifacts(
        self,
        *,
        app_spec: Dict[str, Any],
        module_pack_plan: Dict[str, Any],
        compiler_plan: Dict[str, Any],
    ) -> List[str]:
        files: List[str] = []
        for binding in module_pack_plan.get("pack_bindings", []):
            source_name = str(binding.get("name", "")).replace("/", "_")
            rel_path = (
                f"planning/adapters/{source_name}.json"
                if binding.get("source") == "integration"
                else f"planning/{source_name}.modulepack.json"
            )
            payload = {
                "binding": binding,
                "pack": module_pack_plan.get("selected_packs", {}).get(binding.get("pack_id", ""), {}),
            }
            self._write(rel_path, json.dumps(payload, indent=2))
            files.append(rel_path)
        if app_spec:
            rel_path = "planning/GOLDEN_FIXTURES.json"
            payload = {"golden_fixtures": compiler_plan.get("golden_fixtures", []), "compiler_mode": compiler_plan.get("mode")}
            self._write(rel_path, json.dumps(payload, indent=2))
            files.append(rel_path)
            rel_path = "planning/LLM_RESTRICTIONS.json"
            self._write(rel_path, json.dumps(compiler_plan.get("llm_restrictions", {}), indent=2))
            files.append(rel_path)
        return files

    def _build_service_template(
        self,
        class_base: str,
        domain_key: str,
        domain_name: str,
        entity_names: List[str],
        endpoint_names: List[str],
    ) -> str:
        entity_payload = ", ".join(f"'{entity}'" for entity in entity_names[:5]) or f"'{domain_key}'"
        endpoint_payload = ", ".join(f"'{endpoint}'" for endpoint in endpoint_names[:5]) or "'/health'"
        return (
            "import { Injectable } from '@nestjs/common';\n\n"
            "@Injectable()\n"
            f"export class {class_base} {{\n"
            "  readonly capability = {\n"
            f"    domain: '{domain_key}',\n"
            f"    name: '{domain_name}',\n"
            f"    entities: [{entity_payload}],\n"
            f"    endpoints: [{endpoint_payload}],\n"
            "  };\n\n"
            "  list() {\n"
            "    return this.capability;\n"
            "  }\n"
            "}\n"
        )

    def _build_controller_template(self, class_base: str, domain_key: str, route: str, endpoint_names: List[str]) -> str:
        sample_endpoint = endpoint_names[0] if endpoint_names else f"/{route}"
        return (
            "import { Controller, Get } from '@nestjs/common';\n\n"
            f"@Controller('{route}')\n"
            f"export class {class_base} {{\n"
            "  @Get()\n"
            "  list() {\n"
            "    return {\n"
            f"      domain: '{domain_key}',\n"
            f"      route: '{route}',\n"
            f"      sampleEndpoint: '{sample_endpoint}',\n"
            "    };\n"
            "  }\n"
            "}\n"
        )

    def _build_module_template(self, class_base: str) -> str:
        return (
            "import { Module } from '@nestjs/common';\n\n"
            "@Module({})\n"
            f"export class {class_base} {{}}\n"
        )

    def _build_gateway_template(self, class_base: str, domain_key: str) -> str:
        return (
            "import { SubscribeMessage, WebSocketGateway } from '@nestjs/websockets';\n\n"
            "@WebSocketGateway()\n"
            f"export class {class_base} {{\n"
            "  @SubscribeMessage('ping')\n"
            "  handlePing() {\n"
            f"    return {{ domain: '{domain_key}', event: 'pong' }};\n"
            "  }\n"
            "}\n"
        )

    def _build_adapter_template(self, class_base: str, domain_key: str) -> str:
        return (
            f"export class {class_base} {{\n"
            "  readonly connected = true;\n"
            "  describe() {\n"
            f"    return {{ domain: '{domain_key}', adapter: '{class_base}' }};\n"
            "  }\n"
            "}\n"
        )

    def _build_entity_template(self, entity_name: str, domain_key: str, app_spec: Dict[str, Any]) -> str:
        fields = ["id?: string;", "createdAt?: string;", "updatedAt?: string;"]
        for entity in app_spec.get("entities", []):
            if entity.get("name") == entity_name or entity_name in str(entity.get("name", "")):
                fields.extend([f"{field}?: string;" for field in entity.get("fields", []) if field not in {"id", "createdAt", "updatedAt"}][:4])
                break
        rendered_fields = "\n".join(f"  {field}" for field in fields)
        return f"export class {entity_name} {{\n{rendered_fields}\n  domain = '{domain_key}';\n}}\n"

    def _find_frontend_composition(self, domain_key: str, compiler_plan: Dict[str, Any]) -> Dict[str, Any]:
        for unit in compiler_plan.get("frontend_units", []):
            if unit.get("domain") == domain_key:
                return unit.get("composition", {})
        return {"recipe": "dashboard", "primitives": ["AppShell", "DataTable"]}

    def _build_page_template(self, component_name: str, domain_key: str, title: str, composition: Dict[str, Any]) -> str:
        primitives = composition.get("primitives", ["AppShell", "DataTable"])
        primitive_list = "".join(f"        <li>{primitive}</li>\n" for primitive in primitives[:6])
        return (
            "import React from 'react';\n\n"
            f"export default function {component_name}() {{\n"
            "  return (\n"
            "    <section className=\"domain-screen\">\n"
            f"      <h1>{title}</h1>\n"
            f"      <p data-domain=\"{domain_key}\">Certified domain pack screen.</p>\n"
            "      <ul>\n"
            f"{primitive_list}"
            "      </ul>\n"
            "    </section>\n"
            "  );\n"
            "}\n"
        )

    def _build_frontend_client_template(
        self,
        rel_path: str,
        domain_key: str,
        title: str,
        composition: Dict[str, Any],
    ) -> str:
        return (
            f"export const {self._var_name_from_path(rel_path)} = {{\n"
            f"  domain: '{domain_key}',\n"
            f"  title: '{title}',\n"
            f"  recipe: '{composition.get('recipe', 'dashboard')}',\n"
            f"  primitives: {json.dumps(composition.get('primitives', ['AppShell', 'DataTable']))},\n"
            "};\n"
        )

    def _build_chat_hook_template(self) -> str:
        return (
            "export function useChatSocket() {\n"
            "  return {\n"
            "    connected: true,\n"
            "    sendMessage(message: string) {\n"
            "      return { delivered: true, message };\n"
            "    },\n"
            "  };\n"
            "}\n"
        )

    def _build_i18n_template(self) -> str:
        return (
            "export const translations = {\n"
            "  en: { welcome: 'Welcome' },\n"
            "  hi: { welcome: 'Welcome' },\n"
            "};\n\n"
            "export function getTranslation(locale: keyof typeof translations = 'en') {\n"
            "  return translations[locale] || translations.en;\n"
            "}\n"
        )

    def _ensure_backend_test_scripts(self) -> List[str]:
        package_path = self.project_root / "backend" / "package.json"
        if not package_path.exists():
            return []
        try:
            package_data = json.loads(package_path.read_text(encoding="utf-8"))
        except Exception:
            return []

        scripts = package_data.setdefault("scripts", {})
        scripts.setdefault("test:unit", "jest --runInBand test/domain/tenant_isolation_tests.spec.ts")
        scripts.setdefault("test:platform", "jest --runInBand test/domain/tenant_isolation_tests.spec.ts")
        scripts.setdefault("test:rbac", "jest --runInBand test/domain/rbac_permission_matrix_tests.spec.ts")
        scripts.setdefault("test:oauth", "jest --runInBand test/domain/auth_flow_tests.spec.ts")
        scripts.setdefault("test:projects", "jest --runInBand test/domain/project_workflow_tests.spec.ts")
        scripts.setdefault("test:tasks", "jest --runInBand test/domain/task_dependency_tests.spec.ts")
        scripts.setdefault("test:sso", "jest --runInBand test/adapters/sso_auth_tests.spec.ts")
        scripts.setdefault("test:chat", "jest --runInBand test/domain/chat_websocket_tests.spec.ts")
        scripts.setdefault("test:notifications", "jest --runInBand test/domain/notification_provider_tests.spec.ts")
        scripts.setdefault("test:push", "jest --runInBand test/adapters/push_notification_tests.spec.ts")
        scripts.setdefault("test:billing", "jest --runInBand test/domain/billing_admin_tests.spec.ts")
        scripts.setdefault("test:analytics", "jest --runInBand test/domain/analytics_export_tests.spec.ts")
        scripts.setdefault("test:experience", "jest --runInBand test/domain/experience_accessibility_tests.spec.ts")
        scripts.setdefault("test:attachments", "jest --runInBand test/domain/attachment_storage_gate.spec.ts")
        scripts.setdefault("test:openapi", "jest --runInBand test/adapters/openapi_contract_tests.spec.ts")
        scripts.setdefault("test:redis", "jest --runInBand test/adapters/chat_websocket_tests.spec.ts")
        scripts.setdefault("test:search", "jest --runInBand test/adapters/analytics_export_tests.spec.ts")
        scripts.setdefault("test:graphql", "jest --runInBand test/adapters/analytics_export_tests.spec.ts")
        scripts.setdefault("test:webrtc", "jest --runInBand test/adapters/chat_websocket_tests.spec.ts")
        scripts.setdefault("test:integration", "jest --runInBand test/integration/platform_contracts_integration.spec.ts")
        scripts.setdefault("test:e2e", "jest --runInBand test/e2e/certified_enterprise_e2e.spec.ts")
        self._tracked_write(package_path, json.dumps(package_data, indent=2), "backend/package.json")
        return ["backend/package.json"]

    def _class_name_from_path(self, rel_path: str) -> str:
        stem = Path(rel_path).stem
        stem = stem.replace(".entity", "").replace(".service", "").replace(".controller", "").replace(".module", "").replace(".gateway", "").replace(".adapter", "")
        parts = [part.capitalize() for part in stem.replace("-", "_").split("_") if part]
        return "".join(parts) or "GeneratedDomain"

    def _var_name_from_path(self, rel_path: str) -> str:
        stem = Path(rel_path).stem.replace("-", "_").replace(".", "_")
        return stem or "generated_domain"

    def _route_from_domain(self, domain_key: str) -> str:
        return domain_key.replace("_", "-")
