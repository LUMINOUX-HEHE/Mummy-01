from click.testing import CliRunner

from mummy import cli as cli_module


class _DummyTemplateManager:
    def __init__(self, *args, **kwargs):
        pass


class _FakeWorkflowOrchestrator:
    instances = []

    def __init__(self, project_root):
        self.project_root = project_root
        self.orchestrate_calls = []
        _FakeWorkflowOrchestrator.instances.append(self)

    def orchestrate(self, prompt, template_name=None):
        self.orchestrate_calls.append(
            {
                "prompt": prompt,
                "template_name": template_name,
                "frontend_template": getattr(self, "_frontend_template", None),
                "backend_template": getattr(self, "_backend_template", None),
            }
        )
        return {
            "status": "SUCCESS",
            "fix_iterations": 0,
            "state_history": [],
        }


def test_create_uses_repo_aware_workflow_orchestrator(monkeypatch, tmp_path):
    runner = CliRunner()
    _FakeWorkflowOrchestrator.instances.clear()

    monkeypatch.setattr(cli_module, "WorkflowOrchestrator", _FakeWorkflowOrchestrator)
    monkeypatch.setattr(cli_module, "reset_tracker", None)
    monkeypatch.setattr(cli_module, "get_tracker", None)
    monkeypatch.setattr(cli_module, "_add_to_history", lambda *args, **kwargs: None)
    monkeypatch.setattr("mummy.core.template_manager.TemplateManager", _DummyTemplateManager)

    result = runner.invoke(
        cli_module.cli,
        [
            "create",
            "enterprise-pm",
            "--force",
            "-p",
            "generate a frontend website for coffee shop make it look good and best",
            "-o",
            str(tmp_path),
        ],
    )

    assert result.exit_code == 0, result.output
    assert len(_FakeWorkflowOrchestrator.instances) == 1

    orchestrator = _FakeWorkflowOrchestrator.instances[0]
    assert orchestrator.project_root == str(tmp_path / "enterprise-pm")
    assert orchestrator.orchestrate_calls == [
        {
            "prompt": "generate a frontend website for coffee shop make it look good and best",
            "template_name": None,
            "frontend_template": None,
            "backend_template": None,
        }
    ]
