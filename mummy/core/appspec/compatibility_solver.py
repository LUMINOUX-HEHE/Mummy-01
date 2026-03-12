"""Compatibility solver for certified module packs."""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Any, Dict, List


def solve_module_pack_compatibility(
    app_spec: Dict[str, Any],
    module_plan: Dict[str, Any],
) -> Dict[str, Any]:
    """Validate pack compatibility and compute deterministic execution order."""
    profile = str(app_spec.get("project_profile", "solo"))
    selected_packs = module_plan.get("selected_packs", {})
    errors: List[str] = list(module_plan.get("missing_features", []))
    warnings: List[str] = []
    graph: Dict[str, List[str]] = {}
    indegree: Dict[str, int] = {}
    conflict_groups: Dict[str, List[str]] = defaultdict(list)

    for pack_id, pack in selected_packs.items():
        graph.setdefault(pack_id, [])
        indegree.setdefault(pack_id, 0)
        if profile not in pack.get("supported_profiles", []):
            errors.append(f"{pack_id} does not support profile '{profile}'")
        conflict_group = pack.get("conflict_group")
        if conflict_group:
            conflict_groups[str(conflict_group)].append(pack_id)

    for group_name, pack_ids in conflict_groups.items():
        if len(pack_ids) > 1:
            errors.append(f"conflict group '{group_name}' has multiple packs: {', '.join(sorted(pack_ids))}")

    for pack_id, pack in selected_packs.items():
        for dependency in pack.get("dependencies", []):
            if dependency not in selected_packs:
                errors.append(f"{pack_id} missing dependency {dependency}")
                continue
            graph.setdefault(dependency, []).append(pack_id)
            indegree[pack_id] = indegree.get(pack_id, 0) + 1

    queue = deque(sorted(pack_id for pack_id, degree in indegree.items() if degree == 0))
    ordered_packs: List[str] = []
    while queue:
        current = queue.popleft()
        ordered_packs.append(current)
        for follower in sorted(graph.get(current, [])):
            indegree[follower] -= 1
            if indegree[follower] == 0:
                queue.append(follower)

    if len(ordered_packs) != len(selected_packs):
        errors.append("module dependency graph contains a cycle")

    if "adapter.stripe.v1" in selected_packs and "domain.admin_billing.v1" not in selected_packs:
        errors.append("stripe adapter requires admin_billing domain pack")
    if "adapter.webrtc.v1" in selected_packs and "domain.communication_realtime.v1" not in selected_packs:
        errors.append("webrtc adapter requires communication_realtime domain pack")
    if "domain.org_rbac.v1" in selected_packs and "domain.auth_identity.v1" not in selected_packs:
        errors.append("org_rbac requires auth_identity")
    if "domain.analytics_reporting.v1" in selected_packs and "domain.projects_workflows.v1" not in selected_packs:
        errors.append("analytics_reporting requires projects_workflows")

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "ordered_packs": ordered_packs,
        "graph": graph,
        "conflict_groups": {key: sorted(value) for key, value in conflict_groups.items()},
    }
