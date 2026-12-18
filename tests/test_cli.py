from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from agentrecall.cli import app
from agentrecall.layout import Layout

runner = CliRunner()


def test_status_and_skills_dry_run(home: Path, layout: Layout) -> None:
    layout.agents_skills.mkdir(parents=True)
    skill = layout.agents_skills / "demo"
    skill.mkdir()
    (skill / "SKILL.md").write_text("# demo\n", encoding="utf-8")

    status = runner.invoke(app, ["status"])
    assert status.exit_code == 0
    assert "canonical:" in status.stdout
    assert "claude" in status.stdout
    assert "0/1 linked" in status.stdout
    assert "1 native" in status.stdout
    assert "1/1 native" not in status.stdout
    assert "demo" not in status.stdout
    assert "instructions show" in status.stdout

    verbose_status = runner.invoke(app, ["status", "--verbose"])
    assert verbose_status.exit_code == 0
    assert "demo" in verbose_status.stdout

    dry = runner.invoke(app, ["skills"])
    assert dry.exit_code == 0
    assert "dry-run" in dry.stdout

    applied = runner.invoke(app, ["skills", "--apply"])
    assert applied.exit_code == 0
    dest = home / ".claude" / "skills" / "demo"
    assert dest.is_symlink()


def test_instruction_subcommands_keep_creation_and_linking_separate(
    home: Path, layout: Layout
) -> None:
    initialized = runner.invoke(app, ["instructions", "init", "--apply"])
    assert initialized.exit_code == 0
    assert layout.agents_instructions.is_file()
    assert not (home / ".codex" / "AGENTS.md").exists()

    linked = runner.invoke(
        app,
        ["instructions", "link", "--agent", "codex", "--apply"],
    )
    assert linked.exit_code == 0
    assert (home / ".codex" / "AGENTS.md").is_symlink()
    assert not (home / ".claude" / "CLAUDE.md").exists()

    shown = runner.invoke(app, ["instructions", "show"])
    assert shown.exit_code == 0
    assert "# Global agent instructions" in shown.stdout

    unused_format = runner.invoke(app, ["instructions", "show", "--format", "cursor"])
    assert unused_format.exit_code == 2


def test_legacy_instructions_command_still_combines_actions(home: Path, layout: Layout) -> None:
    result = runner.invoke(app, ["instructions", "--apply"])

    assert result.exit_code == 0
    assert layout.agents_instructions.is_file()
    assert (home / ".claude" / "CLAUDE.md").is_symlink()
    assert (home / ".codex" / "AGENTS.md").is_symlink()


def test_status_lists_pi_with_native_skills(home: Path, layout: Layout) -> None:
    skill = layout.agents_skills / "demo"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("# demo\n", encoding="utf-8")
    (home / ".pi" / "agent").mkdir(parents=True)

    status = runner.invoke(app, ["status"])

    assert status.exit_code == 0
    pi_line = next(line for line in status.stdout.splitlines() if line.strip().startswith("pi "))
    assert "installed=yes" in pi_line
    assert "skills=1 native" in pi_line
    assert "instructions=missing" in pi_line


def test_instructions_link_skips_pi_without_pi_home(home: Path, layout: Layout) -> None:
    result = runner.invoke(app, ["instructions", "--apply"])

    assert result.exit_code == 0
    assert (home / ".codex" / "AGENTS.md").is_symlink()
    assert not (home / ".pi").exists()
    assert "agent not installed" in result.stdout
    assert "agentrecall instructions link --agent pi --apply" in result.stdout

    linked = runner.invoke(app, ["instructions", "link", "--apply"])
    assert linked.exit_code == 0
    assert not (home / ".pi").exists()
    assert "agent not installed" in linked.stdout


def test_instructions_link_agent_pi(home: Path, layout: Layout) -> None:
    runner.invoke(app, ["instructions", "init", "--apply"])

    linked = runner.invoke(app, ["instructions", "link", "--agent", "pi", "--apply"])

    assert linked.exit_code == 0
    dest = home / ".pi" / "agent" / "AGENTS.md"
    assert dest.is_symlink()
    assert dest.resolve() == layout.agents_instructions.resolve()
    assert not (home / ".codex" / "AGENTS.md").exists()


def test_agent_home_file_reports_conflict_and_not_installed(home: Path, layout: Layout) -> None:
    (home / ".codex").write_text("not a dir\n", encoding="utf-8")

    result = runner.invoke(app, ["instructions", "--apply"])

    assert result.exit_code == 1
    assert result.exception is None or isinstance(result.exception, SystemExit)
    assert "is not a directory" in result.stdout
    assert (home / ".claude" / "CLAUDE.md").is_symlink()

    status = runner.invoke(app, ["status"])
    codex_line = next(line for line in status.stdout.splitlines() if "codex " in line)
    assert "installed=no" in codex_line


def test_status_skills_and_instructions_for_gemini_and_antigravity(
    home: Path, layout: Layout
) -> None:
    skill = layout.agents_skills / "demo"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("# demo\n", encoding="utf-8")
    (home / ".gemini" / "config").mkdir(parents=True)

    status = runner.invoke(app, ["status", "--verbose"])
    assert status.exit_code == 0
    gemini_line = next(
        line for line in status.stdout.splitlines() if line.strip().startswith("gemini ")
    )
    agy_line = next(
        line for line in status.stdout.splitlines() if line.strip().startswith("antigravity ")
    )
    assert "installed=yes" in gemini_line
    assert "skills=1 native" in gemini_line
    assert "installed=yes" in agy_line
    assert "skills=0/1 linked" in agy_line
    assert "antigravity=missing" in status.stdout

    linked_skills = runner.invoke(app, ["skills", "--agent", "antigravity", "--apply"])
    assert linked_skills.exit_code == 0
    assert (home / ".gemini" / "config" / "skills" / "demo").is_symlink()

    linked_gemini = runner.invoke(app, ["instructions", "--apply"])
    assert linked_gemini.exit_code == 0
    assert (home / ".gemini" / "GEMINI.md").is_symlink()
    assert (home / ".gemini" / "config" / "AGENTS.md").is_symlink()
