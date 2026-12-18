from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from agentrecall.history import load_turns, reindex, search
from agentrecall.history_parsing import parse_antigravity_db
from agentrecall.history_sources import agent_from_source_path, antigravity_db_paths
from agentrecall.layout import AgentName, Layout


def _create_antigravity_db(db_path: Path, project_dir: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE conversation_summaries (
                conversation_id TEXT PRIMARY KEY,
                title TEXT,
                preview TEXT,
                last_modified_time TEXT,
                workspace_uris TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE conversations_fts (
                conversation_id TEXT,
                chunk_index INTEGER,
                last_step_created_at TEXT,
                user_body TEXT,
                agent_body TEXT
            )
            """
        )
        conn.execute(
            "INSERT INTO conversation_summaries VALUES (?, ?, ?, ?, ?)",
            (
                "conv-agy-1",
                "Antigravity History Support",
                "Add Antigravity history",
                "2026-12-18 13:00:00.123456+00:00",
                json.dumps([project_dir.as_uri()]),
            ),
        )
        conn.execute(
            "INSERT INTO conversations_fts VALUES (?, ?, ?, ?, ?)",
            (
                "conv-agy-1",
                0,
                "2026-12-18 13:00:00+00:00",
                "How do we index Antigravity?",
                "Read conversation_summaries.db and conversations_fts.",
            ),
        )
        conn.commit()
    finally:
        conn.close()


def test_antigravity_history_sync_search_and_turns(home: Path, layout: Layout) -> None:
    project_dir = home / "workspace" / "demo"
    project_dir.mkdir(parents=True)
    db_path = home / ".gemini" / "antigravity" / "conversation_summaries.db"
    _create_antigravity_db(db_path, project_dir)

    assert antigravity_db_paths(layout) == [db_path]
    assert agent_from_source_path(Path(f"{db_path}#conv-agy-1")) is AgentName.antigravity

    records = parse_antigravity_db(db_path)
    assert len(records) == 1
    assert records[0].agent == "antigravity"
    assert records[0].project_cwd == str(project_dir)
    assert records[0].title == "Antigravity History Support"
    assert "Read conversation_summaries.db" in records[0].body

    indexed, _ = reindex(layout, cwd=project_dir)
    assert indexed == 1

    hits = search(layout, cwd=project_dir, query="conversation_summaries")
    assert len(hits) == 1
    assert hits[0].session_id == "conv-agy-1"
    assert hits[0].agent == "antigravity"

    turns = load_turns(Path(hits[0].source_path))
    assert [t.role for t in turns] == ["user", "assistant"]
    assert "index Antigravity" in turns[0].text
    assert "conversations_fts" in turns[1].text
