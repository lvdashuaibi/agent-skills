// Official Zero-Box Geometric Visual Primitive SDK (@2x Retina) for technical-writing
// HARD INVARIANTS ENFORCED AT RUNTIME:
// 1) No generic rRect / box / card helper exists in this module.
// 2) Raw ctx.roundRect / ctx.rect / ctx.strokeRect / ctx.fillRect are proxied to THROW if called
//    outside internal primitives to draw card-sized rectangles (w > 84 && h > 36 at @1x).
// 3) slotTape single-cell width <= 136px (<= 112px if 1-cell) and height <= 28px — strictly sealing
//    the "wide flat capsule as disguised text box" loophole.
// 4) Rich Chapter-10 isomorphic primitives built in: heatmapGrid, lowerTriMatrix, vectorField2D,
//    polarDial, spacetimeLadder, sankeyRibbon, verticalPillar, unitDieGrid, pipeCutaway, ringArc.
// 5) Labels <= 16 chars, titles <= 18 chars, zero exclamation marks (!/！), zero crosstalk metaphors.

const fs = require('fs');
const path = require('path');

function loadCanvasModule() {
  const candidates = [
    '@napi-rs/canvas',
    '/Users/bytedance/Documents/Codex/2026-12-26/skill/work/node_modules/@napi-rs/canvas',
    path.join(process.env.HOME || '', '.gemini/config/node_modules/@napi-rs/canvas')
  ];
  for (const mod of candidates) {
    try {
      return require(mod);
    } catch (_) {}
  }
  throw new Error('Cannot resolve @napi-rs/canvas. Set NODE_PATH or install @napi-rs/canvas.');
}

const { createCanvas } = loadCanvasModule();

const C = {
  bg: '#FFFFFF',
  paper: '#FAFBFD',
  subtle: '#F1F5F9',
  track: '#E2E8F0',
  border: '#CBD5E1',
  grid: 'rgba(203,213,225,0.28)',
  ink: '#0F172A',
  slate: '#334155',
  muted: '#64748B',
  dim: '#94A3B8',
  blue: '#1D4ED8',
  blueDark: '#1E3A8A',
  blueMid: '#3B82F6',
  bluePale: '#DBEAFE',
  blueSoft: '#EFF6FF',
  blueAlpha: 'rgba(29,78,216,0.14)',
  orange: '#C2410C',
  orangeMid: '#EA580C',
  orangePale: '#FFEDD5',
  orangeSoft: '#FFF7ED',
  orangeAlpha: 'rgba(194,65,12,0.15)',
  red: '#B91C1C',
  redPale: '#FEE2E2',
  redSoft: '#FEF2F2',
  redAlpha: 'rgba(185,28,28,0.14)',
  green: '#15803D',
  greenPale: '#DCFCE7',
  greenSoft: '#F0FDF4',
  greenAlpha: 'rgba(21,128,61,0.14)',
  purple: '#6D28D9',
  purplePale: '#EDE9FE',
  purpleAlpha: 'rgba(109,40,217,0.14)',
  teal: '#0F766E',
  tealPale: '#CCFBF1'
};

const SANS = '"PingFang SC", "Hiragino Sans GB", -apple-system, sans-serif';
const MONO = 'Menlo, "JetBrains Mono", monospace';
const FORBIDDEN = ['app.yaml', 'defaults.yaml', '订单接口', 'timeout_ms', 'go.mod', 'pyproject', 'go test'];

let _internalRectDepth = 0;
function withInternalRect(fn) {
  _internalRectDepth++;
  try {
    return fn();
  } finally {
    _internalRectDepth--;
  }
}

function guardRectSize(opName, w, h, W, H) {
  if (_internalRectDepth > 0) return;
  const aw = Math.abs(w), ah = Math.abs(h);
  if (aw >= W - 16 && ah >= H - 16) return;
  if (aw > 84 && ah > 36) {
    throw new Error(
      `[ZERO-BOX-GATE] Forbidden ${opName}(${Math.round(aw)}x${Math.round(ah)}) card box. ` +
      `Use geometric primitives (heatmapGrid, lowerTriMatrix, vectorField2D, polarDial, spacetimeLadder, sankeyRibbon, xyAxes, verticalPillar).`
    );
  }
}

function checkStr(s, maxLen = 16) {
  const str = String(s);
  if (/[!！]/.test(str)) throw new Error(`[ZERO-BOX-GATE] Exclamation forbidden: "${str}"`);
  if (str.length > maxLen) throw new Error(`[ZERO-BOX-GATE] Label > ${maxLen} chars (${str.length}): "${str}"`);
  for (const bad of FORBIDDEN) {
    if (str.includes(bad)) throw new Error(`[ZERO-BOX-GATE] Tech example crosstalk forbidden: "${str}"`);
  }
  return str;
}

function makeCanvas(W, H, withGrid = true) {
  const SCALE = 2;
  const c = createCanvas(W * SCALE, H * SCALE);
  const ctx = c.getContext('2d');
  ctx.scale(SCALE, SCALE);

  for (const m of ['roundRect', 'rect', 'fillRect', 'strokeRect']) {
    if (typeof ctx[m] === 'function') {
      const orig = ctx[m].bind(ctx);
      ctx[m] = function (x, y, w, h, ...rest) {
        guardRectSize(m, w, h, W, H);
        return orig(x, y, w, h, ...rest);
      };
    }
  }

  withInternalRect(() => {
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(0, 0, W, H);
  });

  if (withGrid) {
    ctx.save();
    ctx.strokeStyle = C.grid;
    ctx.lineWidth = 0.7;
    for (let x = 28; x < W - 16; x += 32) {
      ctx.beginPath(); ctx.moveTo(x, 16); ctx.lineTo(x, H - 16); ctx.stroke();
    }
    for (let y = 20; y < H - 16; y += 28) {
      ctx.beginPath(); ctx.moveTo(16, y); ctx.lineTo(W - 16, y); ctx.stroke();
    }
    ctx.restore();
  }
  return { c, ctx, W, H };
}

function title(ctx, s, x = 24, y = 22, sub = null) {
  const str = checkStr(s, 18);
  ctx.save();
  ctx.font = `700 13px ${SANS}`;
  const titleW = ctx.measureText(str).width;
  ctx.fillStyle = C.ink;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  ctx.fillText(str, x, y);
  if (sub) {
    const subStr = checkStr(sub, 18);
    ctx.font = `500 10.5px ${SANS}`;
    ctx.fillStyle = C.muted;
    ctx.fillText(subStr, x + titleW + 18, y);
  }
  ctx.restore();
}

function lbl(ctx, s, x, y, sz = 10, col = C.ink, wt = '600', align = 'center', mono = false) {
  if (s === null || s === undefined || s === '') return;
  const str = checkStr(s, 16);
  ctx.save();
  ctx.font = `${wt} ${sz}px ${mono ? MONO : SANS}`;
  ctx.fillStyle = col;
  ctx.textAlign = align;
  ctx.textBaseline = 'middle';
  ctx.fillText(str, x, y);
  ctx.restore();
}

function leaderCallout(ctx, s, tx, ty, ax, ay, col = C.slate, align = 'left', mono = false) {
  line(ctx, ax, ay, tx, ty, col, 1.0, [2, 2]);
  dot(ctx, ax, ay, 2.6, col);
  const dx = align === 'left' ? 5 : align === 'right' ? -5 : 0;
  const dy = align === 'center' ? (ty < ay ? -7 : 8) : 0;
  lbl(ctx, s, tx + dx, ty + dy, 9.5, col, '600', align, mono);
}

function line(ctx, x1, y1, x2, y2, col = C.border, lw = 1.4, dash = null) {
  ctx.save();
  if (dash) ctx.setLineDash(dash);
  ctx.strokeStyle = col;
  ctx.lineWidth = lw;
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(x2, y2);
  ctx.stroke();
  ctx.restore();
}

function dividerV(ctx, x, y1, y2) {
  line(ctx, x, y1, x, y2, C.border, 1.1, [4, 4]);
}

function dividerH(ctx, x1, x2, y) {
  line(ctx, x1, y, x2, y, C.border, 1.1, [4, 4]);
}

function dot(ctx, cx, cy, r = 4.5, fill = C.blue, stroke = null, lw = 1.4) {
  ctx.save();
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2);
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.stroke(); }
  ctx.restore();
}

function circleNode(ctx, cx, cy, r, fill, stroke, topText = null, botText = null, textCol = C.ink, lw = 1.8, dash = null, doubleRing = false) {
  ctx.save();
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2);
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) {
    if (dash) ctx.setLineDash(dash);
    ctx.strokeStyle = stroke;
    ctx.lineWidth = lw;
    ctx.stroke();
  }
  if (doubleRing && stroke) {
    ctx.setLineDash([]);
    ctx.beginPath();
    ctx.arc(cx, cy, r - 4, 0, Math.PI * 2);
    ctx.lineWidth = 1.1;
    ctx.stroke();
  }
  ctx.restore();
  if (topText && botText) {
    lbl(ctx, topText, cx, cy - 5.5, 9.5, textCol, '700', 'center', false);
    lbl(ctx, botText, cx, cy + 6.5, 8.5, textCol, '600', 'center', true);
  } else if (topText) {
    lbl(ctx, topText, cx, cy, 9.8, textCol, '700', 'center', false);
  }
}

function arrowHead(ctx, x, y, angle, col, hl = 6.8) {
  ctx.save();
  ctx.fillStyle = col;
  ctx.beginPath();
  ctx.moveTo(x, y);
  ctx.lineTo(x - hl * Math.cos(angle - 0.45), y - hl * Math.sin(angle - 0.45));
  ctx.lineTo(x - hl * Math.cos(angle + 0.45), y - hl * Math.sin(angle + 0.45));
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}

function ray(ctx, x1, y1, x2, y2, col = C.blue, lw = 1.8, dash = null, label = null, labelOffset = -8) {
  line(ctx, x1, y1, x2, y2, col, lw, dash);
  const a = Math.atan2(y2 - y1, x2 - x1);
  arrowHead(ctx, x2, y2, a, col, Math.max(6, lw * 3.2));
  if (label) {
    const mx = (x1 + x2) / 2;
    const my = (y1 + y2) / 2;
    lbl(ctx, label, mx, my + labelOffset, 8.8, col, '600', 'center', true);
  }
}

function brokenRay(ctx, x1, y1, x2, y2, breakT = 0.58, col = C.red, lw = 1.8, label = null) {
  const bx = x1 + (x2 - x1) * breakT;
  const by = y1 + (y2 - y1) * breakT;
  line(ctx, x1, y1, bx, by, col, lw);
  line(ctx, bx + (x2 - x1) * 0.08, by + (y2 - y1) * 0.08, x2, y2, C.dim, 1.2, [3, 3]);
  crossMark(ctx, bx, by, 6.5, col, 2.2);
  if (label) lbl(ctx, label, bx, by - 12, 8.8, col, '700', 'center');
}

function bezierArc(ctx, x1, y1, cx1, cy1, cx2, cy2, x2, y2, col = C.blue, lw = 1.9, dash = null, withArrow = true) {
  ctx.save();
  if (dash) ctx.setLineDash(dash);
  ctx.strokeStyle = col;
  ctx.lineWidth = lw;
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.bezierCurveTo(cx1, cy1, cx2, cy2, x2, y2);
  ctx.stroke();
  ctx.restore();
  if (withArrow) {
    const a = Math.atan2(y2 - cy2, x2 - cx2);
    arrowHead(ctx, x2, y2, a, col, Math.max(6, lw * 3.1));
  }
}

function crossMark(ctx, cx, cy, r = 7, col = C.red, lw = 2.3) {
  line(ctx, cx - r, cy - r, cx + r, cy + r, col, lw);
  line(ctx, cx + r, cy - r, cx - r, cy + r, col, lw);
}

function boltMark(ctx, cx, cy, s = 9, col = C.orange) {
  ctx.save();
  ctx.fillStyle = col;
  ctx.beginPath();
  ctx.moveTo(cx + 2, cy - s);
  ctx.lineTo(cx - s * 0.6, cy + 1);
  ctx.lineTo(cx - 1, cy + 1);
  ctx.lineTo(cx - 3, cy + s);
  ctx.lineTo(cx + s * 0.65, cy - 1);
  ctx.lineTo(cx + 1, cy - 1);
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}

function hatchSpan(ctx, x, y, w, h, fill = C.orangeSoft, hatchCol = 'rgba(194,65,12,0.26)', borderCol = C.orange, dash = null) {
  if (w <= 0 || h <= 0) return;
  withInternalRect(() => {
    ctx.save();
    if (fill) { ctx.fillStyle = fill; ctx.fillRect(x, y, w, h); }
    ctx.beginPath();
    ctx.rect(x, y, w, h);
    ctx.clip();
    ctx.strokeStyle = hatchCol;
    ctx.lineWidth = 1.1;
    for (let d = -h; d < w + h; d += 7) {
      ctx.beginPath();
      ctx.moveTo(x + d, y);
      ctx.lineTo(x + d + h, y + h);
      ctx.stroke();
    }
    ctx.restore();
    if (borderCol) {
      ctx.save();
      if (dash) ctx.setLineDash(dash);
      ctx.strokeStyle = borderCol;
      ctx.lineWidth = 1.2;
      ctx.strokeRect(x, y, w, h);
      ctx.restore();
    }
  });
}

function slotTape(ctx, x, y, slots, h = 24, gap = 2) {
  if (h > 28) throw new Error('[ZERO-BOX-GATE] slotTape height must be <= 28px to prevent box cards');
  if (!Array.isArray(slots) || slots.length === 0) return [];
  const maxAllowedW = slots.length === 1 ? 112 : 136;
  let curX = x;
  const centers = [];
  for (const s of slots) {
    const w = s.w || 46;
    if (w > maxAllowedW) {
      throw new Error(
        `[ZERO-BOX-GATE] Disguised wide pill-box in slotTape (w=${w}px > ${maxAllowedW}px limit for ${slots.length}-slot tape). ` +
        `slotTape is ONLY for multi-slot memory/token tapes. Use genuine geometric primitives instead.`
      );
    }
    withInternalRect(() => {
      ctx.save();
      if (s.hatch) {
        hatchSpan(ctx, curX, y, w, h, s.fill || C.redSoft, 'rgba(185,28,28,0.24)', s.stroke || C.red, s.dash || [3, 2]);
      } else {
        ctx.beginPath();
        ctx.roundRect(curX, y, w, h, 4);
        ctx.fillStyle = s.fill || C.subtle;
        ctx.fill();
        if (s.stroke) {
          if (s.dash) ctx.setLineDash(s.dash);
          ctx.strokeStyle = s.stroke;
          ctx.lineWidth = s.lw || 1.3;
          ctx.stroke();
        }
      }
      ctx.restore();
    });
    if (s.text) {
      lbl(ctx, s.text, curX + w / 2, y + h / 2, s.sz || 8.6, s.col || C.ink, '700', 'center', s.mono !== false);
    }
    if (s.top) {
      lbl(ctx, s.top, curX + w / 2, y - 9, 8.2, s.topCol || C.muted, '600', 'center', false);
    }
    if (s.bot) {
      lbl(ctx, s.bot, curX + w / 2, y + h + 10, 8.2, s.botCol || C.muted, '600', 'center', false);
    }
    centers.push({ x: curX + w / 2, y: y + h / 2, left: curX, right: curX + w, top: y, bot: y + h });
    curX += w + gap;
  }
  return centers;
}

function barSeg(ctx, x, y, w, h, fill, stroke = null, text = null, textCol = '#FFFFFF', r = 4, dash = null) {
  if (h > 24) throw new Error('[ZERO-BOX-GATE] barSeg height must be <= 24px to prevent box cards');
  if (w <= 0.5) return;
  withInternalRect(() => {
    ctx.save();
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, Math.min(r, h / 2, w / 2));
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) {
      if (dash) ctx.setLineDash(dash);
      ctx.strokeStyle = stroke;
      ctx.lineWidth = 1.3;
      ctx.stroke();
    }
    ctx.restore();
  });
  if (text && w >= String(text).length * 5.2) {
    lbl(ctx, text, x + w / 2, y + h / 2, 8.8, textCol, '700', 'center', false);
  }
}

function timeRuler(ctx, x0, x1, y, ticks, unitLabel = null) {
  line(ctx, x0, y, x1, y, C.slate, 1.3);
  arrowHead(ctx, x1 + 3, y, 0, C.slate, 5.5);
  for (const t of ticks) {
    const frac = t.p !== undefined ? t.p : (t.pos !== undefined ? t.pos : 0);
    const tx = x0 + (x1 - x0) * frac;
    line(ctx, tx, y - 4, tx, y + 4, C.slate, 1.1);
    if (t.label) lbl(ctx, t.label, tx, y + 13, 8.5, C.muted, '600', 'center', true);
  }
  if (unitLabel) lbl(ctx, unitLabel, x1 + 10, y, 8.5, C.muted, '600', 'left', false);
}

function sankeyRibbon(ctx, x1, y1Center, h1, x2, y2Center, h2, fill, stroke = null) {
  const cx = (x1 + x2) / 2;
  ctx.save();
  ctx.beginPath();
  ctx.moveTo(x1, y1Center - h1 / 2);
  ctx.bezierCurveTo(cx, y1Center - h1 / 2, cx, y2Center - h2 / 2, x2, y2Center - h2 / 2);
  ctx.lineTo(x2, y2Center + h2 / 2);
  ctx.bezierCurveTo(cx, y2Center + h2 / 2, cx, y1Center + h1 / 2, x1, y1Center + h1 / 2);
  ctx.closePath();
  ctx.fillStyle = fill;
  ctx.fill();
  if (stroke) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = 1.3;
    ctx.beginPath();
    ctx.moveTo(x1, y1Center - h1 / 2);
    ctx.bezierCurveTo(cx, y1Center - h1 / 2, cx, y2Center - h2 / 2, x2, y2Center - h2 / 2);
    ctx.moveTo(x1, y1Center + h1 / 2);
    ctx.bezierCurveTo(cx, y1Center + h1 / 2, cx, y2Center + h2 / 2, x2, y2Center + h2 / 2);
    ctx.stroke();
  }
  ctx.restore();
}

function sieveGate(ctx, x, yTop, yBot, col = C.blue, slots = 6) {
  const totalH = yBot - yTop;
  const seg = totalH / (slots * 2 - 1);
  ctx.save();
  ctx.strokeStyle = col;
  ctx.lineWidth = 4;
  ctx.lineCap = 'butt';
  for (let i = 0; i < slots; i++) {
    const sy = yTop + i * 2 * seg;
    ctx.beginPath();
    ctx.moveTo(x, sy);
    ctx.lineTo(x, sy + seg);
    ctx.stroke();
  }
  ctx.restore();
}

function cylinder(ctx, cx, cy, rx, h, fill, stroke, labelTop = null, labelMid = null, col = C.ink) {
  const ry = Math.min(8, rx * 0.28);
  const topY = cy - h / 2;
  const botY = cy + h / 2;
  ctx.save();
  ctx.beginPath();
  ctx.moveTo(cx - rx, topY);
  ctx.lineTo(cx - rx, botY);
  ctx.ellipse(cx, botY, rx, ry, 0, Math.PI, 0, true);
  ctx.lineTo(cx + rx, topY);
  ctx.closePath();
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.strokeStyle = stroke;
  ctx.lineWidth = 1.4;
  ctx.stroke();
  ctx.beginPath();
  ctx.ellipse(cx, topY, rx, ry, 0, 0, Math.PI * 2);
  ctx.fillStyle = '#FFFFFF';
  ctx.fill();
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.strokeStyle = stroke;
  ctx.stroke();
  ctx.restore();
  if (labelTop && labelMid) {
    const subCol = col === '#FFFFFF' ? '#DBEAFE' : C.muted;
    lbl(ctx, labelTop, cx, cy - 4, 8.8, col, '700', 'center', true);
    lbl(ctx, labelMid, cx, cy + 8, 8.2, subCol, '600', 'center', false);
  } else if (labelTop) {
    lbl(ctx, labelTop, cx, cy + 2, 9.0, col, '700', 'center', false);
  }
}

function xyAxes(ctx, ox, oy, w, h, xTitle = null, yTitle = null) {
  line(ctx, ox, oy, ox + w, oy, C.slate, 1.5);
  arrowHead(ctx, ox + w + 3, oy, 0, C.slate, 5.8);
  line(ctx, ox, oy, ox, oy - h, C.slate, 1.5);
  arrowHead(ctx, ox, oy - h - 3, -Math.PI / 2, C.slate, 5.8);
  if (xTitle) lbl(ctx, xTitle, ox + w, oy + 26, 9.0, C.slate, '700', 'right');
  if (yTitle) lbl(ctx, yTitle, ox + 6, oy - h + 2, 9.2, C.slate, '700', 'left');
}

function polyline(ctx, pts, col = C.blue, lw = 2.2, dash = null) {
  if (pts.length < 2) return;
  ctx.save();
  if (dash) ctx.setLineDash(dash);
  ctx.strokeStyle = col;
  ctx.lineWidth = lw;
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(pts[0][0], pts[0][1]);
  for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
  ctx.stroke();
  ctx.restore();
}

function polyArea(ctx, pts, baseY, fill = C.blueAlpha) {
  if (pts.length < 2) return;
  ctx.save();
  ctx.fillStyle = fill;
  ctx.beginPath();
  ctx.moveTo(pts[0][0], baseY);
  for (const [px, py] of pts) ctx.lineTo(px, py);
  ctx.lineTo(pts[pts.length - 1][0], baseY);
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}

function verticalPillar(ctx, x, baseY, w, segments, strokeCol = C.slate) {
  if (w > 76) throw new Error('[ZERO-BOX-GATE] verticalPillar width must be <= 76px (proportional chart pillar, not a card)');
  let curY = baseY;
  let totalH = 0;
  withInternalRect(() => {
    for (const seg of segments) {
      if (seg.h <= 0) continue;
      ctx.fillStyle = seg.fill;
      ctx.fillRect(x, curY - seg.h, w, seg.h);
      curY -= seg.h;
      totalH += seg.h;
    }
    if (totalH > 0 && strokeCol) {
      ctx.strokeStyle = strokeCol;
      ctx.lineWidth = 1.2;
      ctx.strokeRect(x, baseY - totalH, w, totalH);
    }
  });
  return baseY - totalH;
}

function unitDieGrid(ctx, x, y, cols, rows, cellSz, gap, colorFn) {
  if (cellSz > 24) throw new Error('[ZERO-BOX-GATE] unitDieGrid cellSz must be <= 24px');
  withInternalRect(() => {
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const idx = r * cols + c;
        const st = colorFn(idx, r, c);
        const cx = x + c * (cellSz + gap);
        const cy = y + r * (cellSz + gap);
        ctx.save();
        ctx.beginPath();
        ctx.roundRect(cx, cy, cellSz, cellSz, 2.2);
        ctx.fillStyle = st.fill;
        ctx.fill();
        if (st.stroke) {
          ctx.strokeStyle = st.stroke;
          ctx.lineWidth = 0.9;
          ctx.stroke();
        }
        ctx.restore();
      }
    }
  });
}

function pipeCutaway(ctx, x1, x2, cy, innerH, fluidFill = null, wallCol = C.slate) {
  const topY = cy - innerH / 2;
  const botY = cy + innerH / 2;
  if (fluidFill) {
    withInternalRect(() => {
      ctx.save();
      ctx.fillStyle = fluidFill;
      ctx.fillRect(x1, topY + 2, x2 - x1, innerH - 4);
      ctx.restore();
    });
  }
  line(ctx, x1, topY, x2, topY, wallCol, 2.6);
  line(ctx, x1, botY, x2, botY, wallCol, 2.6);
}

function ringArc(ctx, cx, cy, rOuter, rInner, aStart, aEnd, fill, stroke = null) {
  ctx.save();
  ctx.beginPath();
  ctx.arc(cx, cy, rOuter, aStart, aEnd, false);
  ctx.arc(cx, cy, rInner, aEnd, aStart, true);
  ctx.closePath();
  ctx.fillStyle = fill;
  ctx.fill();
  if (stroke) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = 1.2;
    ctx.stroke();
  }
  ctx.restore();
}

function curlyBracketH(ctx, x1, x2, y, dir = -1, col = C.slate, label = null) {
  const mid = (x1 + x2) / 2;
  const h = 6 * dir;
  ctx.save();
  ctx.strokeStyle = col;
  ctx.lineWidth = 1.3;
  ctx.beginPath();
  ctx.moveTo(x1, y);
  ctx.lineTo(x1, y + h);
  ctx.lineTo(x2, y + h);
  ctx.lineTo(x2, y);
  ctx.moveTo(mid, y + h);
  ctx.lineTo(mid, y + h * 1.7);
  ctx.stroke();
  ctx.restore();
  if (label) {
    lbl(ctx, label, mid, y + h * 2.9, 8.8, col, '700', 'center');
  }
}

// Chapter-10 Isomorphic Primitive 1: Shaded Heatmap / Matrix Table (cellW <= 68, cellH <= 26)
function heatmapGrid(ctx, x, y, rows, cols, cellW, cellH, cellFn, rowLabels = [], colLabels = [], gap = 3) {
  if (cellW > 68 || cellH > 26) {
    throw new Error(`[ZERO-BOX-GATE] heatmapGrid cell (${cellW}x${cellH}) must be <= 68x26px`);
  }
  for (let c = 0; c < colLabels.length; c++) {
    if (colLabels[c]) {
      lbl(ctx, colLabels[c], x + c * (cellW + gap) + cellW / 2, y - 11, 8.2, C.muted, '600', 'center');
    }
  }
  for (let r = 0; r < rows; r++) {
    if (rowLabels[r]) {
      lbl(ctx, rowLabels[r], x - 8, y + r * (cellH + gap) + cellH / 2, 8.5, C.slate, '700', 'right');
    }
    for (let c = 0; c < cols; c++) {
      const st = cellFn(r, c) || {};
      const cx = x + c * (cellW + gap);
      const cy = y + r * (cellH + gap);
      withInternalRect(() => {
        ctx.save();
        ctx.beginPath();
        ctx.roundRect(cx, cy, cellW, cellH, 3.5);
        ctx.fillStyle = st.fill || C.subtle;
        ctx.fill();
        if (st.stroke) {
          ctx.strokeStyle = st.stroke;
          ctx.lineWidth = st.lw || 1.1;
          ctx.stroke();
        }
        ctx.restore();
      });
      if (st.text !== undefined && st.text !== null && st.text !== '') {
        lbl(ctx, String(st.text), cx + cellW / 2, cy + cellH / 2, 8.5, st.col || C.ink, '700', 'center', st.mono !== false);
      }
    }
  }
}

// Chapter-10 Isomorphic Primitive 2: Lower-Triangular Causal / DAG Dependency Matrix with Hatched Upper Mask
function lowerTriMatrix(ctx, x, y, n, cellSz, labels = [], weightFn = null, gap = 3) {
  if (cellSz > 34) throw new Error('[ZERO-BOX-GATE] lowerTriMatrix cellSz must be <= 34px');
  for (let i = 0; i < n; i++) {
    if (labels[i]) {
      lbl(ctx, labels[i], x + i * (cellSz + gap) + cellSz / 2, y - 10, 8.2, C.muted, '600', 'center');
      lbl(ctx, labels[i], x - 7, y + i * (cellSz + gap) + cellSz / 2, 8.2, C.slate, '600', 'right');
    }
    for (let j = 0; j < n; j++) {
      const cx = x + j * (cellSz + gap);
      const cy = y + i * (cellSz + gap);
      if (j > i) {
        hatchSpan(ctx, cx, cy, cellSz, cellSz, C.orangeSoft, 'rgba(194,65,12,0.28)', C.orange, null);
      } else {
        const w = weightFn ? Math.max(0, Math.min(1, weightFn(i, j))) : (i === j ? 0.85 : 0.4);
        const alpha = (0.12 + 0.78 * w).toFixed(2);
        withInternalRect(() => {
          ctx.save();
          ctx.beginPath();
          ctx.roundRect(cx, cy, cellSz, cellSz, 3);
          ctx.fillStyle = `rgba(29,78,216,${alpha})`;
          ctx.fill();
          ctx.strokeStyle = C.blue;
          ctx.lineWidth = 0.9;
          ctx.stroke();
          ctx.restore();
        });
      }
    }
  }
}

// Chapter-10 Isomorphic Primitive 3: 2D Orthogonal Vector Field with Optional Pull/Rotation Arc
function vectorField2D(ctx, ox, oy, w, h, xTitle, yTitle, vectors, pullArc = null) {
  xyAxes(ctx, ox, oy, w, h, xTitle, yTitle);
  for (const v of vectors) {
    const tx = ox + v.dx;
    const ty = oy - v.dy;
    ray(ctx, ox, oy, tx, ty, v.col || C.blue, v.lw || 2.1, v.dash || null);
    if (v.label) {
      lbl(ctx, v.label, tx + (v.lx || 6), ty + (v.ly || -6), 8.6, v.col || C.blue, '700', v.align || 'left');
    }
  }
  if (pullArc) {
    const r = pullArc.r || 64;
    ctx.save();
    ctx.setLineDash([3, 3]);
    ctx.strokeStyle = pullArc.col || C.blue;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.arc(ox, oy, r, -pullArc.fromAngle, -pullArc.toAngle, pullArc.toAngle > pullArc.fromAngle);
    ctx.stroke();
    ctx.restore();
  }
}

// Chapter-10 Isomorphic Primitive 4: Polar Clock / Phase / Ring-Hash Dial
function polarDial(ctx, cx, cy, r, hands = [], sector = null, topTitle = null) {
  circleNode(ctx, cx, cy, r, C.paper, C.border, null, null, C.ink, 1.4);
  if (sector) {
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.arc(cx, cy, r - 2, sector.a1, sector.a2, false);
    ctx.closePath();
    ctx.fillStyle = sector.fill || C.blueAlpha;
    ctx.fill();
    ctx.restore();
  }
  for (let k = 0; k < 12; k++) {
    const a = (k * Math.PI) / 6;
    line(ctx, cx + (r - 5) * Math.cos(a), cy + (r - 5) * Math.sin(a), cx + r * Math.cos(a), cy + r * Math.sin(a), C.border, 1.0);
  }
  for (const h of hands) {
    const tx = cx + (r - 7) * Math.cos(h.angle);
    const ty = cy + (r - 7) * Math.sin(h.angle);
    ray(ctx, cx, cy, tx, ty, h.col || C.blue, h.lw || 2.0);
    if (h.label) {
      const lx = cx + (r + 16) * Math.cos(h.angle);
      const ly = cy + (r + 14) * Math.sin(h.angle);
      lbl(ctx, h.label, lx, ly, 8.4, h.col || C.blue, '700', 'center');
    }
  }
  dot(ctx, cx, cy, 3.2, C.slate);
  if (topTitle) lbl(ctx, topTitle, cx, cy - r - 14, 8.8, C.ink, '700', 'center');
}

// Chapter-10/02 Isomorphic Primitive 5: Distributed Spacetime Lamport Message Ladder
function spacetimeLadder(ctx, x0, x1, lanes, rungs) {
  const laneY = {};
  for (const ln of lanes) {
    laneY[ln.id] = ln.y;
    lbl(ctx, ln.label, x0 - 10, ln.y, 8.6, ln.col || C.ink, '700', 'right');
    line(ctx, x0, ln.y, x1, ln.y, C.border, 1.2, [4, 3]);
  }
  for (const rg of rungs) {
    const y1 = laneY[rg.from], y2 = laneY[rg.to];
    const rx1 = x0 + (x1 - x0) * rg.p1;
    const rx2 = x0 + (x1 - x0) * rg.p2;
    if (rg.blocked) {
      brokenRay(ctx, rx1, y1, rx2, y2, rg.breakT || 0.65, rg.col || C.red, 1.9, rg.label || null);
    } else {
      ray(ctx, rx1, y1, rx2, y2, rg.col || C.blue, 1.9, rg.dash || null, rg.label || null, rg.labelOffset || -8);
    }
    dot(ctx, rx1, y1, 3.2, rg.col || C.blue);
    if (!rg.blocked) dot(ctx, rx2, y2, 3.2, rg.col || C.blue);
  }
}

function savePng(outDir, list, filename, canvas) {
  fs.mkdirSync(outDir, { recursive: true });
  fs.writeFileSync(path.join(outDir, filename), canvas.toBuffer('image/png'));
  list.push({ filename, canvas });
}

function writeContactSheet(outDir, savedList, sheetName) {
  const SW = 1960;
  let totalH = 30;
  savedList.forEach((p) => { totalH += p.canvas.height + 52; });
  const sheet = createCanvas(SW, totalH);
  const sctx = sheet.getContext('2d');
  sctx.fillStyle = '#CBD5E1';
  sctx.fillRect(0, 0, SW, totalH);
  let cy = 18;
  savedList.forEach((p) => {
    sctx.font = `700 22px ${MONO}`;
    sctx.fillStyle = '#0F172A';
    sctx.fillText(p.filename, 24, cy + 16);
    sctx.drawImage(p.canvas, 20, cy + 26);
    cy += p.canvas.height + 52;
  });
  fs.writeFileSync(path.join(outDir, sheetName), sheet.toBuffer('image/png'));
  console.log('Saved contact sheet:', sheetName);
}

module.exports = {
  C, SANS, MONO, createCanvas, checkStr, makeCanvas, title, lbl, leaderCallout,
  line, dividerV, dividerH, dot, circleNode, arrowHead, ray, brokenRay, bezierArc,
  crossMark, boltMark, hatchSpan, slotTape, barSeg, timeRuler, sankeyRibbon,
  sieveGate, cylinder, xyAxes, polyline, polyArea, verticalPillar, unitDieGrid,
  pipeCutaway, ringArc, curlyBracketH, heatmapGrid, lowerTriMatrix, vectorField2D,
  polarDial, spacetimeLadder, savePng, writeContactSheet
};
