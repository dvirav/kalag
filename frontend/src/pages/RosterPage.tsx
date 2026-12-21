import { useState } from "react";
import { api } from "../api";
import { MenuButton } from "../components/Menu";
import { Icon, SECTOR_ICONS } from "../icons";
import { useApp } from "../store";
import type { Gender, ImportResult, Person, Scope, Sector } from "../types";
import { tileColor } from "../util";

type Tab = "people" | "import" | "units" | "sectors" | "settings";

export default function RosterPage() {
  const { roster } = useApp();
  const empty = roster!.people.length === 0;
  const [tab, setTab] = useState<Tab>(empty ? "import" : "people");
  const tabs: [Tab, string][] = [["people", "צוערים"], ["import", "ייבוא"], ["units", "צוותים וחדרים"], ["sectors", "גזרות"], ["settings", "הגדרות"]];

  return (
    <div className="page narrow">
      <div className="topbar"><h1>רשימה והגדרות</h1><MenuButton /></div>
      <div className="scroll">
        <div className="seg" role="tablist" style={{ minWidth: 520 }}>
          {tabs.map(([k, l]) => (
            <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l}</button>
          ))}
        </div>
      </div>
      {tab === "people" && <People />}
      {tab === "import" && <Import onDone={() => setTab("people")} />}
      {tab === "units" && (<><NamedList kind="teams" title="צוותים" /><NamedList kind="rooms" title="חדרים" /></>)}
      {tab === "sectors" && <Sectors />}
      {tab === "settings" && <SettingsTab />}
    </div>
  );
}

// ------------------------------------------------------------------ ייבוא

const STATUS: Record<string, string> = { new: "חדש", update: "עדכון", same: "ללא שינוי", error: "שגיאה", skip: "דילוג" };

function Import({ onDone }: { onDone: () => void }) {
  const { reloadRoster, toast } = useApp();
  const [text, setText] = useState("");
  const [deact, setDeact] = useState(false);
  const [preview, setPreview] = useState<ImportResult | null>(null);
  const [busy, setBusy] = useState(false);

  async function run(dry: boolean) {
    setBusy(true);
    try {
      const r = await api.importRoster(text, deact, dry);
      if (dry) setPreview(r);
      else {
        await reloadRoster();
        toast(`נשמר: ${r.counts.new ?? 0} חדשים, ${r.counts.update ?? 0} עודכנו`);
        setText("");
        setPreview(null);
        onDone();
      }
    } catch (e) {
      toast((e as Error).message, true);
    } finally {
      setBusy(false);
    }
  }

  const errors = preview?.counts.error ?? 0;
  return (
    <div className="card">
      <b>הדבק את הרשימה</b>
      <span className="hint">שורה לכל צוער: <b>שם, צוות, חדר</b>. אפשר להדביק ישר מאקסל (שלוש עמודות). רק שם פרטי או כינוי — בלי שמות משפחה ומספרים אישיים.</span>
      <textarea className="input" dir="rtl" value={text} onChange={(e) => { setText(e.target.value); setPreview(null); }}
        placeholder={"נועם, שביט, 110\nטל, ממן, 203"} aria-label="רשימת צוערים" />
      <label className="row small"><input type="checkbox" checked={deact} onChange={(e) => { setDeact(e.target.checked); setPreview(null); }} style={{ width: 22, height: 22 }} />
        סמן כלא פעילים את מי שלא מופיע ברשימה</label>
      <button className="btn" disabled={!text.trim() || busy} onClick={() => run(true)}>תצוגה מקדימה</button>
      {preview && (
        <>
          <div className="row small">
            {Object.entries(preview.counts).filter(([, n]) => n).map(([k, n]) => <span key={k} className="badge">{STATUS[k]}: {n}</span>)}
          </div>
          {preview.new_teams.length > 0 && <span className="small">צוותים חדשים: {preview.new_teams.join(", ")}</span>}
          {preview.new_rooms.length > 0 && <span className="small">חדרים חדשים: {preview.new_rooms.join(", ")}</span>}
          {preview.deactivated.length > 0 && <span className="small">יסומנו כלא פעילים: {preview.deactivated.join(", ")}</span>}
          <div className="scroll">
            <table className="t">
              <thead><tr><th>מצב</th><th>שורה</th><th>שם</th><th>צוות</th><th>חדר</th><th></th></tr></thead>
              <tbody>
                {preview.rows.map((r) => (
                  <tr key={r.line} className={"st-" + r.status}>
                    <td>{STATUS[r.status]}</td><td>{r.line}</td><td>{r.name ?? r.raw}</td><td>{r.team}</td><td>{r.room}</td><td className="small">{r.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {errors > 0 && <div className="warn"><Icon name="alert" size={20} />{errors} שורות עם שגיאה לא יישמרו. תקן ולחץ שוב על תצוגה מקדימה.</div>}
          <button className="btn primary big" disabled={busy} onClick={() => run(false)}>שמור</button>
        </>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ צוערים

function People() {
  const { roster, reloadRoster, toast } = useApp();
  const r = roster!;
  const [edit, setEdit] = useState<Person | "new" | null>(null);
  const [q, setQ] = useState("");
  const groups = [...r.teams.map((t) => ({ id: t.id as number | null, name: t.name })), { id: null, name: "בלי צוות" }]
    .map((g) => ({ ...g, people: r.people.filter((p) => p.team_id === g.id && p.display_name.includes(q.trim())) }))
    .filter((g) => g.people.length);
  const room = (id: number | null) => r.rooms.find((x) => x.id === id)?.name ?? "—";

  return (
    <>
      <div className="row">
        <input className="input grow" placeholder="חיפוש" value={q} onChange={(e) => setQ(e.target.value)} aria-label="חיפוש צוער" />
        <button className="btn primary" onClick={() => setEdit("new")}><Icon name="plus" size={18} />צוער</button>
      </div>
      <span className="hint">{r.people.filter((p) => p.active).length} פעילים מתוך {r.people.length}</span>
      {groups.map((g) => (
        <div key={String(g.id)} className="card" style={{ gap: 0 }}>
          <div className="card-title" style={{ paddingBottom: 6 }}>{g.name} <span className="muted">· {g.people.length}</span></div>
          {g.people.map((p) => (
            <button key={p.id} className="row" onClick={() => setEdit(p)}
              style={{ border: 0, background: "none", padding: "8px 0", borderTop: "1px solid var(--line)", justifyContent: "space-between", flexWrap: "nowrap", minHeight: 44, opacity: p.active ? 1 : 0.5 }}>
              <span>{p.display_name}{!p.active && " · לא פעיל"}</span>
              <span className="muted small">חדר {room(p.room_id)}</span>
            </button>
          ))}
        </div>
      ))}
      {edit && <PersonSheet person={edit === "new" ? null : edit} onClose={() => setEdit(null)} onSaved={async (msg) => { setEdit(null); await reloadRoster(); toast(msg); }} />}
    </>
  );
}

function PersonSheet({ person, onClose, onSaved }: { person: Person | null; onClose: () => void; onSaved: (msg: string) => void }) {
  const { roster, toast } = useApp();
  const r = roster!;
  const [name, setName] = useState(person?.display_name ?? "");
  const [team, setTeam] = useState<number | null>(person?.team_id ?? r.teams[0]?.id ?? null);
  const [room, setRoom] = useState<number | null>(person?.room_id ?? r.rooms[0]?.id ?? null);
  const [active, setActive] = useState(person?.active ?? true);

  async function save() {
    try {
      if (person) await api.updatePerson(person.id, { display_name: name, team_id: team, room_id: room, active });
      else await api.createPerson({ display_name: name, team_id: team, room_id: room, active });
      onSaved("נשמר");
    } catch (e) {
      toast((e as Error).message, true);
    }
  }
  async function remove() {
    if (!person || !window.confirm(`למחוק את ${person.display_name}?`)) return;
    try {
      const res = await api.deletePerson(person.id);
      onSaved(res.deleted ? "נמחק" : "יש לו היסטוריה, אז סומן כלא פעיל");
    } catch (e) {
      toast((e as Error).message, true);
    }
  }

  return (
    <div className="sheet-bg" onClick={onClose}>
      <div className="sheet" role="dialog" aria-label="עריכת צוער" onClick={(e) => e.stopPropagation()}>
        <h2 style={{ fontSize: 20 }}>{person ? "עריכת צוער" : "צוער חדש"}</h2>
        <label className="small" htmlFor="pn">שם תצוגה</label>
        <input id="pn" className="input" value={name} onChange={(e) => setName(e.target.value)} />
        <label className="small" htmlFor="pt">צוות</label>
        <select id="pt" className="input" value={team ?? ""} onChange={(e) => setTeam(e.target.value ? Number(e.target.value) : null)}>
          <option value="">—</option>
          {r.teams.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
        </select>
        <label className="small" htmlFor="pr">חדר</label>
        <select id="pr" className="input" value={room ?? ""} onChange={(e) => setRoom(e.target.value ? Number(e.target.value) : null)}>
          <option value="">—</option>
          {r.rooms.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
        </select>
        <label className="row"><input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} style={{ width: 22, height: 22 }} />פעיל (משתתף בהגרלות)</label>
        <button className="btn primary big" disabled={!name.trim()} onClick={save}>שמור</button>
        {person && <button className="btn danger" onClick={remove}><Icon name="trash" size={18} />מחק</button>}
        <button className="btn" onClick={onClose}>ביטול</button>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ צוותים / חדרים

function NamedList({ kind, title }: { kind: "teams" | "rooms"; title: string }) {
  const { roster, reloadRoster, toast } = useApp();
  const items = roster![kind];
  const [newName, setNewName] = useState("");

  async function act(fn: () => Promise<unknown>, msg?: string): Promise<boolean> {
    try {
      await fn();
      await reloadRoster();
      if (msg) toast(msg);
      return true;
    } catch (e) {
      toast((e as Error).message, true);
      return false;
    }
  }
  const move = (i: number, d: number) => {
    const ids = items.map((x) => x.id);
    [ids[i], ids[i + d]] = [ids[i + d], ids[i]];
    act(() => api.reorder(kind, ids));
  };

  return (
    <div className="card">
      <b>{title}</b>
      {items.map((it, i) => (
        <div key={it.id} className="row" style={{ flexWrap: "nowrap" }}>
          <input className="input grow" defaultValue={it.name} aria-label={`שם ${title}`}
            onBlur={(e) => e.target.value.trim() && e.target.value.trim() !== it.name && act(() => api.renameNamed(kind, it.id, e.target.value.trim()), "שונה")} />
          {kind === "rooms" && "girls" in it && (
            <button className={"girls-chip" + (it.girls ? " on" : "")} aria-pressed={it.girls}
              title="דיירות חדר בנות משובצות רק לגזרות 'רק בנות' (ולא ל'רק בנים')"
              onClick={() => act(() => api.setRoomGirls(it.id, it.name, !it.girls), it.girls ? `${it.name} כבר לא חדר בנות` : `${it.name} סומן כחדר בנות`)}>
              בנות
            </button>
          )}
          <button className="icon-btn" aria-label="למעלה" disabled={i === 0} onClick={() => move(i, -1)}><Icon name="up" size={18} /></button>
          <button className="icon-btn" aria-label="למטה" disabled={i === items.length - 1} onClick={() => move(i, 1)}><Icon name="down" size={18} /></button>
          <button className="icon-btn" aria-label="מחק" onClick={() => window.confirm(`למחוק את ${it.name}?`) && act(() => api.deleteNamed(kind, it.id), "נמחק")}><Icon name="trash" size={18} /></button>
        </div>
      ))}
      <div className="row" style={{ flexWrap: "nowrap" }}>
        <input className="input grow" placeholder="הוסף…" value={newName} onChange={(e) => setNewName(e.target.value)} aria-label={`${title} חדש`} />
        <button className="btn" disabled={!newName.trim()} onClick={() => act(() => api.createNamed(kind, newName.trim()), "נוסף").then((ok) => ok && setNewName(""))}><Icon name="plus" size={18} /></button>
      </div>
      {kind === "rooms" && <span className="hint">סמן "בנות" על חדר הבנות. כך מגורי בנות מקבלים רק בנות, ומגורי בנים רק בנים.</span>}
    </div>
  );
}

// ------------------------------------------------------------------ גזרות

const SCOPES: [Scope, string][] = [["all", "כללית"], ["team", "לכל צוות"], ["room", "לכל חדר"]];
const GENDERS: [Gender, string][] = [[null, "כולם"], ["m", "רק בנים"], ["f", "רק בנות"]];

function Sectors() {
  const { roster, reloadRoster, toast } = useApp();
  const items = roster!.sectors;
  const [edit, setEdit] = useState<Sector | "new" | null>(null);

  const move = async (i: number, d: number) => {
    const ids = items.map((x) => x.id);
    [ids[i], ids[i + d]] = [ids[i + d], ids[i]];
    try { await api.reorder("sectors", ids); await reloadRoster(); } catch (e) { toast((e as Error).message, true); }
  };

  return (
    <>
      <button className="btn primary" onClick={() => setEdit("new")}><Icon name="plus" size={18} />גזרה חדשה</button>
      {items.map((s, i) => (
        <div key={s.id} className="card" style={{ flexDirection: "row", alignItems: "center", opacity: s.enabled ? 1 : 0.5 }}>
          <span className="sq" style={{ background: tileColor(s.color), width: 40, height: 40, borderRadius: 12 }}><Icon name={s.icon} /></span>
          <button className="grow" onClick={() => setEdit(s)} style={{ border: 0, background: "none", textAlign: "start", display: "flex", flexDirection: "column", minHeight: 44, justifyContent: "center" }}>
            <b>{s.name}</b>
            <span className="small muted">{SCOPES.find((x) => x[0] === s.scope)?.[1]}{s.scope === "all" && s.units > 1 ? ` ×${s.units}` : ""}{s.gender ? ` · ${GENDERS.find((x) => x[0] === s.gender)?.[1]}` : ""} · {s.cleaners} מנקים{s.enabled ? "" : " · כבויה"}</span>
          </button>
          <button className="icon-btn" aria-label="למעלה" disabled={i === 0} onClick={() => move(i, -1)}><Icon name="up" size={18} /></button>
          <button className="icon-btn" aria-label="למטה" disabled={i === items.length - 1} onClick={() => move(i, 1)}><Icon name="down" size={18} /></button>
        </div>
      ))}
      {edit && <SectorSheet sector={edit === "new" ? null : edit} onClose={() => setEdit(null)} onSaved={async (m) => { setEdit(null); await reloadRoster(); toast(m); }} />}
    </>
  );
}

function SectorSheet({ sector, onClose, onSaved }: { sector: Sector | null; onClose: () => void; onSaved: (m: string) => void }) {
  const { toast } = useApp();
  const { roster } = useApp();
  const [f, setF] = useState<Partial<Sector>>(sector ?? { name: "", scope: "all", units: 1, cleaners: 2, icon: "broom", color: "#0891b2", enabled: true, gender: null });
  const hasGirlsRoom = roster!.rooms.some((r) => r.girls);
  const set = (p: Partial<Sector>) => setF((x) => ({ ...x, ...p }));
  const nums = Array.from({ length: 21 }, (_, i) => i);

  async function save() {
    try {
      const body = { ...f, gender: f.scope === "all" ? f.gender ?? null : null };
      if (sector) await api.updateSector(sector.id, body);
      else await api.createSector(body);
      onSaved("נשמר");
    } catch (e) {
      toast((e as Error).message, true);
    }
  }
  async function remove() {
    if (!sector || !window.confirm(`למחוק את ${sector.name}?`)) return;
    try {
      const r = await api.deleteSector(sector.id);
      onSaved(r.deleted ? "נמחקה" : "יש לה היסטוריה, אז כובתה");
    } catch (e) {
      toast((e as Error).message, true);
    }
  }

  return (
    <div className="sheet-bg" onClick={onClose}>
      <div className="sheet" role="dialog" aria-label="עריכת גזרה" onClick={(e) => e.stopPropagation()}>
        <h2 style={{ fontSize: 20 }}>{sector ? "עריכת גזרה" : "גזרה חדשה"}</h2>
        <label className="small" htmlFor="sn">שם</label>
        <input id="sn" className="input" value={f.name ?? ""} onChange={(e) => set({ name: e.target.value })} />
        <span className="small">מי מנקה</span>
        <div className="seg" role="group" aria-label="סוג">
          {SCOPES.map(([k, l]) => <button key={k} className={f.scope === k ? "on" : ""} onClick={() => set({ scope: k })}>{l}</button>)}
        </div>
        <span className="hint">{f.scope === "room" ? "יחידה לכל חדר, רק דיירי החדר." : f.scope === "team" ? "יחידה לכל צוות, רק אנשי הצוות." : f.gender === "f" ? "רק בנות (מחדר הבנות) משתבצות כאן." : f.gender === "m" ? "רק בנים משתבצים כאן (לא מחדר הבנות)." : "כל הצוערים יכולים להשתבץ."}</span>
        {f.scope === "all" && (
          <>
            <span className="small">בנים / בנות</span>
            <div className="seg" role="group" aria-label="בנים או בנות">
              {GENDERS.map(([k, l]) => <button key={String(k)} className={(f.gender ?? null) === k ? "on" : ""} onClick={() => set({ gender: k })}>{l}</button>)}
            </div>
            {f.gender && !hasGirlsRoom && <span className="hint" style={{ color: "var(--danger)" }}>עוד לא סומן חדר בנות (בלשונית "צוותים וחדרים").</span>}
          </>
        )}
        <div className="row">
          {f.scope === "all" && (
            <label className="small grow">כמה גזרות כאלה
              <select className="input" value={f.units} onChange={(e) => set({ units: Number(e.target.value) })}>{nums.slice(1, 11).map((n) => <option key={n}>{n}</option>)}</select>
            </label>
          )}
          <label className="small grow">מנקים ליחידה
            <select className="input" value={f.cleaners} onChange={(e) => set({ cleaners: Number(e.target.value) })}>{nums.map((n) => <option key={n}>{n}</option>)}</select>
          </label>
        </div>
        <span className="small">אייקון וצבע</span>
        <div className="chips">
          {SECTOR_ICONS.map((ic) => (
            <button key={ic} aria-label={ic} aria-pressed={f.icon === ic} onClick={() => set({ icon: ic })} className="chip"
              style={{ width: 44, height: 44, padding: 0, justifyContent: "center", background: f.icon === ic ? tileColor(f.color ?? "#1d4ed8") : undefined, color: f.icon === ic ? "#fff" : undefined }}>
              <Icon name={ic} />
            </button>
          ))}
        </div>
        <div className="chips">
          {["#1d4ed8", "#7c3aed", "#0891b2", "#16a34a", "#ca8a04", "#db2777", "#ea580c", "#dc2626", "#475569"].map((c) => (
            <button key={c} aria-label={c} aria-pressed={f.color === c} onClick={() => set({ color: c })}
              style={{ width: 40, height: 40, borderRadius: 20, border: f.color === c ? "3px solid var(--ink)" : "0", background: tileColor(c) }} />
          ))}
          <input type="color" aria-label="צבע אחר" value={f.color} onChange={(e) => set({ color: e.target.value })} style={{ width: 44, height: 40, border: 0, background: "none" }} />
        </div>
        <label className="row"><input type="checkbox" checked={!!f.enabled} onChange={(e) => set({ enabled: e.target.checked })} style={{ width: 22, height: 22 }} />פעילה (מופיעה במסך המסדר)</label>
        <button className="btn primary big" disabled={!f.name?.trim()} onClick={save}>שמור</button>
        {sector && <button className="btn danger" onClick={remove}><Icon name="trash" size={18} />מחק</button>}
        <button className="btn" onClick={onClose}>ביטול</button>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ הגדרות

function SettingsTab() {
  const { roster, reloadRoster, toast } = useApp();
  const s = roster!.settings;
  const [reasons, setReasons] = useState(s.absence_reasons.join("\n"));

  async function put(body: Parameters<typeof api.putSettings>[0], msg = "נשמר") {
    try {
      await api.putSettings(body);
      await reloadRoster();
      toast(msg);
    } catch (e) {
      toast((e as Error).message, true);
    }
  }

  return (
    <>
      <div className="card">
        <b>סיבות היעדרות</b>
        <span className="hint">שורה לכל סיבה. "אחר" מאפשר לכתוב סיבה חופשית.</span>
        <textarea className="input" style={{ minHeight: 120 }} value={reasons} onChange={(e) => setReasons(e.target.value)} aria-label="סיבות היעדרות" />
        <button className="btn" onClick={() => put({ absence_reasons: reasons.split("\n") })}>שמור סיבות</button>
      </div>
      <div className="card">
        <b>הגרלה</b>
        <label className="row"><input type="checkbox" checked={s.balance} onChange={(e) => put({ balance: e.target.checked })} style={{ width: 22, height: 22 }} />
          אזן לפי מסדרים קודמים</label>
        <span className="hint">כבוי = הגרלה אקראית לגמרי, בלי להתחשב במי ניקה לאחרונה.</span>
        <label className="row"><input type="checkbox" checked={s.balance_rooms} onChange={(e) => put({ balance_rooms: e.target.checked })} style={{ width: 22, height: 22 }} />
          שוויון בין חדרים בכל מסדר</label>
        <label className="row"><input type="checkbox" checked={s.balance_teams} onChange={(e) => put({ balance_teams: e.target.checked })} style={{ width: 22, height: 22 }} />
          שוויון בין צוותים בכל מסדר</label>
      </div>
      <div className="card">
        <b>אבטחה</b>
        <span className="hint">רק מי שיש לו קוד העריכה יכול להגריל ולשנות. אם התחברת ממכשיר של מישהו אחר — נתק אותו כאן.</span>
        <button className="btn" onClick={async () => { try { await api.revokeOthers(); toast("כל המכשירים האחרים נותקו"); } catch (e) { toast((e as Error).message, true); } }}>
          <Icon name="lock" size={18} />נתק את כל המכשירים האחרים
        </button>
        <button className="btn danger" onClick={async () => { try { await api.logout(); location.href = "/"; } catch (e) { toast((e as Error).message, true); } }}>התנתק מהמכשיר הזה</button>
      </div>
    </>
  );
}
