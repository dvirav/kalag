/** ייצוא השיבוץ לתמונות לוואטסאפ — ציור ישיר על canvas (בלי html2canvas).
 *  רוחב 1080, רקע לבן קבוע (נראה אותו דבר גם במצב כהה), RTL.
 *  מעל ~1700px מחלקים לשתי תמונות מאוזנות, בגבול בין גזרות. */

import { iconPath } from "./icons";
import type { Draw } from "./types";
import { absencesByReason, tileColor, titleDate, unitsWithPeople, type NameInfo } from "./util";

const W = 1080;
const PAD = 52;
const MAX_H = 1700;
const FONT = 'Rubik, Heebo, "Arial Hebrew", Arial, sans-serif';
const C = {
  ink: "#0b1020",
  muted: "#5b6685",
  chip: "#eef1f8",
  yellow: "#ffd43b",
  yellowInk: "#2a2100",
  red: "#c62828",
  redBg: "#fde2e2",
  line: "#e3e7f1",
  accent: "#1d4ed8",
};
const CHIP_H = 62;
const CHIP_GAP = 12;
const CHIP_PX = 20;
const CHIP_FS = 34;
const SUB_FS = 24;
const LABEL_W = 170;

type ChipKind = "normal" | "stander" | "missing";
interface Chip { text: string; sub?: string; kind: ChipKind }
interface Block { h: number; draw: (ctx: CanvasRenderingContext2D, y: number) => void; split?: boolean }

function font(weight: number, size: number) {
  return `${weight} ${size}px ${FONT}`;
}

function rr(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  // roundRect ידני — ctx.roundRect לא קיים ב-iOS 15
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + w - r, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r);
  ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

function chipText(c: Chip) {
  return c.kind === "stander" ? `${c.text} · עומד` : c.text;
}

function chipWidth(ctx: CanvasRenderingContext2D, c: Chip) {
  ctx.font = font(c.kind === "normal" ? 400 : 700, CHIP_FS);
  let w = ctx.measureText(chipText(c)).width + CHIP_PX * 2;
  if (c.sub) {
    ctx.font = font(400, SUB_FS);
    w += ctx.measureText(c.sub).width + 10;
  }
  return Math.ceil(w);
}

/** עוטף צ'יפים לשורות ברוחב נתון */
function wrap(ctx: CanvasRenderingContext2D, chips: Chip[], maxW: number): { c: Chip; w: number }[][] {
  const rows: { c: Chip; w: number }[][] = [[]];
  let used = 0;
  for (const c of chips) {
    const w = Math.min(chipWidth(ctx, c), maxW);
    if (used > 0 && used + CHIP_GAP + w > maxW) {
      rows.push([]);
      used = 0;
    }
    rows[rows.length - 1].push({ c, w });
    used += (used ? CHIP_GAP : 0) + w;
  }
  return rows.filter((r) => r.length);
}

function rowsHeight(n: number) {
  return n ? n * CHIP_H + (n - 1) * CHIP_GAP : 0;
}

/** מצייר שורות צ'יפים מימין לשמאל. right = הקצה הימני. */
function drawRows(ctx: CanvasRenderingContext2D, rows: { c: Chip; w: number }[][], right: number, y: number) {
  rows.forEach((row, i) => {
    let x = right;
    const top = y + i * (CHIP_H + CHIP_GAP);
    for (const { c, w } of row) {
      const left = x - w;
      rr(ctx, left, top, w, CHIP_H, 14);
      ctx.fillStyle = c.kind === "stander" ? C.yellow : c.kind === "missing" ? C.redBg : C.chip;
      ctx.fill();
      ctx.textBaseline = "middle";
      ctx.textAlign = "right";
      ctx.direction = "rtl";
      ctx.font = font(c.kind === "normal" ? 400 : 700, CHIP_FS);
      ctx.fillStyle = c.kind === "stander" ? C.yellowInk : c.kind === "missing" ? C.red : C.ink;
      const t = chipText(c);
      ctx.fillText(t, x - CHIP_PX, top + CHIP_H / 2 + 1);
      if (c.sub) {
        const tw = ctx.measureText(t).width;
        ctx.font = font(400, SUB_FS);
        ctx.fillStyle = c.kind === "stander" ? "#6b5a00" : C.muted;
        ctx.fillText(c.sub, x - CHIP_PX - tw - 10, top + CHIP_H / 2 + 2);
      }
      x = left - CHIP_GAP;
    }
  });
}

function drawIcon(ctx: CanvasRenderingContext2D, name: string, x: number, y: number, size: number) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(size / 24, size / 24);
  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = 2.2;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  try {
    ctx.stroke(new Path2D(iconPath(name)));
  } catch {
    /* Path2D לא נתמך — בלי אייקון */
  }
  ctx.restore();
}

function sectionTitle(ctx: CanvasRenderingContext2D, y: number, text: string, color?: string, icon?: string, count?: string) {
  const right = W - PAD;
  let x = right;
  if (color) {
    rr(ctx, right - 56, y, 56, 56, 14);
    ctx.fillStyle = color;
    ctx.fill();
    if (icon) drawIcon(ctx, icon, right - 56 + 12, y + 12, 32);
    x = right - 56 - 16;
  }
  ctx.direction = "rtl";
  ctx.textAlign = "right";
  ctx.textBaseline = "middle";
  ctx.font = font(800, 42);
  ctx.fillStyle = C.ink;
  ctx.fillText(text, x, y + 30);
  if (count) {
    const tw = ctx.measureText(text).width;
    ctx.font = font(400, 34);
    ctx.fillStyle = C.muted;
    ctx.fillText(count, x - tw - 14, y + 31);
  }
}

const TITLE_H = 56;
const AFTER_TITLE = 22;
const BLOCK_GAP = 44;

function buildBlocks(ctx: CanvasRenderingContext2D, draw: Draw, info: NameInfo): Block[] {
  const blocks: Block[] = [];
  const inner = W - PAD * 2;

  for (const s of draw.sectors) {
    const units = unitsWithPeople(draw, s).filter((u) => u.people.length || u.missing);
    if (!units.length) continue;
    const color = tileColor(s.color);
    const multi = s.unit_keys.length > 1;
    const unitRows = units.map((u) => {
      const chips: Chip[] = u.people
        .slice()
        .sort((a, b) => Number(b.is_stander) - Number(a.is_stander))
        .map((a) => ({
          text: info.name(a.person_id),
          sub: s.scope === "all" ? info.team(a.person_id) ?? undefined : undefined,
          kind: a.is_stander ? "stander" : "normal",
        }));
      if (u.missing) chips.push({ text: `חסר ${u.missing}`, kind: "missing" });
      const rows = wrap(ctx, chips, multi ? inner - LABEL_W : inner);
      return { label: u.label, rows, h: rowsHeight(rows.length) };
    });
    const bodyH = unitRows.reduce((n, u) => n + u.h, 0) + (unitRows.length - 1) * 16;
    blocks.push({
      h: TITLE_H + AFTER_TITLE + bodyH,
      split: true,
      draw: (c, y) => {
        sectionTitle(c, y, s.name, color, s.icon);
        let yy = y + TITLE_H + AFTER_TITLE;
        for (const u of unitRows) {
          if (multi) {
            c.direction = "rtl";
            c.textAlign = "right";
            c.textBaseline = "middle";
            c.font = font(500, 30);
            c.fillStyle = C.muted;
            c.fillText(u.label ?? "", W - PAD, yy + CHIP_H / 2);
            drawRows(c, u.rows, W - PAD - LABEL_W, yy);
          } else {
            drawRows(c, u.rows, W - PAD, yy);
          }
          yy += u.h + 16;
        }
      },
    });
  }

  const listBlock = (title: string, ids: number[], withTeam: boolean) => {
    const rows = wrap(ctx, ids.map((id) => ({ text: info.name(id), sub: withTeam ? info.team(id) ?? undefined : undefined, kind: "normal" as const })), inner);
    blocks.push({
      h: TITLE_H + AFTER_TITLE + rowsHeight(rows.length),
      draw: (c, y) => {
        sectionTitle(c, y, title, undefined, undefined, `· ${ids.length}`);
        drawRows(c, rows, W - PAD, y + TITLE_H + AFTER_TITLE);
      },
    });
  };
  if (draw.free.length) listBlock("פנויים", draw.free, true);
  const absences = absencesByReason(draw);
  if (absences.length) {
    // "לא משתתפים" כבלוק אחד: שורה לכל סיבה
    const parts = absences.map(([reason, ids]) => {
      ctx.font = font(700, 30);
      const lw = Math.max(LABEL_W, ctx.measureText(reason).width + 24);
      const rows = wrap(ctx, ids.map((id) => ({ text: info.name(id), kind: "normal" as const })), inner - lw);
      return { reason, lw, rows, h: rowsHeight(rows.length) };
    });
    blocks.push({
      h: TITLE_H + AFTER_TITLE + parts.reduce((n, p) => n + p.h, 0) + (parts.length - 1) * 16,
      draw: (c, y) => {
        sectionTitle(c, y, "לא משתתפים", undefined, undefined, `· ${draw.absences.length}`);
        let yy = y + TITLE_H + AFTER_TITLE;
        for (const p of parts) {
          c.direction = "rtl";
          c.textAlign = "right";
          c.textBaseline = "middle";
          c.font = font(700, 30);
          c.fillStyle = C.ink;
          c.fillText(p.reason, W - PAD, yy + CHIP_H / 2);
          drawRows(c, p.rows, W - PAD - p.lw, yy);
          yy += p.h + 16;
        }
      },
    });
  }
  return blocks;
}

const HEAD_H = 214;
const FOOT = 56;

function drawHeader(ctx: CanvasRenderingContext2D, draw: Draw, part: string) {
  ctx.fillStyle = C.accent;
  ctx.fillRect(0, 0, W, 14);
  ctx.direction = "rtl";
  ctx.textAlign = "right";
  ctx.textBaseline = "alphabetic";
  ctx.fillStyle = C.muted;
  ctx.font = font(500, 32);
  ctx.fillText("שיבוץ למסדר" + (draw.target_time ? ` · ${draw.target_time}` : "") + part, W - PAD, 80);
  ctx.fillStyle = C.ink;
  ctx.font = font(800, 64);
  ctx.fillText(titleDate(draw.target_date), W - PAD, 152);
  // מקרא עומד
  ctx.font = font(700, 26);
  const t = "צהוב = עומד";
  const tw = ctx.measureText(t).width;
  rr(ctx, PAD, 104, tw + 28, 46, 12);
  ctx.fillStyle = C.yellow;
  ctx.fill();
  ctx.fillStyle = C.yellowInk;
  ctx.textBaseline = "middle";
  ctx.fillText(t, PAD + tw + 14, 128);
}

function heightOf(blocks: Block[]) {
  return HEAD_H + blocks.reduce((n, b) => n + b.h, 0) + Math.max(0, blocks.length - 1) * BLOCK_GAP + FOOT;
}

/** מחלק לשתיים בגבול בין בלוקים, כך שהתמונה הגבוהה מבין השתיים נמוכה ככל האפשר */
function splitBlocks(blocks: Block[]): Block[][] {
  if (heightOf(blocks) <= MAX_H || blocks.length < 2) return [blocks];
  let best = 1;
  let bestMax = Infinity;
  for (let i = 1; i < blocks.length; i++) {
    const m = Math.max(heightOf(blocks.slice(0, i)), heightOf(blocks.slice(i)));
    if (m < bestMax) {
      bestMax = m;
      best = i;
    }
  }
  return [blocks.slice(0, best), blocks.slice(best)];
}

async function ensureFonts() {
  try {
    await Promise.all([
      document.fonts.load(font(400, 34)),
      document.fonts.load(font(700, 34)),
      document.fonts.load(font(800, 64)),
      document.fonts.load(font(500, 32)),
    ]);
    await document.fonts.ready;
  } catch {
    /* גופן מערכת */
  }
}

export interface RenderedImage { blob: Blob; url: string; width: number; height: number }

export async function renderDrawImages(draw: Draw, info: NameInfo): Promise<RenderedImage[]> {
  await ensureFonts();
  const measure = document.createElement("canvas").getContext("2d")!;
  const blocks = buildBlocks(measure, draw, info);
  const parts = splitBlocks(blocks);
  const out: RenderedImage[] = [];
  for (let i = 0; i < parts.length; i++) {
    const h = Math.ceil(heightOf(parts[i]));
    const canvas = document.createElement("canvas");
    canvas.width = W;
    canvas.height = h;
    const ctx = canvas.getContext("2d")!;
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, W, h);
    drawHeader(ctx, draw, parts.length > 1 ? ` · (${i + 1}/${parts.length})` : "");
    let y = HEAD_H;
    parts[i].forEach((b, k) => {
      if (k > 0) {
        ctx.fillStyle = C.line;
        ctx.fillRect(PAD, y - BLOCK_GAP / 2, W - PAD * 2, 2);
      }
      b.draw(ctx, y);
      y += b.h + BLOCK_GAP;
    });
    const blob = await new Promise<Blob>((res, rej) => canvas.toBlob((b) => (b ? res(b) : rej(new Error("toBlob"))), "image/png"));
    out.push({ blob, url: canvas.toDataURL("image/png"), width: W, height: h });
  }
  return out;
}
