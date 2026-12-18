from __future__ import annotations

from pathlib import Path

import pytest

from agentrecall.layout import AgentName, Layout


def test_default_homes(home: Path, layout: Layout) -> None:
    assert layout.agents_home == home / ".agents"
    assert layout.claude_home == home / ".claude"
    assert layout.codex_home == home / ".codex"
    assert layout.cursor_home == home / ".cursor"
    assert layout.opencode_home == home / ".config" / "opencode"


def test_env_overrides(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    claude = home / "custom-claude"
    codex = home / "custom-codex"
    xdg = home / "xdg"
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(claude))
    monkeypatch.setenv("CODEX_HOME", str(codex))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    layout = Layout.from_environ()
    assert layout.claude_home == claude
    assert layout.codex_home == codex
    assert layout.opencode_home == xdg / "opencode"
    assert layout.agent(AgentName.claude).reads_agents_skills_natively is False
    assert layout.agent(AgentName.cursor).reads_agents_skills_natively is True
    assert layout.agent(AgentName.codex).reads_agents_skills_natively is True
    assert layout.agent(AgentName.opencode).reads_agents_skills_natively is True


def test_pi_reads_agents_skills_and_uses_agent_dir_instructions(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    default = Layout.from_environ().agent(AgentName.pi)
    assert default.reads_agents_skills_natively is True
    assert default.instruction_file == home / ".pi" / "agent" / "AGENTS.md"

    custom = home / "custom-pi"
    monkeypatch.setenv("PI_CODING_AGENT_DIR", str(custom))
    moved = Layout.from_environ().agent(AgentName.pi)
    assert moved.instruction_file == custom / "AGENTS.md"
    assert AgentName.pi in {spec.name for spec in Layout.from_environ().agents()}


def test_gemini_and_antigravity_layout_and_env_override(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    layout = Layout.from_environ()
    gemini = layout.agent(AgentName.gemini)
    assert gemini.home == home / ".gemini"
    assert gemini.reads_agents_skills_natively is True
    assert gemini.instruction_file == home / ".gemini" / "GEMINI.md"

    antigravity = layout.agent(AgentName.antigravity)
    assert antigravity.home == home / ".gemini" / "config"
    assert antigravity.skills_dir == home / ".gemini" / "config" / "skills"
    assert antigravity.reads_agents_skills_natively is False
    assert antigravity.instruction_file == home / ".gemini" / "config" / "AGENTS.md"

    custom_gemini = home / "custom-gemini"
    monkeypatch.setenv("GEMINI_CLI_HOME", str(custom_gemini))
    moved = Layout.from_environ()
    assert moved.agent(AgentName.gemini).home == custom_gemini / ".gemini"
    assert moved.agent(AgentName.antigravity).home == home / ".gemini" / "config"
    names = {spec.name for spec in moved.agents()}
    assert AgentName.gemini in names
    assert AgentName.antigravity in names
