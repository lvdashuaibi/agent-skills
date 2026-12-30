#!/usr/bin/env python3
"""
Pre-publish hard gate for technical-writing documents & Notion synchronization.
Refuses to emit an upload manifest unless BOTH Markdown prose checks (including --run-python)
AND Zero-Box Visual gates (source AST/regex check + PNG/GIF pixel box-card & whitespace detector)
exit with 0 errors.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

from lint_doc import lint_markdown, lint_visual_images, lint_visual_scripts


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Markdown + Zero-Box Visuals before publishing/uploading.")
    parser.add_argument("markdown", type=Path, help="Target Markdown file")
    parser.add_argument("--visual-dir", type=Path, required=True, help="Directory containing rendered PNG/GIF visuals")
    parser.add_argument("--script-dir", type=Path, required=True, help="Directory containing visual generator scripts")
    parser.add_argument("--out-manifest", type=Path, default=None, help="Output verified upload manifest JSON")
    args = parser.parse_args()

    out_manifest = args.out_manifest or (args.visual_dir.parent / "verified_upload_manifest.json")
    if out_manifest.exists():
        out_manifest.unlink()

    text = args.markdown.read_text(encoding="utf-8")
    errors: list[str] = []
    errors.extend(lint_markdown(text, run_python=True))
    errors.extend(lint_visual_scripts(args.script_dir))
    errors.extend(lint_visual_images(args.visual_dir))

    if errors:
        print(f"[BLOCKED] Publish gate rejected {args.markdown.name} with {len(errors)} error(s):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    visuals = sorted(
        p for p in args.visual_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".png", ".gif"} and not p.name.startswith("_")
    )
    manifest = {
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "markdown": str(args.markdown.resolve()),
        "markdown_sha256": sha256_file(args.markdown),
        "visual_count": len(visuals),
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
    print(f"[VERIFIED] {args.markdown.name} + {len(visuals)} zero-box visuals passed all gates -> {out_manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
