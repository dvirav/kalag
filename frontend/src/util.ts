import type { Draw, DrawSector, Roster, Sector } from "./types";

// ------------------------------------------------------------------ תאריכים

const DAYS = ["ראשון", "שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת"];
const MONTHS = ["בינואר", "בפברואר", "במרץ", "באפריל", "במאי", "ביוני", "ביולי", "באוגוסט", "בספטמבר", "באוקטובר", "בנובמבר", "בדצמבר"];

/** "2026-12-20" → Date מקומי (לא UTC) */
export function parseDate(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function isoDate(d: Date): string {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

/** ברירת מחדל: היום עד 10:00, אחר כך מחר */
export function defaultDrawDate(now = new Date()): string {
  const d = new Date(now);
  if (d.getHours() >= 10) d.setDate(d.getDate() + 1);
  return isoDate(d);
}

export const weekday = (iso: string) => "יום " + DAYS[parseDate(iso).getDay()];
export const dayMonth = (iso: string) => {
  const d = parseDate(iso);
  return `${d.getDate()} ${MONTHS[d.getMonth()]}`;
};
export const shortDate = (iso: string) => {
  const d = parseDate(iso);
  return `${d.getDate()}.${d.getMonth() + 1}`;
};
/** "יום ראשון 20.12" */
export const titleDate = (iso: string) => `${weekday(iso)} ${shortDate(iso)}`;

// ------------------------------------------------------------------ צבעים

function hexToRgb(hex: string): [number, number, number] {
  const h = hex.replace("#", "");
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)) as [number, number, number];
}

function lum([r, g, b]: [number, number, number]) {
  const f = (c: number) => {
    c /= 255;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
}

/** צבע הגזרה, מוכהה עד שטקסט לבן עליו קריא (4.5:1). אותו צבע בכל מקום: לוח, תמונה, היסטוריה. */
export function tileColor(hex: string): string {
  if (!/^#[0-9a-fA-F]{6}$/.test(hex)) return "#1d4ed8";
  let rgb = hexToRgb(hex);
  for (let i = 0; i < 12 && 1.05 / (lum(rgb) + 0.05) < 4.5; i++) {
    rgb = rgb.map((c) => Math.round(c * 0.88)) as [number, number, number];
  }
  return "#" + rgb.map((c) => c.toString(16).padStart(2, "0")).join("");
}

// ------------------------------------------------------------------ גזרות

export function unitCount(s: Pick<Sector, "scope" | "units">, roster: Pick<Roster, "teams" | "rooms">): number {
  if (s.scope === "room") return roster.rooms.length;
  if (s.scope === "team") return roster.teams.length;
  return Math.max(1, s.units);
}

export function unitsLabel(s: Pick<Sector, "scope" | "units">, roster: Pick<Roster, "teams" | "rooms">): string {
  const n = unitCount(s, roster);
  if (s.scope === "room") return `×${n} חדרים`;
  if (s.scope === "team") return `×${n} צוותים`;
  return n > 1 ? `×${n}` : "";
}

// ------------------------------------------------------------------ טקסט לוואטסאפ

export interface NameInfo {
  name: (id: number) => string;
  team: (id: number) => string | null;
}

export function drawToText(draw: Draw, info: NameInfo): string {
  const lines: string[] = [];
  const time = draw.target_time ? ` · ${draw.target_time}` : "";
  lines.push(`*שיבוץ למסדר, ${titleDate(draw.target_date)}${time}*`, "");
  for (const s of draw.sectors) {
    const units = unitsWithPeople(draw, s);
    if (!units.some((u) => u.people.length || u.missing)) continue;
    lines.push(`*${s.name}*`);
    for (const u of units) {
      const names = u.people.map((a) => {
        const team = s.scope === "all" ? info.team(a.person_id) : null;
        return `${info.name(a.person_id)}${team ? ` (${team})` : ""}${a.is_stander ? " [עומד]" : ""}`;
      });
      if (u.missing) names.push(`[חסר ${u.missing}]`);
      lines.push((u.label ? `${u.label}: ` : "") + names.join(", "));
    }
    lines.push("");
  }
  if (draw.free.length) {
    lines.push("*פנויים*", draw.free.map(info.name).join(", "), "");
  }
  for (const [reason, ids] of absencesByReason(draw)) {
    lines.push(`*${reason}*`, ids.map(info.name).join(", "), "");
  }
  return lines.join("\n").trim() + "\n";
}

export function unitsWithPeople(draw: Draw, s: DrawSector) {
  return s.unit_keys.map(([key, label]) => {
    const people = draw.assignments.filter((a) => a.sector_id === s.id && a.unit_key === key);
    const sh = draw.shortages.find((x) => x.sector_id === s.id && x.unit_key === key);
    return { key, label, people, missing: sh ? sh.missing : 0 };
  });
}

export function absencesByReason(draw: Pick<Draw, "absences">): [string, number[]][] {
  const m = new Map<string, number[]>();
  for (const a of draw.absences) {
    if (!m.has(a.reason)) m.set(a.reason, []);
    m.get(a.reason)!.push(a.person_id);
  }
  return [...m.entries()];
}

// ------------------------------------------------------------------ לוח

export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // Safari ישן / http: textarea + execCommand
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    ta.setSelectionRange(0, text.length);
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch {
      ok = false;
    }
    ta.remove();
    return ok;
  }
}

export function loadLocal<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

export function saveLocal(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* מצב פרטי וכו' */
  }
}
