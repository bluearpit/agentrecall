# agentrecall

[![PyPI](https://img.shields.io/pypi/v/agentrecall-cli.svg)](https://pypi.org/project/agentrecall-cli/) [![Python](https://img.shields.io/pypi/pyversions/agentrecall-cli.svg)](https://pypi.org/project/agentrecall-cli/) [![CI](https://github.com/bluearpit/agentrecall/actions/workflows/ci.yml/badge.svg)](https://github.com/bluearpit/agentrecall/actions/workflows/ci.yml) [![Downloads](https://static.pepy.tech/badge/agentrecall-cli)](https://pepy.tech/projects/agentrecall-cli)

Agent Recall turns `~/.agents` into a portable home directory for coding agents. Keep skills, global instructions, a **small permission policy**, and searchable project history in one place, then expose each part through the adapter its agent understands.

The name includes “recall,” but transcript search is only one part of the product. The CLI is `agentrecall` (previously `dotagents`). Cursor, Codex, OpenCode, and Gemini CLI already read `~/.agents`; Claude Code and Antigravity do not, so this CLI links only where a tool cannot see it. Permissions are **translated from a small YAML policy**, not copied from each tool's approval history.

## What syncs

| Thing | Shared? | How |
| --- | --- | --- |
| Skills (`SKILL.md`) | Yes | Canonical `~/.agents/skills/`. Directory symlink into `~/.claude/skills/` and (when `~/.gemini/config` exists or `--agent antigravity`) `~/.gemini/config/skills/`. |
| Global instructions | Yes | Canonical `~/.agents/AGENTS.md`. File symlink (or hardlink) to `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, and (when installed or `--agent`) `~/.pi/agent/AGENTS.md`, `~/.gemini/GEMINI.md`, and `~/.gemini/config/AGENTS.md`. |
| Project instructions | Yes, with a shim | Repo `AGENTS.md` is the source. `agentrecall project` writes `CLAUDE.md` containing `@AGENTS.md` if that file is missing. |
| Chats | Search only | Native transcripts stay put. SQLite FTS index at `~/.agents/history/index.sqlite`. |
| Permissions | Partial | Canonical `permissions.yaml`. Shell/fetch rules for every agent, plus `external_write` extra roots for Claude, Codex, OpenCode, Gemini CLI, and Antigravity CLI. Cursor CLI gets allowlisted commands only. |
| MCP ids, YOLO modes, full OS sandbox profiles | No | Product-specific; not copied. |
| Cursor User Rules | No | They live in the Cursor UI, not a documented file. Paste the same text into **Customize → Rules**. |

## Why not copy?

Copying `~/.agents/skills` into every agent directory is how files go stale. On one machine, `~/.agents/skills/dev-browser` was current while `~/.claude/skills/dev-browser` was months old. `agentrecall` uses live links instead.

Skill **folders** are directory symlinks (POSIX cannot hardlink directories). Instruction **files** try a symlink first, then a hardlink with `--link-mode hardlink` or when a symlink cannot be created on the same volume.

## Install

macOS and Linux. Python 3.11+. `uv` on `PATH`. The PyPI package is [`agentrecall-cli`](https://pypi.org/project/agentrecall-cli/) (`agentrecall` is taken). That install puts the `agentrecall` command on `PATH`.

```bash
uv tool install agentrecall-cli
agentrecall skills --apply
agentrecall permissions init --apply
agentrecall permissions --apply
```

That puts `agentrecall` on `PATH`, links the bundled `search-project-history` skill into `~/.agents/skills` (and into Claude Code), and grants `~/.agents/history` to Claude, Codex, and OpenCode so the search index can update. Cursor, Codex, and OpenCode already read `~/.agents/skills`.

One-off without installing: `uvx --from agentrecall-cli agentrecall status`. From unreleased `main`: `uv tool install git+https://github.com/bluearpit/agentrecall.git`.

Then, in a project, build the index once:

```bash
agentrecall history reindex --cwd .
```

The CLI checks PyPI at most once a day (a failed check also counts) and prints a notice when a newer `agentrecall-cli` exists. The check is remembered in `~/.agents/history/update-check.json`; when that file cannot be written, the check is skipped and no command fails. It does **not** upgrade by itself. `agentrecall upgrade` is dry-run; `agentrecall upgrade --apply` installs that version from PyPI. Agents should ask before applying.

From a checkout:

```bash
uv tool install -e .
```

## Commands

Write commands are **dry-run unless `--apply`**.

```bash
agentrecall status
agentrecall status --verbose    # include every skill and link state
agentrecall upgrade             # dry-run
agentrecall upgrade --apply     # install that version from PyPI
agentrecall skills              # dry-run
agentrecall skills --apply      # link ~/.agents/skills into Claude Code
agentrecall skills --apply adopt
agentrecall instructions init --apply
agentrecall instructions link --apply
agentrecall instructions link --agent codex --apply
agentrecall instructions show # exact text to paste into Cursor or OpenCode
agentrecall instructions --apply # legacy combined init + link flow
agentrecall project --apply     # CLAUDE.md -> @AGENTS.md
agentrecall history reindex --cwd .
agentrecall history search "the decision about X" --cwd .
agentrecall history search "the decision about X" --cwd ~/work/other-app
agentrecall history search "the decision about X" --all
agentrecall history search "the decision about X" --cwd . --sort recent
agentrecall history show ~/.claude/projects/.../sess.jsonl --grep "the decision"
agentrecall history list --cwd .
agentrecall history list --all --agent pi --format json
agentrecall history search "authentication" --all --format json
agentrecall history list --cwd . --since 2026-08-01
agentrecall history worktrees --cwd .
agentrecall history list --cwd . --branch "feature/dat2-622*"
agentrecall history search "field updates" --cwd . --this-worktree
agentrecall history commands --cwd .
agentrecall history commands --cwd . --kind test
agentrecall permissions init --apply
agentrecall permissions                 # dry-run mapping
agentrecall permissions --apply         # user ~/.agents/permissions.yaml -> user agent files
agentrecall permissions init --cwd . --apply
agentrecall permissions --cwd . --apply # project .agents/permissions.yaml -> project files
```

`--link-mode auto|symlink|hardlink` applies to files. Skill folders always symlink.

`instructions init` creates only the canonical file. `instructions link` activates file-based adapters for Claude Code, Codex, Pi, Gemini CLI, and Antigravity, optionally for one `--agent`. Without `--agent`, Pi, Gemini CLI, and Antigravity are skipped if their agent directories do not exist yet. When `~/.agents/AGENTS.md` does not exist, `instructions init` seeds it from the first non-empty file among `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.pi/agent/AGENTS.md`, `~/.gemini/GEMINI.md`, and `~/.gemini/config/AGENTS.md`, and warns if a later one differs. Linking replaces an adapter file that matches the canonical text after normalization. A file that differs is reported as a conflict, left untouched, and makes the command exit non-zero; merge it into `~/.agents/AGENTS.md`, remove it, and link again. `instructions show` prints the exact canonical text to paste into Cursor or OpenCode's UI; there are no target-specific transformations.

## Layout

```
~/.agents/
  AGENTS.md                 # global instructions (source of truth)
  skills/<name>/SKILL.md    # user skills
  permissions.yaml          # portable allow/deny policy
  history/index.sqlite      # search index only; not full transcripts
  history/update-check.json # last PyPI version check; safe to delete
```

The instruction model is one source of truth with generated or manually synchronized adapters:

```text
~/.agents/AGENTS.md              source of truth
├── ~/.claude/CLAUDE.md          symlink or hardlink adapter
├── ~/.codex/AGENTS.md           symlink or hardlink adapter
├── ~/.pi/agent/AGENTS.md        symlink or hardlink adapter
├── ~/.gemini/GEMINI.md          symlink or hardlink adapter
├── ~/.gemini/config/AGENTS.md   symlink or hardlink adapter
├── Cursor User Rules            paste from `instructions show`
└── OpenCode instructions        paste from `instructions show`
```

| Agent | Skills | Global instructions | Transcripts (search) |
| --- | --- | --- | --- |
| Claude Code | `~/.claude/skills` (needs link) | `~/.claude/CLAUDE.md` | `~/.claude/projects/**/*.jsonl` |
| Cursor | reads `~/.agents/skills` | User Rules in the UI | `~/.cursor/projects/**/agent-transcripts/**/*.jsonl` |
| Codex | reads `~/.agents/skills` | `~/.codex/AGENTS.md` | `~/.codex/sessions/**/*.jsonl` |
| Pi | reads `~/.agents/skills` | `~/.pi/agent/AGENTS.md` | `~/.pi/agent/sessions/**/*.jsonl` |
| OpenCode | reads `~/.agents/skills` | — | not indexed |
| Gemini CLI | reads `~/.agents/skills` | `~/.gemini/GEMINI.md` | `~/.gemini/tmp/*/chats/session-*.{jsonl,json}` |
| Antigravity | `~/.gemini/config/skills` (needs link) | `~/.gemini/config/AGENTS.md` | not indexed |

`CLAUDE_CONFIG_DIR`, `CODEX_HOME`, `XDG_CONFIG_HOME`, `PI_CODING_AGENT_DIR`, `PI_CODING_AGENT_SESSION_DIR`, and `GEMINI_CLI_HOME` are honored. Pi session files follow [Pi's documented JSONL format](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/session-format.md). The session header supplies its ID, cwd, and start time; the latest `session_info` entry supplies an optional name. Unnamed sessions use the first user message as the title. Pi bash calls appear in `history commands --agent pi` and `history show`. Pi's native files stay in place.

History is keyed by project directory (and git root when present). Search, list, and commands default to the current project (`--cwd .`). Pass `--cwd /path/to/project` for one other repo, or `--all` for every indexed project. The index uses SQLite WAL mode and a busy timeout. When transcripts have not changed, searches use read-only connections; changed transcripts are parsed before a short write transaction. This allows parallel searches without turning every read into an index write.

`--cwd` identifies the whole repository, not one checkout. A linked git worktree keeps a `.git` file pointing back into the main checkout, and the index follows that pointer (pure pathlib, no git subprocess) to store a shared `repo_root` next to each session's `git_root`. So a query from `~/repos/app` also returns chats that happened in `~/repos/app-feature-x`, and the text output names the checkout and branch (`app-feature-x@feature/x`) instead of a long path. `--this-worktree` narrows back to the current checkout. `--branch` accepts a name or a `*`/`?` glob. Claude Code and Codex write the branch into their transcripts (a session that switched branches is filed under the one it ended on). Cursor and Pi do not, so their chats carry a branch only when they ran inside a linked worktree, read from that worktree's HEAD at index time; a worktree that later switches branches keeps the old label until its transcripts change. `history worktrees --cwd .` prints one row per worktree with its branch, indexed chats per agent, and last activity, including worktrees with no chats yet.

The index is **not** stored in the git repo. Do not commit `~/.agents/history/`. Searching chats is not the same as resuming a Claude session inside Cursor.

### Session catalog JSON

`history list --format json` emits one JSON object with `schema_version: 1` and a `sessions` array. `history search --format json` emits the same session fields in a `matches` array, adding a `snippet` to each match. Empty results are empty arrays. Each session has `agent`, `session_id`, `source_path`, `project_cwd`, `repo_root`, `worktree`, `branch`, `name`, `title`, `started_at`, `updated_at`, and `capabilities` (`searchable`, `resumable`). `repo_root` is the main checkout shared by every worktree, `worktree` is the checkout name plus any subdirectory the chat started in, and `branch` may be `null`. Paths are absolute; timestamps are UTC ISO 8601 strings or `null`; `session_id` and `name` may be `null`. The list is ordered and filtered by `updated_at`, falling back to `started_at`. `resumable` is true for Pi sessions whose file exists and whose native header supplies both a session ID and an absolute project cwd. Other agents' records are searchable but are not advertised as resumable by this catalog. A client can pass a Pi `source_path` to Pi's `--session` option.

```json
{"schema_version":1,"sessions":[{"agent":"pi","session_id":"01a0e3e9-cb4c-74bd-b847-a45e4654a82c","source_path":"/home/me/.pi/agent/sessions/--home-me-project--/session.jsonl","project_cwd":"/home/me/project","repo_root":"/home/me/project","worktree":"project","branch":null,"name":"Auth cache","title":"Auth cache","started_at":"2026-09-27T10:00:00Z","updated_at":"2026-09-27T10:04:00Z","capabilities":{"searchable":true,"resumable":true}}]}
```

The bundled skill `search-project-history` is installed into `~/.agents/skills` on `agentrecall skills --apply`, then linked into Claude Code like any other skill. Agents should run `agentrecall history search "<query>" --cwd .` to triage the current repo (or `--cwd <path>` / `--all` when the question is not about this repo), then `agentrecall history show <source_path> --grep "<term>"` to verify, instead of scraping transcript files themselves.

## Permissions

Write a small policy, not a dump of every command you ever approved:

```yaml
allow_shell:
  - git status
  - git diff
  - agentrecall
deny_shell:
  - git push --force
allow_fetch:
  - github.com
workspace_write: true
external_write:
  - ~/.agents/history
```

`agentrecall permissions --apply` turns that into:

| Agent | File | What is written |
| --- | --- | --- |
| Claude Code | `~/.claude/settings.json` or project `.claude/settings.json` | `Bash(git status:*)`, `WebFetch(domain:github.com)`, optional `Edit`/`Write`, `additionalDirectories`, `sandbox.filesystem.allowWrite` |
| Cursor CLI | `~/.cursor/cli-config.json` | `Shell(git status)`, `Shell(agentrecall)`, `WebFetch(github.com)` (user-global only; no extra-root mapping) |
| Codex | `~/.codex/rules/agentrecall.rules` or project `.codex/rules/agentrecall.rules` | `prefix_rule` allow/forbidden |
| Codex | `~/.codex/config.toml` or project `.codex/config.toml` | `sandbox_workspace_write.writable_roots` for `external_write` |
| OpenCode | `opencode.json` | `permission.bash` / `webfetch` / `edit` / `external_directory` |
| Gemini CLI | `~/.gemini/policies/agentrecall.toml` or `.gemini/policies/agentrecall.toml` | `[[rule]]` for `run_shell_command`, `web_fetch`, `write_file`, and `replace` |
| Gemini CLI | `~/.gemini/settings.json` or `.gemini/settings.json` | `context.includeDirectories` for `external_write` |
| Antigravity CLI | `~/.gemini/antigravity-cli/settings.json` | `permissions.allow` / `permissions.deny` (`command(...)`, `read_url(...)`, `write_file(...)`; user-global only) |

The default policy allowlists `agentrecall` and grants `~/.agents/history` so history search can update the index without a one-off sandbox prompt. Add more paths under `external_write` if you also want `~/.agents/skills` writable.

Existing unrelated allow rules are kept. Previously generated `agentrecall` rules are replaced on the next apply (tracked in `permissions.managed.json`, not for git).

Not translated: MCP ids (`mcp__plugin_...`), one-off heredoc approvals, `bypassPermissions` / run-everything modes, Cursor's sandbox prompt for writes outside the project, or full Seatbelt/Bubblewrap profiles.

See [`examples/permissions.yaml`](examples/permissions.yaml).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, checks, pull requests, and releases.

## Related tools

- [`npx skills`](https://github.com/vercel-labs/skills) — install skills from GitHub into agent directories
- [cc_transcript_viewer](https://github.com/tim-hua-01/cc_transcript_viewer) — GUI for the same local JSONL files

## License

MIT
