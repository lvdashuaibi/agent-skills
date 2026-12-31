#!/usr/bin/env python3
"""
Universal Cross-Agent PreToolUse / beforeMCPExecution Publish Guard.

Compatible out-of-the-box with:
  1) Antigravity / Gemini CLI (`~/.gemini/config/hooks.json` -> `PreToolUse`)
  2) Claude Code (`~/.claude/settings.json` -> `PreToolUse`)
  3) Cursor (`~/.cursor/hooks.json` -> `beforeMCPExecution`)

Intercepts Notion page publish/replacement calls (`notion-update-page`, `notion-create-pages`).
Physically DENIES the call unless the exact canonical prose SHA-256 of the Markdown payload
has a registered dual-signed manifest in `~/.cache/agent-quality-gate/manifests/<sha256>.json`
confirming BOTH:
  - `deterministic_gate == "PASSED"` (Chapter 10 quantitative, CV blur-text, & GIF motion gates)
  - `critic_gate == "PASSED"` (Host-attested independent blind-critic subagent PASS receipt)
"""
from __future__ import annotations
import json
from pathlib import Path
import sys
from typing import Any

from gate_engine import REGISTRY_DIR, canonical_prose_sha256


GUARDED_NOTION_TOOLS = {"notion-update-page", "notion-create-pages"}


def _detect_host_and_extract_call(payload: dict[str, Any]) -> tuple[str, str, dict[str, Any]]:
    """Return (host_kind, normalized_tool_name, tool_arguments_dict)."""
    # 1. Antigravity format
    if "hookEventName" in payload or "toolCall" in payload:
        tc = payload.get("toolCall") or {}
        tname = str(tc.get("name", ""))
        targs = tc.get("args") or {}
        if tname == "call_mcp_tool":
            inner_tool = str(targs.get("ToolName", ""))
            inner_args = targs.get("Arguments") or {}
            return "antigravity", inner_tool, inner_args if isinstance(inner_args, dict) else {}
        return "antigravity", tname, targs if isinstance(targs, dict) else {}

    # 2. Cursor beforeMCPExecution format
    ev = str(payload.get("hook_event_name", ""))
    if ev == "beforeMCPExecution":
        tname = str(payload.get("tool_name", ""))
        raw_in = payload.get("tool_input") or {}
        if isinstance(raw_in, str):
            try:
                raw_in = json.loads(raw_in)
            except Exception:
                raw_in = {}
        return "cursor", tname, raw_in if isinstance(raw_in, dict) else {}

    # 3. Claude Code PreToolUse format
    tname = str(payload.get("tool_name", ""))
    # Strip mcp__<server>__ prefix if present (e.g. mcp__notion_notion__notion-update-page)
    if tname.startswith("mcp__"):
        parts = tname.split("__", 2)
        if len(parts) == 3:
            tname = parts[2]
    targs = payload.get("tool_input") or {}
    return "claude", tname, targs if isinstance(targs, dict) else {}


def _emit_allow(host: str) -> int:
    if host == "antigravity":
        print(json.dumps({"decision": "allow"}))
    elif host == "cursor":
        print(json.dumps({"permission": "allow"}))
    else:
        print("{}")
    return 0


def _emit_deny(host: str, reason: str) -> int:
    if host == "antigravity":
        print(json.dumps({"decision": "deny", "reason": reason}, ensure_ascii=False))
    elif host == "cursor":
        print(json.dumps({"permission": "deny", "user_message": reason, "agent_message": reason}, ensure_ascii=False))
    else:
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "deny",
                        "permissionDecisionReason": reason,
                    }
                },
                ensure_ascii=False,
            )
        )
    return 0


def _extract_markdown_bodies(tool_name: str, args: dict[str, Any]) -> list[str]:
    bodies: list[str] = []
    if tool_name == "notion-update-page":
        cmd = str(args.get("command", ""))
        if cmd == "replace_content" and isinstance(args.get("new_str"), str):
            bodies.append(args["new_str"])
        elif cmd == "insert_content" and isinstance(args.get("content"), str) and len(args["content"]) >= 2500:
            bodies.append(args["content"])
        elif cmd == "update_content" and isinstance(args.get("content_updates"), list):
            joined = "\n\n".join(str(u.get("new_str", "")) for u in args["content_updates"] if isinstance(u, dict))
            if len(joined) >= 4000:
                bodies.append(joined)
    elif tool_name == "notion-create-pages":
        pages = args.get("pages")
        if isinstance(pages, list):
            for p in pages:
                if isinstance(p, dict) and isinstance(p.get("content"), str) and len(p["content"]) >= 2500:
                    bodies.append(p["content"])
    return bodies


def main() -> int:
    raw = sys.stdin.read().strip()
    if not raw:
        print("{}")
        return 0
    try:
        payload = json.loads(raw)
    except Exception:
        print("{}")
        return 0

    host, tool_name, tool_args = _detect_host_and_extract_call(payload)
    if tool_name not in GUARDED_NOTION_TOOLS:
        return _emit_allow(host)

    bodies = _extract_markdown_bodies(tool_name, tool_args)
    if not bodies:
        return _emit_allow(host)

    for body in bodies:
        canon_sha, img_count = canonical_prose_sha256(body)
        manifest_path = REGISTRY_DIR / f"{canon_sha}.json"
        if not manifest_path.exists():
            return _emit_deny(
                host,
                f"[QUALITY-GATE HARD BLOCK] Refusing `{tool_name}`: no dual-verified manifest found for "
                f"canonical_prose_sha256={canon_sha[:16]}... ({len(body)} chars, {img_count} images). "
                "You MUST first pass (1) `verify_and_pack.py` deterministic + Ch10 benchmark + CV blur-text + GIF motion gates "
                "AND (2) an independent blind-critic subagent (`gate_engine.py prepare-review` -> independent Critic -> "
                "`gate_engine.py record-critic` -> `verify_and_pack.py --critic-receipt ...`).",
            )

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("deterministic_gate") != "PASSED" or manifest.get("critic_gate") != "PASSED":
            return _emit_deny(
                host,
                f"[QUALITY-GATE HARD BLOCK] Manifest {canon_sha[:16]} lacks dual PASS "
                f"(deterministic={manifest.get('deterministic_gate')}, critic={manifest.get('critic_gate')}).",
            )

        expected_imgs = int(manifest.get("image_slot_count", manifest.get("visual_count", 0)))
        if expected_imgs > 0 and img_count != expected_imgs:
            return _emit_deny(
                host,
                f"[QUALITY-GATE HARD BLOCK] Image slot count mismatch: payload has {img_count} images, "
                f"verified manifest requires {expected_imgs}.",
            )

    return _emit_allow(host)


if __name__ == "__main__":
    raise SystemExit(main())
