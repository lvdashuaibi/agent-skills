#!/usr/bin/env python3
"""
Deterministic linter for technical-writing Markdown / Notion-flavored Markdown documents.
Checks:
1) Zero exclamation marks (! / ！) outside code spans/fences (allowing !=).
2) Zero rhetorical question marks (? / ？) in main prose outside tables, URLs/tags, and <toggle>/<details> blocks.
3) Heading landmark hygiene (no question marks, '为什么/如何', or hype words in ## / ### headings).
4) Breathing paragraph length limit (plain text <= max_para_chars for regular prose paragraphs).
5) Inline bold/code compatibility (no backticks nested inside <b>...</b>, no escaped &lt;b&gt; tags).
6) Contiguous figure / gif / animation caption numbering (图 X-1..N, 动图 X-1..M, 动画 X-1..K).
7) Optional execution of embedded ```python / ```py verification blocks (--run-python).
"""
from __future__ import annotations
import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HYPE_HEADING_RE = re.compile(r"(为什么|为何|如何|怎么|逐字节开箱|深剖|实战|精算|生产级|杀手锏)")
TOUR_GUIDE_PROSE_RE = re.compile(
    r"(接住第\s*\d|先看它离.{0,20}还差在哪|把镜头推近|水到渠成|看到这里自然会有|顺带解开.{0,15}(?:疑问|困惑)|"
    r"带着这个.{0,20}画面|每一块积木都已经|挖掘到了极致|彼此孤立、静态死板|先抛开高并发)"
)
FIG_PATTERNS = (
    ("图", re.compile(r"(?:<i>|\*|^)\s*图\s*(?:\d+-)?(\d+)(?:　|\s+)")),
    ("动图", re.compile(r"(?:<i>|\*|^)\s*动图\s*(?:\d+-)?(\d+)(?:　|\s+)")),
    ("动画", re.compile(r"(?:<i>|\*|^)\s*动画\s*(?:\d+-)?(\d+)(?:　|\s+)")),
)


def strip_fenced_code(text: str) -> str:
    return re.sub(r"(`{3,})[^\n]*\n.*?\1", "", text, flags=re.S)


def strip_inline_code(text: str) -> str:
    return re.sub(r"`[^`\n]+`|<code>.*?</code>", "", text)


def lint_markdown(
    text: str,
    max_para_chars: int = 240,
    max_prose_streak: int = 5,
    run_python: bool = False,
) -> list[str]:
    errors: list[str] = []

    # 1. Escaped or malformed Notion bold tags
    if re.search(r"&lt;/?(?:b|i|code)&gt;", text):
        errors.append("Found HTML-escaped inline tags (&lt;b&gt; / &lt;i&gt; / &lt;code&gt;).")
    for m in re.finditer(r"<b>([^<\n]*)</b>", text):
        if "`" in m.group(1):
            errors.append(f"Backtick nested inside <b>...</b>: <b>{m.group(1)[:60]}</b>")

    no_fence = strip_fenced_code(text)
    no_code = strip_inline_code(no_fence)

    # 2. Exclamation marks outside code (ignore != and markdown image syntax ![alt](url))
    no_img_bang = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", no_code)
    for idx, raw_ln in enumerate(no_img_bang.splitlines(), 1):
        cleaned = raw_ln.replace("!=", "")
        if "!" in cleaned or "！" in cleaned:
            errors.append(f"Line {idx}: exclamation mark forbidden: {raw_ln.strip()[:80]}")

    # 3. Headings hygiene (## / ###)
    for idx, ln in enumerate(no_fence.splitlines(), 1):
        hm = re.match(r"^(#{2,4})\s+(.+)$", ln.strip())
        if not hm:
            continue
        title = re.sub(r"<[^>]+>|`[^`]+`", "", hm.group(2)).strip()
        if "?" in title or "？" in title:
            errors.append(f"Line {idx}: question mark in heading: {title}")
        if HYPE_HEADING_RE.search(title):
            errors.append(f"Line {idx}: forbidden clause/hype word in heading: {title}")

    # 4. Main prose question marks & breathing paragraph length (before self-test toggles)
    main_part = re.split(r"<toggle\b|<details\b", no_fence, maxsplit=1)[0]
    for ln in strip_inline_code(main_part).splitlines():
        s = ln.strip()
        if not s or s.startswith(("|", "<image", "<embed", "<page", "<mention")):
            continue
        # Strip XML/HTML tags and markdown links with query strings before checking '?'
        s_clean = re.sub(r"<[^>]+>|\[[^\]]*\]\([^)]*\)", "", s)
        if "?" in s_clean or "？" in s_clean:
            errors.append(f"Question mark in main prose: {s_clean[:80]}")

    in_math = False
    for para in main_part.split("\n\n"):
        p = para.strip()
        if not p:
            continue
        if p.startswith("$$"):
            if not (p.endswith("$$") and len(p) > 2):
                in_math = not in_math
            continue
        if in_math:
            continue
        # Skip structural blocks, lists, headings, tables, tags
        if p.startswith(("#", "---", "|", "-", "*", "<", "1.", "2.", "3.", "4.", "5.")):
            continue
        if "\n" in p and any(line.strip().startswith(("-", "*", "|", "1.", "<")) for line in p.splitlines()):
            continue
        plain = re.sub(r"<[^>]+>", "", p)
        if len(plain) > max_para_chars:
            errors.append(f"Paragraph exceeds {max_para_chars} chars ({len(plain)}): {plain[:75]}...")
        m_tg = TOUR_GUIDE_PROSE_RE.search(plain)
        if m_tg:
            errors.append(f"AI tour-guide / stage-direction phrase '{m_tg.group(0)}' in prose: {plain[:75]}...")
        # Detect inline numeric vector/arithmetic soup in prose (e.g. >= 2 float bracket vectors or inline sum eqs)
        float_vecs = re.findall(r"\[[-+0-9.,\s×]{6,}\]", plain)
        if len(float_vecs) >= 3:
            errors.append(f"Inline numeric vector soup ({len(float_vecs)} vectors in prose; move numbers to diagram): {plain[:75]}...")

    # 4b. Consecutive prose blocks without any visual / table / equation break
    if max_prose_streak > 0:
        streak = 0
        for blk in main_part.split("\n\n"):
            b = blk.strip()
            if not b or b.startswith(("<i>图", "<i>动图", "<i>动画")):
                continue
            if b.startswith(("#", "---", "<image", "<embed", "<callout", "<page", "|", "$$")):
                streak = 0
            else:
                streak += 1
                if streak > max_prose_streak:
                    plain_b = re.sub(r"<[^>]+>", "", b)
                    errors.append(
                        f"Exceeds {max_prose_streak} consecutive text blocks without a visual ({streak}): {plain_b[:65]}..."
                    )

    # 5. Contiguous caption numbering
    for label, pat in FIG_PATTERNS:
        nums = [int(m.group(1)) for m in pat.finditer(no_fence)]
        if nums:
            expected = list(range(1, len(nums) + 1))
            if nums != expected:
                errors.append(f"{label} numbering not contiguous: got {nums}, expected {expected}")

    # 6. Optional execution of embedded Python blocks
    if run_python:
        blocks = re.findall(r"`{3,}py(?:thon)?\n(.*?)`{3,}", text, flags=re.S)
        for b_idx, code in enumerate(blocks, 1):
            with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
                tf.write(code)
                tmp_path = Path(tf.name)
            try:
                proc = subprocess.run(
                    [sys.executable, str(tmp_path)],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if proc.returncode != 0:
                    errors.append(
                        f"Python block #{b_idx} failed (exit {proc.returncode}): {proc.stderr.strip()[:200]}"
                    )
            finally:
                tmp_path.unlink(missing_ok=True)

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Lint technical-writing Markdown documents.")
    parser.add_argument("path", type=Path, help="Markdown file to check")
    parser.add_argument("--max-para-chars", type=int, default=240, help="Max plain-text chars per prose paragraph")
    parser.add_argument("--max-prose-streak", type=int, default=5, help="Max consecutive prose blocks before a visual/table (0 disables)")
    parser.add_argument("--run-python", action="store_true", help="Execute embedded Python code blocks")
    args = parser.parse_args()

    content = args.path.read_text(encoding="utf-8")
    errs = lint_markdown(
        content,
        max_para_chars=args.max_para_chars,
        max_prose_streak=args.max_prose_streak,
        run_python=args.run_python,
    )
    if errs:
        for e in errs:
            print(f"[FAIL] {e}", file=sys.stderr)
        return 1
    print(f"[PASS] {args.path.name}: all technical-writing checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
