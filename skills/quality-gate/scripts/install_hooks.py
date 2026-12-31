#!/usr/bin/env python3
"""
Idempotent Cross-Agent Skill & Hook Installer for `agent-skills`.

1. Links all skills (`quality-gate`, `technical-writing`, `motion-explainer`, `coding-standards`)
   into installed agent skill discovery roots:
   - `~/.agents/skills/` (Universal Agent Skills root: Antigravity, Codex, Cursor)
   - `~/.codex/skills/`
   - `~/.claude/skills/`
   - `~/.gemini/config/skills/`
2. Non-destructively registers `pre_publish_hook.py` into all installed host hook configs:
   - Antigravity (`~/.gemini/config/hooks.json` -> `quality-gate-publish-guard.PreToolUse`)
   - Claude Code (`~/.claude/settings.json` -> `hooks.PreToolUse`)
   - Cursor (`~/.cursor/hooks.json` -> `hooks.beforeMCPExecution`)
"""
from __future__ import annotations
import json
from pathlib import Path
import shutil


REPO_ROOT = Path(__file__).resolve().parents[3]
SKILLS_SRC = REPO_ROOT / "skills"
HOOK_SCRIPT = SKILLS_SRC / "quality-gate" / "scripts" / "pre_publish_hook.py"
HOOK_CMD = f"python3 '{HOOK_SCRIPT}'"


def sync_skill_links() -> list[str]:
    synced: list[str] = []
    skill_roots = [
        Path.home() / ".agents" / "skills",
        Path.home() / ".codex" / "skills",
        Path.home() / ".claude" / "skills",
        Path.home() / ".gemini" / "config" / "skills",
    ]
    skill_names = sorted(
        p.name for p in SKILLS_SRC.iterdir()
        if p.is_dir() and (p / "SKILL.md").exists()
    )
    for root in skill_roots:
        root.mkdir(parents=True, exist_ok=True)
        for name in skill_names:
            src = SKILLS_SRC / name
            dest = root / name
            if dest.is_symlink():
                if dest.resolve() == src.resolve():
                    continue
                dest.unlink()
            elif dest.exists():
                # Replace stale copy of our own skill with live repo symlink so updates propagate across all agents
                shutil.rmtree(dest)
            dest.symlink_to(src)
            synced.append(f"{dest} -> {src}")
    return synced


def install_antigravity_hook() -> str:
    cfg_dir = Path.home() / ".gemini" / "config"
    if not cfg_dir.exists():
        return "skipped (~/.gemini/config not present)"
    hooks_file = cfg_dir / "hooks.json"
    data = json.loads(hooks_file.read_text(encoding="utf-8")) if hooks_file.exists() else {}
    data["quality-gate-publish-guard"] = {
        "enabled": True,
        "PreToolUse": [
            {
                "matcher": "call_mcp_tool",
                "hooks": [
                    {
                        "type": "command",
                        "command": HOOK_CMD,
                        "timeout": 10,
                    }
                ],
            }
        ],
    }
    hooks_file.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return f"installed in {hooks_file}"


def install_claude_hook() -> str:
    claude_dir = Path.home() / ".claude"
    if not claude_dir.exists():
        return "skipped (~/.claude not present)"
    settings_file = claude_dir / "settings.json"
    data = json.loads(settings_file.read_text(encoding="utf-8")) if settings_file.exists() else {}
    hooks = data.setdefault("hooks", {})
    pre_list = hooks.setdefault("PreToolUse", [])
    # Remove any old entry pointing to pre_publish_hook.py before inserting fresh one
    pre_list[:] = [
        item for item in pre_list
        if "pre_publish_hook.py" not in json.dumps(item)
    ]
    pre_list.append(
        {
            "matcher": "mcp__.*__notion-(update-page|create-pages)",
            "hooks": [
                {
                    "type": "command",
                    "command": HOOK_CMD,
                    "timeout": 10,
                }
            ],
        }
    )
    settings_file.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return f"installed in {settings_file}"


def install_cursor_hook() -> str:
    cursor_dir = Path.home() / ".cursor"
    if not cursor_dir.exists():
        return "skipped (~/.cursor not present)"
    hooks_file = cursor_dir / "hooks.json"
    data = json.loads(hooks_file.read_text(encoding="utf-8")) if hooks_file.exists() else {"version": 1, "hooks": {}}
    hooks = data.setdefault("hooks", {})
    mcp_list = hooks.setdefault("beforeMCPExecution", [])
    mcp_list[:] = [
        item for item in mcp_list
        if "pre_publish_hook.py" not in json.dumps(item)
    ]
    mcp_list.append({"command": HOOK_CMD})
    hooks_file.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return f"installed in {hooks_file}"


def main() -> int:
    HOOK_SCRIPT.chmod(0o755)
    (SKILLS_SRC / "quality-gate" / "scripts" / "gate_engine.py").chmod(0o755)
    links = sync_skill_links()
    print(f"[SKILLS SYNCED] {len(links)} symlinks updated across ~/.agents, ~/.codex, ~/.claude, ~/.gemini/config")
    print("[HOOK · Antigravity]", install_antigravity_hook())
    print("[HOOK · Claude Code]", install_claude_hook())
    print("[HOOK · Cursor     ]", install_cursor_hook())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
