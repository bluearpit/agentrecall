"""Human-readable status of canonical files vs agent homes."""

from __future__ import annotations

from pathlib import Path

from agentrecall import __version__
from agentrecall.layout import AgentName, Layout
from agentrecall.linking import dirs_identical, is_linked_to, resolve_link_target
from agentrecall.skills import extra_agent_skills, skill_dirs


def skill_state(canonical: Path, dest: Path) -> str:
    if is_linked_to(dest, canonical):
        return "linked"
    if dest.is_symlink():
        target = resolve_link_target(dest)
        return f"symlink->{target}"
    if dest.is_dir():
        if dirs_identical(canonical, dest):
            return "copy-identical"
        return "copy-stale"
    if dest.exists():
        return "blocked"
    return "missing"


def status_lines(layout: Layout, *, verbose: bool) -> list[str]:
    names = skill_dirs(layout.agents_skills)
    total_skills = len(names)
    claude = layout.agent(AgentName.claude)
    antigravity = layout.agent(AgentName.antigravity)
    show_antigravity = layout.is_installed(antigravity) or antigravity.skills_dir.is_dir()
    lines = [
        f"version:   {__version__}",
        f"canonical: {layout.agents_home}",
        f"  AGENTS.md: {_file_state(layout.agents_instructions)}",
        f"  skills:    {layout.agents_skills} ({total_skills} skills)",
        f"  history:   {layout.history_db} "
        f"({'present' if layout.history_db.exists() else 'missing'})",
        f"  permissions.yaml: {_file_state(layout.permissions_file)}",
        "",
        "agents:",
    ]
    for spec in layout.agents():
        installed = "yes" if layout.is_installed(spec) else "no"
        if spec.reads_agents_skills_natively:
            skills_note = f"{total_skills} native"
        else:
            linked = sum(is_linked_to(spec.skills_dir / skill.name, skill) for skill in names)
            skills_note = f"{linked}/{total_skills} linked"
        if spec.instruction_file is None:
            instructions = "paste with: agentrecall instructions show"
        else:
            instructions = _file_state(spec.instruction_file)
        lines.append(
            f"  {spec.name.value:<12} installed={installed:<3}  skills={skills_note:<14}  "
            f"instructions={instructions}"
        )

    if not verbose:
        return lines

    lines.extend(["", "skills:"])
    if not names:
        lines.append("  (none in ~/.agents/skills)")
    for skill in names:
        dest = claude.skills_dir / skill.name
        parts = [f"agents=yes  claude={skill_state(skill, dest)}"]
        if show_antigravity:
            agy_dest = antigravity.skills_dir / skill.name
            parts.append(f"antigravity={skill_state(skill, agy_dest)}")
        lines.append(f"  {skill.name:<28} {'  '.join(parts)}")
    for extra in extra_agent_skills(layout, AgentName.claude):
        target = resolve_link_target(extra)
        extra_note = f"symlink->{target}" if target is not None else "local"
        lines.append(f"  {extra.name:<28} agents=no   claude={extra_note}")
    if show_antigravity:
        for extra in extra_agent_skills(layout, AgentName.antigravity):
            target = resolve_link_target(extra)
            extra_note = f"symlink->{target}" if target is not None else "local"
            lines.append(f"  {extra.name:<28} agents=no   antigravity={extra_note}")
    return lines


def _file_state(path: Path) -> str:
    if path.is_symlink():
        return f"symlink -> {path.readlink()}"
    if path.is_file():
        return "file"
    if path.exists():
        return "exists"
    return "missing"
