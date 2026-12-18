from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from agentrecall.cli import app
from agentrecall.history import list_commands, list_sessions, reindex, search
from agentrecall.layout import Layout


def _write_jsonl(path: Path, events: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(event) for event in events) + "\n", encoding="utf-8")


def test_gemini_jsonl_sessions_index_search_commands_and_show(
    home: Path, layout: Layout, tmp_path: Path
) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    (first / ".git").mkdir()
    (second / ".git").mkdir()

    first_root = home / ".gemini" / "tmp" / "first-slug"
    first_root.mkdir(parents=True)
    (first_root / ".project_root").write_text(f"{first}\n", encoding="utf-8")
    second_root = home / ".gemini" / "tmp" / "second-slug"
    second_root.mkdir(parents=True)
    (second_root / ".project_root").write_text(f"{second}\n", encoding="utf-8")

    sess_one = first_root / "chats" / "session-2026-10-01-abc.jsonl"
    sess_two = second_root / "chats" / "session-2026-10-02-def.jsonl"

    _write_jsonl(
        sess_one,
        [
            {
                "sessionId": "gem-session-1",
                "projectHash": "hash-1",
                "startTime": "2026-10-01T10:00:00Z",
                "lastUpdated": "2026-10-01T10:00:00Z",
                "kind": "main",
            },
            {
                "id": "m1",
                "timestamp": "2026-10-01T10:01:00Z",
                "type": "user",
                "content": [{"text": "Investigate oauth token refresh"}],
            },
            {
                "id": "m2",
                "timestamp": "2026-10-01T10:02:00Z",
                "type": "model",
                "content": [{"text": "Token refresh fixed"}],
                "toolCalls": [
                    {
                        "name": "run_shell_command",
                        "args": {
                            "command": "pytest tests/test_oauth.py",
                            "description": "Run oauth tests",
                        },
                    }
                ],
            },
            {"$set": {"lastUpdated": "2026-10-01T10:03:00Z"}},
        ],
    )
    _write_jsonl(
        sess_two,
        [
            {
                "sessionId": "gem-session-2",
                "projectHash": "hash-2",
                "startTime": "2026-10-02T10:00:00Z",
                "lastUpdated": "2026-10-02T10:01:00Z",
            },
            {
                "id": "m1",
                "timestamp": "2026-10-02T10:01:00Z",
                "type": "user",
                "content": [{"text": "Check billing webhooks"}],
            },
        ],
    )

    indexed, _skipped = reindex(layout, all_projects=True)
    assert indexed == 2
    assert {
        hit.source_path for hit in list_sessions(layout, all_projects=True, agent="gemini")
    } == {
        str(sess_one),
        str(sess_two),
    }
    assert [hit.source_path for hit in list_sessions(layout, cwd=first, agent="gemini")] == [
        str(sess_one)
    ]
    assert [hit.source_path for hit in search(layout, "oauth", cwd=first, agent="gemini")] == [
        str(sess_one)
    ]
    commands = list_commands(layout, cwd=first, agent="gemini")
    assert [item.command for item in commands] == ["pytest tests/test_oauth.py"]
    assert commands[0].purpose == "Run oauth tests"
    assert commands[0].kind == "test"

    runner = CliRunner()
    listed = runner.invoke(
        app, ["history", "list", "--all", "--agent", "gemini", "--format", "json"]
    )
    assert listed.exit_code == 0, listed.output
    catalog = json.loads(listed.stdout)
    sessions = {entry["source_path"]: entry for entry in catalog["sessions"]}
    assert sessions[str(sess_one)] == {
        "agent": "gemini",
        "session_id": "gem-session-1",
        "source_path": str(sess_one),
        "project_cwd": str(first),
        "repo_root": str(first.resolve()),
        "worktree": "first",
        "branch": None,
        "name": None,
        "title": "Investigate oauth token refresh",
        "started_at": "2026-10-01T10:00:00Z",
        "updated_at": "2026-10-01T10:03:00Z",
        "capabilities": {"searchable": True, "resumable": False},
    }

    shown = runner.invoke(app, ["history", "show", str(sess_one), "--grep", "Token refresh"])
    assert shown.exit_code == 0, shown.output
    assert "assistant\nToken refresh fixed" in shown.stdout


def test_gemini_legacy_json_and_projects_json_fallback(
    home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    custom_root = home / "custom-cli"
    monkeypatch.setenv("GEMINI_CLI_HOME", str(custom_root))
    layout = Layout.from_environ()

    repo = tmp_path / "app"
    (repo / ".git").mkdir(parents=True)
    gemini_dir = custom_root / ".gemini"
    gemini_dir.mkdir(parents=True)
    (gemini_dir / "projects.json").write_text(
        json.dumps({"projects": {str(repo): "app-slug"}}),
        encoding="utf-8",
    )
    legacy = gemini_dir / "tmp" / "app-slug" / "chats" / "session-2026-01-01-old.json"
    legacy.parent.mkdir(parents=True)
    legacy.write_text(
        json.dumps(
            {
                "sessionId": "gem-legacy-1",
                "startTime": "2026-01-01T09:00:00Z",
                "lastUpdated": "2026-01-01T09:05:00Z",
                "messages": [
                    {
                        "id": "u1",
                        "timestamp": "2026-01-01T09:00:00Z",
                        "type": "user",
                        "content": "Migrate legacy json",
                    },
                    {
                        "id": "g1",
                        "timestamp": "2026-01-01T09:02:00Z",
                        "type": "gemini",
                        "content": [{"text": "Migrated cleanly"}],
                        "toolCalls": [
                            {
                                "name": "run_shell_command",
                                "args": {"command": "git status"},
                            }
                        ],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    indexed, _ = reindex(layout, cwd=repo)
    assert indexed == 1
    hits = search(layout, "Migrated", cwd=repo, agent="gemini")
    assert len(hits) == 1
    assert hits[0].title == "Migrate legacy json"
    assert [cmd.command for cmd in list_commands(layout, cwd=repo, agent="gemini")] == [
        "git status"
    ]

    runner = CliRunner()
    shown = runner.invoke(app, ["history", "show", str(legacy)])
    assert shown.exit_code == 0, shown.output
    assert "user\nMigrate legacy json" in shown.stdout
    assert "assistant\nMigrated cleanly" in shown.stdout
    assert "command\ngit status" in shown.stdout
