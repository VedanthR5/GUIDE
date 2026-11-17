"""Validate the agent, MCP, and GitHub config files so a broken one fails CI.

Checks that every JSON, TOML, and YAML file (and the YAML front matter of rule and command
Markdown files) under .mcp.json, .cursor/, .codex/, .agents/, .claude/, and .github/ parses,
plus a few shape checks per tool. Run with `python scripts/check_configs.py` or `make check-configs`.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import yaml

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib  # type: ignore[no-redef]

ROOT = Path(__file__).resolve().parents[1]
SCAN_DIRS = [".cursor", ".codex", ".agents", ".claude", ".github"]
ANTIGRAVITY_TRIGGERS = {"always_on", "model_decision", "glob", "manual"}


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def front_matter(text: str) -> dict:
    """Parse the YAML block between the leading '---' lines of a Markdown file."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("missing YAML front matter (file must start with ---)")
    try:
        end = next(i for i, line in enumerate(lines[1:], 1) if line.strip() == "---")
    except StopIteration as exc:
        raise ValueError("front matter is not closed with ---") from exc
    data = yaml.safe_load("\n".join(lines[1:end])) or {}
    if not isinstance(data, dict):
        raise ValueError("front matter is not a YAML mapping")
    return data


def check_mcp_servers(data: dict, url_key: str, need_type: bool = False) -> list[str]:
    servers = data.get("mcpServers")
    if not isinstance(servers, dict) or not servers:
        return ["needs a non-empty 'mcpServers' object"]
    errors = []
    for name, cfg in servers.items():
        if not isinstance(cfg, dict):
            errors.append(f"server '{name}' is not an object")
        elif url_key not in cfg and "command" not in cfg:
            errors.append(f"server '{name}' needs '{url_key}' or 'command'")
        elif need_type and url_key in cfg and cfg.get("type") not in {"http", "sse"}:
            errors.append(f"server '{name}' needs \"type\": \"http\" (or \"sse\")")
    return errors


def check_file(path: Path) -> list[str]:
    name = rel(path)
    text = path.read_text(encoding="utf-8")
    suffix = path.suffix
    if suffix == ".json":
        data = json.loads(text)
        if name == ".mcp.json":
            return check_mcp_servers(data, "url", need_type=True)
        if name == ".cursor/mcp.json":
            return check_mcp_servers(data, "url")
        if name == ".agents/mcp_config.json":
            return check_mcp_servers(data, "serverUrl")
        return []
    if suffix == ".toml":
        data = tomllib.loads(text)
        if name == ".codex/config.toml":
            servers = data.get("mcp_servers")
            if not isinstance(servers, dict) or not servers:
                return ["needs at least one [mcp_servers.<name>] table"]
            return [f"[mcp_servers.{k}] needs 'url' or 'command'" for k, v in servers.items()
                    if not isinstance(v, dict) or not ({"url", "command"} & v.keys())]
        return []
    if suffix in {".yml", ".yaml"}:
        data = yaml.safe_load(text)
        if name.startswith(".github/workflows/"):
            # PyYAML reads the bare key `on` as the boolean True.
            if not isinstance(data, dict) or "jobs" not in data or not ({"on", True} & data.keys()):
                return ["workflow needs 'on' and 'jobs'"]
        return []
    if suffix in {".md", ".mdc"}:
        # Only files that must carry front matter: rules, commands, agents, issue templates.
        needs_fm = (
            name.startswith((".cursor/rules/", ".agents/rules/", ".claude/commands/", ".claude/agents/",
                             ".github/ISSUE_TEMPLATE/"))
        )
        if not needs_fm:
            return []
        fm = front_matter(text)
        if name.startswith(".cursor/rules/") and not isinstance(fm.get("alwaysApply"), bool):
            return ["Cursor rule needs 'alwaysApply: true' or 'alwaysApply: false'"]
        if name.startswith(".agents/rules/") and fm.get("trigger") not in ANTIGRAVITY_TRIGGERS:
            return [f"Antigravity rule needs 'trigger:' set to one of {sorted(ANTIGRAVITY_TRIGGERS)}"]
        if name.startswith(".claude/agents/") and not {"name", "description"} <= fm.keys():
            return ["Claude Code subagent needs 'name' and 'description'"]
        return []
    return []


def main() -> int:
    files = []
    for d in SCAN_DIRS:
        files += sorted(p for p in (ROOT / d).rglob("*") if p.is_file())
    checked, failures = 0, []
    for path in files:
        if not path.exists():
            failures.append(f"{rel(path)}: missing")
            continue
        if path.suffix not in {".json", ".toml", ".yml", ".yaml", ".md", ".mdc"}:
            continue
        checked += 1
        try:
            failures += [f"{rel(path)}: {e}" for e in check_file(path)]
        except Exception as exc:  # parse errors from json, tomllib, or yaml
            failures.append(f"{rel(path)}: {type(exc).__name__}: {exc}")
    for line in failures:
        print(f"::error::{line}" if "GITHUB_ACTIONS" in os.environ else f"FAIL {line}")
    print(f"Checked {checked} config files, {len(failures)} problem(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
