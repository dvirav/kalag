import type {
  Absence, Draw, DrawSummary, ImportResult, Person, Roster, Sector, SectorSetting, Stats, Team, Assignment, AppSettings, ImportantArea,
} from "./types";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function req<T>(method: string, url: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch("/api" + url, {
      method,
      credentials: "same-origin",
      headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, "אין חיבור לשרת. בדוק קליטה ונסה שוב.");
  }
  if (res.status === 401 && !url.startsWith("/auth")) {
    window.dispatchEvent(new Event("misdar:unauthorized"));
  }
  if (!res.ok) {
    let msg = `שגיאה ${res.status}`;
    try {
      const data = await res.json();
      if (typeof data.detail === "string") msg = data.detail;
      else if (Array.isArray(data.detail) && data.detail[0]?.msg) msg = String(data.detail[0].msg).replace(/^Value error, /, "");
    } catch { /* לא JSON */ }
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  me: () => req<{ editor: boolean }>("GET", "/me"),
  login: (code: string) => req<{ editor: boolean }>("POST", "/auth", { code }),
  logout: () => req<{ editor: boolean }>("POST", "/logout"),
  revokeOthers: () => req<{ editor: boolean }>("POST", "/auth/revoke-others"),

  roster: () => req<Roster>("GET", "/roster"),
  importRoster: (text: string, deactivate_missing: boolean, dryRun: boolean) =>
    req<ImportResult>("PUT", `/roster/import${dryRun ? "?dry_run=1" : ""}`, { text, deactivate_missing }),
  putSettings: (s: Partial<AppSettings>) => req<AppSettings>("PUT", "/settings", s),

  createNamed: (kind: "teams" | "rooms", name: string) => req<Team>("POST", `/${kind}`, { name }),
  renameNamed: (kind: "teams" | "rooms", id: number, name: string) => req<Team>("PATCH", `/${kind}/${id}`, { name }),
  setRoomGirls: (id: number, name: string, girls: boolean) => req<Team>("PATCH", `/rooms/${id}`, { name, girls }),
  deleteNamed: (kind: "teams" | "rooms", id: number) => req<{ deleted: boolean }>("DELETE", `/${kind}/${id}`),
  reorder: (kind: "teams" | "rooms" | "sectors", ids: number[]) => req<{ ok: boolean }>("PUT", `/${kind}/order`, { ids }),

  createPerson: (p: Omit<Person, "id">) => req<Person>("POST", "/people", p),
  updatePerson: (id: number, p: Partial<Omit<Person, "id">>) => req<Person>("PATCH", `/people/${id}`, p),
  deletePerson: (id: number) => req<{ deleted: boolean; deactivated?: boolean }>("DELETE", `/people/${id}`),

  createSector: (s: Partial<Sector>) => req<Sector>("POST", "/sectors", s),
  updateSector: (id: number, s: Partial<Sector>) => req<Sector>("PATCH", `/sectors/${id}`, s),
  deleteSector: (id: number) => req<{ deleted: boolean; disabled?: boolean }>("DELETE", `/sectors/${id}`),
  saveSectorDefaults: (s: SectorSetting[]) => req<Sector[]>("PUT", "/sectors/defaults", s),

  createDraw: (body: { target_date: string; target_time?: string | null; sectors: SectorSetting[]; absences: Absence[]; seed?: number }) =>
    req<Draw>("POST", "/draws", body),
  redraw: (id: number, body: { sectors?: SectorSetting[]; absences?: Absence[]; keep_locks?: boolean }) =>
    req<Draw>("POST", `/draws/${id}/redraw`, body),
  putState: (id: number, assignments: Assignment[], absences?: Absence[]) =>
    req<Draw>("PUT", `/draws/${id}/state`, { assignments, absences }),
  patchDraw: (id: number, body: { status?: "draft" | "final"; published?: boolean; note?: string; target_date?: string; target_time?: string }) =>
    req<Draw>("PATCH", `/draws/${id}`, body),
  getDraw: (id: number) => req<Draw>("GET", `/draws/${id}`),
  listDraws: () => req<DrawSummary[]>("GET", "/draws"),
  deleteDraw: (id: number) => req<{ deleted: boolean }>("DELETE", `/draws/${id}`),
  rotateToken: (id: number) => req<Draw>("POST", `/draws/${id}/rotate-token`),
  stats: () => req<Stats>("GET", "/stats"),
  share: (token: string) => req<Draw>("GET", `/share/${encodeURIComponent(token)}`),
  publicLatest: () => req<Draw>("GET", "/public/latest"),
  important: () => req<ImportantArea[]>("GET", "/public/important"),
  putImportant: (key: string, text: string) => req<ImportantArea>("PUT", `/important/${encodeURIComponent(key)}`, { text }),
  /** נקודות בדגשים — לכולם, גם בלי קוד */
  addPoint: (key: string, text: string, section: string | null, index?: number) =>
    req<ImportantArea>("POST", `/public/important/${encodeURIComponent(key)}/points`, { text, section, index }),
  removePoint: (key: string, text: string, section: string | null) =>
    req<ImportantArea>("POST", `/public/important/${encodeURIComponent(key)}/points/remove`, { text, section }),
};
