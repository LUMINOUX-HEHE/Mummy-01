"""Tests for tool-based file inspection and patching."""

from pathlib import Path

from mummy.core.tool_handler import ToolHandler


class TestToolHandler:
    """Tests for read/patch tool behavior."""

    def test_read_file_returns_numbered_content(self, temp_project_root):
        target = temp_project_root / "frontend" / "src" / "App.tsx"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("line one\nline two\nline three\n", encoding="utf-8")

        handler = ToolHandler(project_root=temp_project_root)
        result = handler.execute_tool(
            "read_file",
            {"path": "frontend/src/App.tsx", "start_line": 2, "end_line": 3},
        )

        assert result.success is True
        assert "FILE: frontend/src/App.tsx" in result.result
        assert "    2: line two" in result.result
        assert "    3: line three" in result.result
        assert handler.summary.files_read == ["frontend/src/App.tsx"]

    def test_patch_file_updates_existing_file(self, temp_project_root):
        target = temp_project_root / "frontend" / "src" / "App.tsx"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("export const title = 'Old';\n", encoding="utf-8")

        handler = ToolHandler(project_root=temp_project_root)
        result = handler.execute_tool(
            "patch_file",
            {
                "path": "frontend/src/App.tsx",
                "search": "Old",
                "replace": "New",
            },
        )

        assert result.success is True
        assert "replaced 1 occurrence" in result.result
        assert "New" in target.read_text(encoding="utf-8")
        assert handler.summary.files_patched == ["frontend/src/App.tsx"]

    def test_patch_file_reports_missing_search_text(self, temp_project_root):
        target = temp_project_root / "backend" / "src" / "main.ts"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("console.log('hello');\n", encoding="utf-8")

        handler = ToolHandler(project_root=temp_project_root)
        result = handler.execute_tool(
            "patch_file",
            {
                "path": "backend/src/main.ts",
                "search": "missing text",
                "replace": "updated text",
            },
        )

        assert result.success is False
        assert "search text not found" in result.result

    def test_write_file_allows_paths_even_if_legacy_allowlist_is_passed(self, temp_project_root):
        handler = ToolHandler(
            project_root=temp_project_root,
        )

        result = handler.execute_tool(
            "write_file",
            {
                "path": "frontend/src/App.tsx",
                "content": "export function App() { return null; }\n",
            },
        )

        assert result.success is True
        assert (temp_project_root / "frontend" / "src" / "App.tsx").exists()
