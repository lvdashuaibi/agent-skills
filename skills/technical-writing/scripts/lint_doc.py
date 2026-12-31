#!/usr/bin/env python3
"""
Deterministic linter, Chapter-10 Golden Benchmark Distribution Gate, & Zero-Box CV/GIF Gate.

Checks:
1) Zero exclamation marks (! / ！) outside code spans/fences (allowing !=).
2) Zero rhetorical question marks (? / ？) in main prose outside tables, URLs/tags, and <toggle>/<details> blocks.
3) Heading landmark hygiene (no question marks, '为什么/如何', or hype words in ## / ### headings).
4) Breathing paragraph length limit (plain text <= max_para_chars) & zero AI tour-guide transitions.
5) Inline bold/code compatibility (no backticks nested inside <b>...</b>, no escaped &lt;b&gt; tags).
6) Contiguous figure / gif / animation caption numbering (图 X-1..N, 动图 X-1..M, 动画 X-1..K).
7) Optional execution of embedded ```python / ```py verification blocks (--run-python).
8) Chapter-10 Golden Benchmark Distribution Gate (--profile chapter):
   - Total markdown length >= 42,000 chars AND main body prose (outside <toggle> and outside fenced code) >= 24,000 chars.
   - Main body (outside <toggle>) contains >= 4 concrete fenced payload / minimal code walkthrough blocks.
   - Visual count >= 26 (including >= 3 smooth continuous GIF animations).
9) Visual Generator Source Gate (--script-dir):
   - Blocks legacy rRect / viz_lib / raw card-box calls AND blocks wide slotTape cells (w > 136px).
   - Under --profile chapter, enforces >= 6 of 8 distinct geometric primitive families across chapter scripts.
10) Computer-Vision PNG & Animated GIF Gate (--visual-dir):
   - Checks >= 45% open whitespace and detects closed rectangular text-card boxes (w >= 115@1x, h >= 48@1x).
   - Audits every animated GIF across ALL frames to block 3-frame static PPT jump-cuts (requires >= 35% of
     adjacent frame transitions to show continuous motion).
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

FORBIDDEN_SCRIPT_PATTERNS = (
    (re.compile(r"\brRect\s*\("), "Forbidden box-card helper rRect() call; use viz_geo.cjs primitives"),
    (re.compile(r"function\s+rRect\b|const\s+rRect\s*="), "Forbidden custom rRect definition"),
    (re.compile(r"viz_lib\d*\.cjs"), "Forbidden legacy viz_lib import; must require scripts/viz_geo.cjs"),
    (re.compile(r"\bctx\.roundRect\s*\("), "Forbidden raw ctx.roundRect() outside viz_geo.cjs"),
    (re.compile(r"\bctx\.strokeRect\s*\("), "Forbidden raw ctx.strokeRect() outside viz_geo.cjs"),
)

PRIMITIVE_FAMILIES: dict[str, re.Pattern[str]] = {
    "coord_curve": re.compile(r"\b(?:xyAxes|polyline|polyArea|vectorField2D)\s*\("),
    "matrix_grid": re.compile(r"\b(?:heatmapGrid|lowerTriMatrix|unitDieGrid)\s*\("),
    "flow_sankey": re.compile(r"\b(?:sankeyRibbon|pipeCutaway)\s*\("),
    "spacetime_ruler": re.compile(r"\b(?:spacetimeLadder|timeRuler)\s*\("),
    "radial_polar": re.compile(r"\b(?:polarDial|ringArc)\s*\("),
    "pillar_dist": re.compile(r"\bverticalPillar\s*\("),
    "gate_hatch": re.compile(r"\b(?:sieveGate|hatchSpan)\s*\("),
    "storage_node": re.compile(r"\b(?:cylinder|circleNode)\s*\("),
}


def strip_fenced_code(text: str) -> str:
    return re.sub(r"(`{3,})[^\n]*\n.*?\1", "", text, flags=re.S)


def strip_inline_code(text: str) -> str:
    return re.sub(r"`[^`\n]+`|<code>.*?</code>", "", text)


def strip_toggles(text: str) -> str:
    return re.sub(r"<toggle\b[^>]*>.*?</toggle>|<details\b[^>]*>.*?</details>", "", text, flags=re.S)


def lint_markdown(
    text: str,
    max_para_chars: int = 240,
    max_prose_streak: int = 5,
    run_python: bool = False,
    profile: str = "snippet",
) -> list[str]:
    errors: list[str] = []

    if re.search(r"&lt;/?(?:b|i|code)&gt;", text):
        errors.append("Found HTML-escaped inline tags (&lt;b&gt; / &lt;i&gt; / &lt;code&gt;).")
    for m in re.finditer(r"<b>([^<\n]*)</b>", text):
        if "`" in m.group(1):
            errors.append(f"Backtick nested inside <b>...</b>: <b>{m.group(1)[:60]}</b>")

    no_fence = strip_fenced_code(text)
    no_code = strip_inline_code(no_fence)

    no_img_bang = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", no_code)
    for idx, raw_ln in enumerate(no_img_bang.splitlines(), 1):
        cleaned = raw_ln.replace("!=", "")
        if "!" in cleaned or "！" in cleaned:
            errors.append(f"Line {idx}: exclamation mark forbidden: {raw_ln.strip()[:80]}")

    for idx, ln in enumerate(no_fence.splitlines(), 1):
        hm = re.match(r"^(#{2,4})\s+(.+)$", ln.strip())
        if not hm:
            continue
        title = re.sub(r"<[^>]+>|`[^`]+`", "", hm.group(2)).strip()
        if "?" in title or "？" in title:
            errors.append(f"Line {idx}: question mark in heading: {title}")
        if HYPE_HEADING_RE.search(title):
            errors.append(f"Line {idx}: forbidden clause/hype word in heading: {title}")

    main_without_toggles = strip_toggles(text)
    main_part = strip_fenced_code(main_without_toggles)

    for ln in strip_inline_code(main_part).splitlines():
        s = ln.strip()
        if not s or s.startswith(("|", "<image", "<embed", "<page", "<mention")):
            continue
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
        if p.startswith(("#", "---", "|", "-", "*", "<", "1.", "2.", "3.", "4.", "5.")):
            continue
        if "\n" in p and any(line.strip().startswith(("-", "*", "|", "1.", "<")) for line in p.splitlines()):
            continue
        plain = re.sub(r"<[^>]+>", "", re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", p))
        if len(plain) > max_para_chars:
            errors.append(f"Paragraph exceeds {max_para_chars} chars ({len(plain)}): {plain[:75]}...")
        m_tg = TOUR_GUIDE_PROSE_RE.search(plain)
        if m_tg:
            errors.append(f"AI tour-guide / stage-direction phrase '{m_tg.group(0)}' in prose: {plain[:75]}...")
        float_vecs = re.findall(r"\[[-+0-9.,\s×]{6,}\]", plain)
        if len(float_vecs) >= 3:
            errors.append(f"Inline numeric vector soup ({len(float_vecs)} vectors in prose; move numbers to diagram): {plain[:75]}...")

    if max_prose_streak > 0:
        streak = 0
        for blk in main_without_toggles.split("\n\n"):
            b = blk.strip()
            if not b or b.startswith(("<i>图", "<i>动图", "<i>动画")):
                continue
            if b.startswith(("#", "---", "<image", "<embed", "<callout", "<page", "|", "$$", "```")):
                streak = 0
            else:
                streak += 1
                if streak > max_prose_streak:
                    plain_b = re.sub(r"<[^>]+>", "", b)
                    errors.append(
                        f"Exceeds {max_prose_streak} consecutive text blocks without a visual/payload ({streak}): {plain_b[:65]}..."
                    )

    for label, pat in FIG_PATTERNS:
        nums = [int(m.group(1)) for m in pat.finditer(no_fence)]
        if nums:
            expected = list(range(1, len(nums) + 1))
            if nums != expected:
                errors.append(f"{label} numbering not contiguous: got {nums}, expected {expected}")

    # Chapter-10 Golden Benchmark Distribution Gate
    if profile == "chapter":
        total_chars = len(text)
        plain_main_prose = re.sub(r"<[^>]+>|!\[[^\]]*\]\([^)]*\)", "", main_part)
        main_prose_chars = len(plain_main_prose.strip())
        inline_fences = re.findall(r"(`{3,})[^\n]*\n.*?\1", main_without_toggles, flags=re.S)
        img_tags = re.findall(r'<image\s+source="[^"]+"|!\[[^\]]*\]\([^)]+\)', text)

        if total_chars < 42000:
            errors.append(
                f"[CH10-BENCHMARK-DEPTH] Total markdown length {total_chars} chars < 42,000 minimum "
                "(Chapter 10 = 96K, Chapter 01 = 52K). Summary-style compression is forbidden; build full zero-prerequisite derivations."
            )
        if main_prose_chars < 24000:
            errors.append(
                f"[CH10-BENCHMARK-DEPTH] Main body prose (outside <toggle> & code fences) is {main_prose_chars} chars < 24,000 minimum. "
                "Do not pad <toggle> code to fake chapter depth; expand step-by-step explanations in the main sections."
            )
        if len(inline_fences) < 4:
            errors.append(
                f"[CH10-BENCHMARK-PAYLOADS] Main body (outside <toggle>) has only {len(inline_fences)} concrete payload/code walkthrough block(s) (< 4 minimum). "
                "Unpack real wire JSON payloads or 10-20 line core code mechanisms in-situ like Chapter 10 & Chapter 01."
            )
        if len(img_tags) < 26:
            errors.append(
                f"[CH10-BENCHMARK-VISUALS] Chapter embeds only {len(img_tags)} visual(s) (< 26 minimum)."
            )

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


def lint_visual_scripts(script_dir: Path, profile: str = "snippet") -> list[str]:
    """Static source gate blocking custom rRect, wide slotTape capsules, & low primitive diversity."""
    errors: list[str] = []
    if not script_dir.exists():
        return [f"Script directory does not exist: {script_dir}"]

    scripts = sorted(
        p for p in script_dir.iterdir()
        if p.is_file() and p.suffix in {".cjs", ".js", ".mjs", ".svg"} and p.name != "viz_geo.cjs"
    )
    used_families: set[str] = set()

    for sp in scripts:
        src = sp.read_text(encoding="utf-8", errors="replace")
        if sp.suffix == ".svg":
            for m in re.finditer(r"<rect\b([^>]+)>", src):
                attrs = m.group(1)
                wm = re.search(r'\bwidth="(\d+(?:\.\d+)?)"', attrs)
                hm = re.search(r'\bheight="(\d+(?:\.\d+)?)"', attrs)
                if wm and hm:
                    w, h = float(wm.group(1)), float(hm.group(1))
                    if 100 < w < 850 and 38 < h < 420:
                        errors.append(f"[ZERO-BOX-SCRIPT] {sp.name}: large SVG <rect width={w} height={h}> card forbidden")
            continue

        for fam, pat in PRIMITIVE_FAMILIES.items():
            if pat.search(src):
                used_families.add(fam)

        # Static scan for disguised wide slotTape pills (`slotTape(... { w: 200 ... })`)
        for sm in re.finditer(r"\bslotTape\s*\((.*?)\]\s*(?:,|\))", src, flags=re.S):
            body = sm.group(1)
            widths = [int(wm.group(1)) for wm in re.finditer(r"\bw\s*:\s*(\d+)", body)]
            limit = 112 if len(widths) == 1 else 136
            for w in widths:
                if w > limit:
                    ln_no = src[:sm.start()].count("\n") + 1
                    errors.append(
                        f"[ZERO-PILL-SCRIPT] {sp.name}:{ln_no}: slotTape cell w={w}px > {limit}px limit "
                        "(disguised wide capsule box forbidden; use real geometric primitives)"
                    )

        for idx, ln in enumerate(src.splitlines(), 1):
            stripped = ln.strip()
            if stripped.startswith("//"):
                continue
            for pat, msg in FORBIDDEN_SCRIPT_PATTERNS:
                if pat.search(stripped):
                    errors.append(f"[ZERO-BOX-SCRIPT] {sp.name}:{idx}: {msg}: {stripped[:75]}")

    if profile == "chapter" and scripts:
        if len(used_families) < 6:
            missing = sorted(set(PRIMITIVE_FAMILIES) - used_families)
            errors.append(
                f"[CH10-VISUAL-DIVERSITY] Chapter visual scripts use only {len(used_families)}/8 geometric families "
                f"({sorted(used_families)}); >= 6 required to match Chapter 10 visual richness. Unused: {missing}"
            )
    return errors


def _cluster_positions(indices) -> list[int]:
    if len(indices) == 0:
        return []
    out: list[int] = []
    run_start = int(indices[0])
    prev = run_start
    for raw in indices[1:]:
        v = int(raw)
        if v - prev <= 4:
            prev = v
        else:
            if prev - run_start <= 10:
                out.append((run_start + prev) // 2)
            else:
                out.append(run_start + 1)
                out.append(prev - 1)
            run_start = prev = v
    if prev - run_start <= 10:
        out.append((run_start + prev) // 2)
    else:
        out.append(run_start + 1)
        out.append(prev - 1)
    return out


def _detect_box_cards_in_rgb(arr, min_w: int = 230, min_h: int = 96) -> tuple[float, list[tuple[int, int, int, int]]]:
    import numpy as np

    H, W, _ = arr.shape
    bg_mask = (arr[:, :, 0] >= 240) & (arr[:, :, 1] >= 242) & (arr[:, :, 2] >= 245)
    whitespace_ratio = float(bg_mask.mean())

    if W <= min_w or H <= min_h:
        return whitespace_ratio, []

    max_c = arr.max(axis=2).astype(np.int16)
    min_c = arr.min(axis=2).astype(np.int16)
    sat = max_c - min_c
    lum = arr.mean(axis=2)
    stroke_mask = (lum < 212) | (sat > 38)

    win_h = 150
    win_v = 64
    cs_h = np.cumsum(np.pad(stroke_mask.astype(np.int32), ((0, 0), (1, 0))), axis=1)
    h_runs = (cs_h[:, win_h:] - cs_h[:, :-win_h]) >= int(win_h * 0.88)

    cs_v = np.cumsum(np.pad(stroke_mask.astype(np.int32), ((1, 0), (0, 0))), axis=0)
    v_runs = (cs_v[win_v:, :] - cs_v[:-win_v, :]) >= int(win_v * 0.86)

    y_groups = _cluster_positions(np.where(h_runs.any(axis=1))[0])
    x_groups = _cluster_positions(np.where(v_runs.any(axis=0))[0])

    boxes: list[tuple[int, int, int, int]] = []
    for i, y1 in enumerate(y_groups):
        for y2 in y_groups[i + 1:]:
            bh = y2 - y1
            if bh < min_h or bh > int(H * 0.86):
                continue
            for j, x1 in enumerate(x_groups):
                for x2 in x_groups[j + 1:]:
                    bw = x2 - x1
                    if bw < min_w or bw > int(W * 0.86):
                        continue
                    pad_x = min(24, bw // 6)
                    pad_y = min(22, bh // 5)
                    ty0, ty1 = max(0, y1 - 3), min(H, y1 + 4)
                    by0, by1 = max(0, y2 - 3), min(H, y2 + 4)
                    lx0, lx1 = max(0, x1 - 3), min(W, x1 + 4)
                    rx0, rx1 = max(0, x2 - 3), min(W, x2 + 4)

                    top_band = stroke_mask[ty0:ty1, x1 + pad_x:x2 - pad_x]
                    bot_band = stroke_mask[by0:by1, x1 + pad_x:x2 - pad_x]
                    left_band = stroke_mask[y1 + pad_y:y2 - pad_y, lx0:lx1]
                    right_band = stroke_mask[y1 + pad_y:y2 - pad_y, rx0:rx1]
                    if top_band.size == 0 or bot_band.size == 0 or left_band.size == 0 or right_band.size == 0:
                        continue
                    if min(
                        float(top_band.any(axis=0).mean()),
                        float(bot_band.any(axis=0).mean()),
                        float(left_band.any(axis=1).mean()),
                        float(right_band.any(axis=1).mean()),
                    ) < 0.84:
                        continue

                    top_px = arr[ty0:ty1, x1 + pad_x:x2 - pad_x][top_band]
                    bot_px = arr[by0:by1, x1 + pad_x:x2 - pad_x][bot_band]
                    left_px = arr[y1 + pad_y:y2 - pad_y, lx0:lx1][left_band]
                    right_px = arr[y1 + pad_y:y2 - pad_y, rx0:rx1][right_band]
                    side_cols = np.vstack([
                        np.median(top_px, axis=0),
                        np.median(bot_px, axis=0),
                        np.median(left_px, axis=0),
                        np.median(right_px, axis=0),
                    ])
                    if float((side_cols.max(axis=0) - side_cols.min(axis=0)).max()) > 45.0:
                        continue

                    border_col = side_cols.mean(axis=0)
                    corners_ok = 0
                    for cx0, cy0 in ((x1, y1), (x2 - 26, y1), (x1, y2 - 26), (x2 - 26, y2 - 26)):
                        patch = arr[max(0, cy0 - 2):min(H, cy0 + 28), max(0, cx0 - 2):min(W, cx0 + 28)]
                        if patch.size > 0 and bool((np.abs(patch.astype(np.float32) - border_col).max(axis=2) < 48).any()):
                            corners_ok += 1
                    if corners_ok < 4:
                        continue

                    rim_zone = stroke_mask[min(H, y1 + 12):min(H, y1 + 36), x1 + pad_x:x2 - pad_x]
                    if rim_zone.size > 0 and float(rim_zone.any(axis=0).mean()) >= 0.72:
                        continue

                    inner = arr[y1 + 12:y2 - 12:2, x1 + 14:x2 - 14:2]
                    if inner.size == 0:
                        continue
                    med = np.median(inner.reshape(-1, 3), axis=0)
                    dist = np.abs(inner.astype(np.float32) - med).max(axis=2)
                    uniform_bg = float((dist < 16).mean())
                    inner_ink = float((dist >= 35).mean())
                    if uniform_bg >= 0.68 and 0.010 <= inner_ink <= 0.32:
                        if not any(abs(bx - x1) < 24 and abs(by - y1) < 24 and abs(bw2 - bw) < 36 for bx, by, bw2, _ in boxes):
                            boxes.append((x1, y1, bw, bh))
    return whitespace_ratio, boxes


def _audit_gif_continuous_motion(im, filename: str, min_frames: int = 40, min_active_ratio: float = 0.35) -> list[str]:
    """
    Block 3-frame static PPT jump-cut GIFs (`if (p < 0.33) ... else if (p < 0.66) ...`).
    Requires >= min_frames total frames and >= min_active_ratio of adjacent frame transitions
    to exhibit genuine visual motion (interpolated playheads, flowing packets, growing curves/bars).
    """
    import numpy as np

    errs: list[str] = []
    nf = getattr(im, "n_frames", 1)
    if nf < min_frames:
        return [f"[GIF-MOTION-GATE] {filename}: only {nf} frames (< {min_frames} minimum for smooth 20fps animation)"]

    active_steps = 0
    prev_arr = None
    for idx in range(nf):
        im.seek(idx)
        # Downsample 2x for fast vector diff across all 75+ frames (< 40ms per GIF)
        cur_arr = np.asarray(im.convert("RGB"), dtype=np.int16)[::2, ::2, :]
        if prev_arr is not None:
            changed_px = float((np.abs(cur_arr - prev_arr).max(axis=2) > 10).mean())
            if changed_px >= 0.0008:
                active_steps += 1
        prev_arr = cur_arr

    ratio = active_steps / max(1, nf - 1)
    if ratio < min_active_ratio:
        errs.append(
            f"[GIF-STATIC-JUMPCUT] {filename}: only {active_steps}/{nf - 1} ({ratio:.1%}) frame transitions move "
            f"(< {min_active_ratio:.0%} minimum). Static 3-phase PPT jump-cuts are forbidden; animate continuous trajectories."
        )
    return errs


def lint_visual_images(
    visual_dir: Path,
    min_whitespace: float = 0.45,
    max_boxes_per_image: int = 0,
    profile: str = "snippet",
) -> list[str]:
    """Pixel-level computer-vision audit of rendered PNGs and animated GIFs."""
    from PIL import Image
    import numpy as np

    errors: list[str] = []
    if not visual_dir.exists():
        return [f"Visual directory does not exist: {visual_dir}"]

    files = sorted(
        p for p in visual_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".png", ".gif"} and not p.name.startswith("_")
    )
    if not files:
        return [f"No visual .png/.gif files found in {visual_dir}"]

    gif_count = sum(1 for p in files if p.suffix.lower() == ".gif")
    if profile == "chapter" and gif_count < 3:
        errors.append(f"[CH10-BENCHMARK-GIFS] Chapter has only {gif_count} animated GIF(s) (< 3 minimum).")

    for fp in files:
        with Image.open(fp) as im:
            if fp.suffix.lower() == ".gif":
                errors.extend(_audit_gif_continuous_motion(im, fp.name))

            frames_to_check = [0]
            if fp.suffix.lower() == ".gif" and getattr(im, "n_frames", 1) > 1:
                nf = im.n_frames
                frames_to_check = sorted({0, nf // 3, (2 * nf) // 3, nf - 1})

            for f_idx in frames_to_check:
                im.seek(f_idx)
                rgb = np.asarray(im.convert("RGB"))
                scale = 2 if rgb.shape[1] >= 1400 else 1
                ws_ratio, boxes = _detect_box_cards_in_rgb(
                    rgb,
                    min_w=115 * scale,
                    min_h=48 * scale,
                )
                tag = f"{fp.name}" if len(frames_to_check) == 1 else f"{fp.name}[frame {f_idx}]"
                if ws_ratio < min_whitespace:
                    errors.append(
                        f"[ZERO-BOX-PIXEL] {tag}: cluttered visual (open whitespace {ws_ratio:.1%} < {min_whitespace:.0%})"
                    )
                if len(boxes) > max_boxes_per_image:
                    dims = ", ".join(f"{w // scale}x{h // scale}@({x // scale},{y // scale})" for x, y, w, h in boxes[:4])
                    errors.append(
                        f"[ZERO-BOX-PIXEL] {tag}: detected {len(boxes)} rectangular text-card box(es) [{dims}]"
                    )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Lint technical-writing Markdown and Zero-Box Visuals.")
    parser.add_argument("path", type=Path, help="Markdown file to check")
    parser.add_argument("--profile", choices=["snippet", "chapter"], default="snippet", help="Quality profile ('chapter' enforces Ch 10 golden baseline)")
    parser.add_argument("--max-para-chars", type=int, default=240, help="Max plain-text chars per prose paragraph")
    parser.add_argument("--max-prose-streak", type=int, default=5, help="Max consecutive prose blocks before a visual/table (0 disables)")
    parser.add_argument("--run-python", action="store_true", help="Execute embedded Python code blocks")
    parser.add_argument("--visual-dir", type=Path, default=None, help="Directory of rendered PNG/GIF visuals to audit")
    parser.add_argument("--script-dir", type=Path, default=None, help="Directory of visual generator scripts to audit")
    parser.add_argument("--min-whitespace", type=float, default=0.45, help="Minimum light-background whitespace ratio")
    args = parser.parse_args()

    content = args.path.read_text(encoding="utf-8")
    errs = lint_markdown(
        content,
        max_para_chars=args.max_para_chars,
        max_prose_streak=args.max_prose_streak,
        run_python=args.run_python,
        profile=args.profile,
    )
    if args.script_dir is not None:
        errs.extend(lint_visual_scripts(args.script_dir, profile=args.profile))
    if args.visual_dir is not None:
        errs.extend(lint_visual_images(args.visual_dir, min_whitespace=args.min_whitespace, profile=args.profile))

    if errs:
        for e in errs:
            print(f"[FAIL] {e}", file=sys.stderr)
        return 1
    print(f"[PASS] {args.path.name} (profile={args.profile}): all technical-writing prose & visual gates passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
