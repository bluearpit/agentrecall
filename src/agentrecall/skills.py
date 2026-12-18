"""Discover and link skills from ~/.agents/skills."""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum
from pathlib import Path

from agentrecall.layout import AgentName, Layout
from agentrecall.linking import IGNORE_NAMES, Op, PlanItem, apply_item, plan_directory_symlink

SKILL_LINK_AGENTS = (AgentName.claude, AgentName.antigravity)


class SkillTarget(StrEnum):
    claude = "claude"
    antigravity = "antigravity"


def bundled_skills_dir() -> Path:
    return Path(__file__).resolve().parent / "data" / "skills"


def skill_dirs(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    found: list[Path] = []
    for child in sorted(root.iterdir()):
        if not child.is_dir():
            continue
        if child.name in IGNORE_NAMES:
            continue
        if (child / "SKILL.md").is_file():
            found.append(child)
    return found


def bundled_install_plan(layout: Layout) -> list[PlanItem]:
    items: list[PlanItem] = []
    bundled_root = bundled_skills_dir()
    if not bundled_root.is_dir():
        return items
    for skill in skill_dirs(bundled_root):
        dest = layout.agents_skills / skill.name
        items.append(plan_directory_symlink(skill, dest))
    return items


def agent_skill_link_plan(
    layout: Layout,
    agent: AgentName,
    *,
    skip_missing_home: bool = False,
) -> list[PlanItem]:
    spec = layout.agent(agent)
    if (
        skip_missing_home
        and spec.link_instructions_only_when_installed
        and not layout.is_installed(spec)
    ):
        return [
            PlanItem(
                Op.skip,
                spec.skills_dir,
                layout.agents_skills,
                (
                    f"agent not installed ({spec.home} missing); to link anyway run "
                    f"`agentrecall skills --agent {spec.name.value} --apply`"
                ),
            )
        ]
    items: list[PlanItem] = []
    names = {skill.name for skill in skill_dirs(layout.agents_skills)}
    names.update(skill.name for skill in skill_dirs(bundled_skills_dir()))
    for name in sorted(names):
        src = layout.agents_skills / name
        if not src.is_dir():
            bundled = bundled_skills_dir() / name
            if bundled.is_dir():
                src = bundled
            else:
                continue
        dest = spec.skills_dir / name
        items.append(plan_directory_symlink(src, dest))
    return items


def claude_link_plan(layout: Layout) -> list[PlanItem]:
    return agent_skill_link_plan(layout, AgentName.claude)


def extra_agent_skills(layout: Layout, agent: AgentName) -> list[Path]:
    spec = layout.agent(agent)
    canonical_names = {path.name for path in skill_dirs(layout.agents_skills)}
    canonical_names.update(path.name for path in skill_dirs(bundled_skills_dir()))
    extras: list[Path] = []
    for skill in skill_dirs(spec.skills_dir):
        if skill.name not in canonical_names:
            extras.append(skill)
    return extras


def extra_claude_skills(layout: Layout) -> list[Path]:
    return extra_agent_skills(layout, AgentName.claude)


def adopt_plan(layout: Layout) -> list[PlanItem]:
    items: list[PlanItem] = []
    seen_names: set[str] = set()
    for agent in SKILL_LINK_AGENTS:
        for extra in extra_agent_skills(layout, agent):
            if extra.name in seen_names:
                continue
            seen_names.add(extra.name)
            dest = layout.agents_skills / extra.name
            source = extra.resolve() if extra.is_symlink() else extra
            items.append(plan_directory_symlink(source, dest))
    return items


def sync_skills(
    layout: Layout,
    *,
    dry_run: bool,
    agents: tuple[AgentName, ...] = SKILL_LINK_AGENTS,
    skip_missing_homes: bool = True,
) -> tuple[list[str], int]:
    lines: list[str] = []
    conflicts = 0
    if not agents or len(agents) == len(SKILL_LINK_AGENTS):
        bundled_items = bundled_install_plan(layout)
        lines, conflicts = render_and_apply(bundled_items, dry_run=dry_run)
    for agent in agents:
        plan = agent_skill_link_plan(layout, agent, skip_missing_home=skip_missing_homes)
        more_lines, more_conflicts = render_and_apply(plan, dry_run=dry_run)
        lines.extend(more_lines)
        conflicts += more_conflicts
    return lines, conflicts


def render_and_apply(items: Iterable[PlanItem], *, dry_run: bool) -> tuple[list[str], int]:
    lines: list[str] = []
    conflicts = 0
    for item in items:
        lines.append(apply_item(item, dry_run=dry_run))
        if item.op is Op.conflict:
            conflicts += 1
    return lines, conflicts
