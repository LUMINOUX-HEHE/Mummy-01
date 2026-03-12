from mummy.workflow.phase_iteration import evaluate_todo_progress


def test_evaluate_todo_progress_handles_create_actions_without_bool_upper(temp_project_root):
    target = temp_project_root / "frontend" / "package.json"
    target.parent.mkdir(parents=True, exist_ok=True)

    todo_items = [
        {
            "file_path": "frontend/package.json",
            "action": "CREATE",
        }
    ]
    before_state = [
        {
            "file_path": "frontend/package.json",
            "exists": False,
            "fingerprint": None,
        }
    ]

    target.write_text('{"name":"demo"}\n', encoding="utf-8")

    validation = evaluate_todo_progress(
        temp_project_root,
        todo_items,
        ["frontend/package.json"],
        before_state,
    )

    assert validation["complete"] is True
    assert validation["remaining_items"] == []
    assert validation["changed_targets"] == ["frontend/package.json"]
