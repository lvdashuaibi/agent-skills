#!/usr/bin/env python3
"""
Pre-publish hard gate for technical-writing documents & Notion synchronization.

Enforces TWO orthogonal authorities before unlocking Notion publication via `~/.cache/agent-quality-gate/`:
  1) Deterministic + Chapter-10 Golden Benchmark Gate (`lint_doc.py --profile chapter`):
     - Prose depth (>= 42,000 chars total, >= 24,000 chars main body prose outside <toggle>),
       in-situ concrete payload/code walkthroughs (>= 4 in main body), zero-box & anti-pill script checks,
       >= 6/8 geometric primitive families, pixel-level CV box detector, & GIF continuous motion (>= 35% active frames).
  2) Host-Attested Independent Blind-Critic Gate (`--critic-receipt critic_receipt.json`):
     - Verifies `verdict == "PASS"`, `critic_session != writer_session`, `canonical_prose_sha256` match,
       and `visuals_aggregate_sha256` match.

Only when BOTH pass does this script write `verified_upload_manifest.json` AND register the canonical
prose hash in `~/.cache/agent-quality-gate/manifests/` so `pre_publish_hook.py` permits `notion-update-page`.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from lint_doc import lint_markdown, lint_visual_images, lint_visual_scripts

# Import shared cryptographic canonicalizer & registry from sibling `quality-gate` skill
QG_SCRIPTS = Path(__file__).resolve().parents[2] / "quality-gate" / "scripts"
sys.path.insert(0, str(QG_SCRIPTS))
from gate_engine import canonical_prose_sha256, register_verified_manifest, sha256_bytes, sha256_file  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Markdown + Zero-Box Visuals + Independent Critic Receipt.")
    parser.add_argument("markdown", type=Path, help="Target Markdown file")
    parser.add_argument("--visual-dir", type=Path, required=True, help="Directory containing rendered PNG/GIF visuals")
    parser.add_argument("--script-dir", type=Path, required=True, help="Directory containing visual generator scripts")
    parser.add_argument("--profile", choices=["chapter", "snippet"], default="chapter", help="Benchmark profile (default: chapter)")
    parser.add_argument("--critic-receipt", type=Path, default=None, help="Path to independent blind-critic receipt JSON")
    parser.add_argument("--draft-deterministic-only", action="store_true", help="Run deterministic gates only (does NOT unlock Notion publish hook)")
    parser.add_argument("--out-manifest", type=Path, default=None, help="Output verified upload manifest JSON")
    args = parser.parse_args()

    out_manifest = args.out_manifest or (args.visual_dir.parent / "verified_upload_manifest.json")
    if out_manifest.exists():
        out_manifest.unlink()

    text = args.markdown.read_text(encoding="utf-8")
    errors: list[str] = []
    errors.extend(lint_markdown(text, run_python=True, profile=args.profile))
    errors.extend(lint_visual_scripts(args.script_dir, profile=args.profile))
    errors.extend(lint_visual_images(args.visual_dir, profile=args.profile))

    visuals = sorted(
        p for p in args.visual_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".png", ".gif"} and not p.name.startswith("_")
    )
    vis_tuples = [(p.name, sha256_file(p)) for p in visuals]
    vis_agg_sha = sha256_bytes(json.dumps(vis_tuples).encode("utf-8"))
    canon_sha, img_slots = canonical_prose_sha256(text)

    critic_data = None
    if not args.draft_deterministic_only:
        receipt_path = args.critic_receipt or (args.visual_dir.parent / "critic_receipt.json")
        if not receipt_path.exists():
            errors.append(
                f"[CRITIC-GATE-MISSING] Independent blind-critic receipt not found at {receipt_path}. "
                "Run `gate_engine.py prepare-review`, invoke an isolated Critic Subagent against `critic-rubric.md`, "
                "and run `gate_engine.py record-critic` (or pass `--draft-deterministic-only` for local pre-check)."
            )
        else:
            critic_data = json.loads(receipt_path.read_text(encoding="utf-8"))
            if critic_data.get("verdict") != "PASS":
                errors.append(f"[CRITIC-GATE-FAIL] Critic verdict is '{critic_data.get('verdict')}', not 'PASS'.")
            if critic_data.get("canonical_prose_sha256") != canon_sha:
                errors.append(
                    "[CRITIC-GATE-STALE] Markdown prose was modified after independent blind-critic approval "
                    f"(receipt={str(critic_data.get('canonical_prose_sha256'))[:16]} != current={canon_sha[:16]}). Re-run blind critic."
                )
            if critic_data.get("visuals_aggregate_sha256") != vis_agg_sha:
                errors.append(
                    "[CRITIC-GATE-STALE] Rendered visuals changed after independent blind-critic approval. Re-run blind critic."
                )
            if critic_data.get("writer_session") and critic_data.get("writer_session") == critic_data.get("critic_session"):
                errors.append("[CRITIC-GATE-FORGERY] writer_session == critic_session (self-review forbidden).")

    if errors:
        print(f"[BLOCKED] Publish gate rejected {args.markdown.name} with {len(errors)} error(s):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    if args.draft_deterministic_only:
        print(
            f"[DETERMINISTIC-OK] {args.markdown.name} + {len(visuals)} visuals passed deterministic & Ch10 quantitative gates "
            f"(canonical_sha256={canon_sha[:16]}...). Next: run independent blind-critic to unlock Notion publication."
        )
        return 0

    manifest = {
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "profile": args.profile,
        "deterministic_gate": "PASSED",
        "critic_gate": "PASSED",
        "markdown": str(args.markdown.resolve()),
        "markdown_sha256": sha256_file(args.markdown),
        "canonical_prose_sha256": canon_sha,
        "image_slot_count": img_slots,
        "visual_count": len(visuals),
        "visuals_aggregate_sha256": vis_agg_sha,
        "critic_attestation": {
            "critic_session": critic_data["critic_session"],
            "writer_session": critic_data.get("writer_session", ""),
            "attestation_source": critic_data.get("attestation_source", ""),
            "issued_at": critic_data.get("issued_at", ""),
        },
        "visuals": [
            {
                "filename": p.name,
                "path": str(p.resolve()),
                "bytes": p.stat().st_size,
                "sha256": sha256_file(p),
            }
            for p in visuals
        ],
    }
    out_manifest.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    reg_path = register_verified_manifest(manifest)
    print(f"[VERIFIED & UNLOCKED] {args.markdown.name} + {len(visuals)} visuals passed deterministic + blind-critic gates -> {reg_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
