import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import DrawView from "../components/DrawView";
import { MenuButton } from "../components/Menu";
import { Icon } from "../icons";
import { useApp } from "../store";
import type { Absence, Draw, Sector, SectorSetting } from "../types";
import { dayMonth, defaultDrawDate, isoDate, loadLocal, saveLocal, tileColor, unitCount, unitsLabel, weekday } from "../util";

const KEY = "misdar.today.v1";

interface Saved {
  date: string;
  time: string;
  counts: Record<number, { c: number }>;
  absences: Record<number, string>;
  drawId: number | null;
}

const CLEANER_OPTS = Array.from({ length: 21 }, (_, i) => i);

export default function Today() {
  const { roster, toast, reloadRoster } = useApp();
  const r = roster!;
  // מצב שנשמר במכשיר. אם התאריך שלו כבר עבר — מתחילים מחדש (חוץ ממספרי הגזרות).
  const saved = useMemo(() => {
    const s = loadLocal<Saved | null>(KEY, null);
    if (s && s.date < isoDate(new Date())) return { ...s, date: defaultDrawDate(), time: "", absences: {}, drawId: null };
    return s;
  }, []);

  const [date, setDate] = useState(saved?.date ?? defaultDrawDate());
  const [time, setTime] = useState(saved?.time ?? "");
  const [counts, setCounts] = useState<Record<number, { c: number }>>(saved?.counts ?? {});
  const [absences, setAbsences] = useState<Record<number, string>>(saved?.absences ?? {});
  const [drawId, setDrawId] = useState<number | null>(saved?.drawId ?? null);
  const [draw, setDraw] = useState<Draw | null>(null);
  const [reason, setReason] = useState(r.settings.absence_reasons[0] ?? "אחר");
  const [otherText, setOtherText] = useState("");
  const [busy, setBusy] = useState(false);
  const [spinKey, setSpinKey] = useState(0);
  const resultRef = useRef<HTMLDivElement>(null);

  const sectors = r.sectors.filter((s) => s.enabled);
  const countOf = (s: Sector) => counts[s.id] ?? { c: s.cleaners };
  const activePeople = r.people.filter((p) => p.active);

  useEffect(() => {
    saveLocal(KEY, { date, time, counts, absences, drawId } satisfies Saved);
  }, [date, time, counts, absences, drawId]);

  useEffect(() => {
    if (drawId == null) return;
    api.getDraw(drawId).then(setDraw).catch(() => setDrawId(null));
  }, [drawId]);

  // ספירה
  const absentIds = Object.keys(absences).map(Number).filter((id) => activePeople.some((p) => p.id === id));
  const available = activePeople.length - absentIds.length;
  const needed = sectors.reduce((n, s) => n + countOf(s).c * unitCount(s, r), 0);
  const free = available - needed;
  // מגורי בנים / בנות: כמה זמינים מכל מין (בנות = דיירות חדר שמסומן "בנות")
  const girlsRooms = new Set(r.rooms.filter((x) => x.girls).map((x) => x.id));
  const availGirls = activePeople.filter((p) => !absences[p.id] && p.room_id != null && girlsRooms.has(p.room_id)).length;
  const availOf = (s: Sector) => (s.gender === "f" ? availGirls : s.gender === "m" ? available - availGirls : null);

  function setCount(s: Sector, c: number) {
    setCounts((m) => ({ ...m, [s.id]: { c } }));
  }

  function toggleAbsent(id: number) {
    setAbsences((m) => {
      const n = { ...m };
      if (n[id]) delete n[id];
      else n[id] = reason === "אחר" && otherText.trim() ? otherText.trim() : reason;
      return n;
    });
  }

  const settingsPayload = (): SectorSetting[] => sectors.map((s) => ({ sector_id: s.id, cleaners: countOf(s).c }));
  const absencePayload = (): Absence[] => absentIds.map((id) => ({ person_id: id, reason: absences[id] }));

  async function doDraw() {
    setBusy(true);
    try {
      let d: Draw;
      if (draw && draw.status === "draft") {
        if (draw.target_date !== date || (draw.target_time ?? "") !== time) {
          await api.patchDraw(draw.id, { target_date: date, target_time: time });
        }
        d = await api.redraw(draw.id, { sectors: settingsPayload(), absences: absencePayload() });
      } else {
        d = await api.createDraw({ target_date: date, target_time: time || null, sectors: settingsPayload(), absences: absencePayload() });
      }
      setDraw(d);
      setDrawId(d.id);
      setSpinKey((k) => k + 1);
      window.setTimeout(() => {
        if (window.innerWidth < 960) resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 50);
    } catch (e) {
      toast((e as Error).message, true);
    } finally {
      setBusy(false);
    }
  }

  async function saveDefaults() {
    try {
      await api.saveSectorDefaults(settingsPayload());
      await reloadRoster();
      setCounts({});
      toast("נשמר כברירת מחדל");
    } catch (e) {
      toast((e as Error).message, true);
    }
  }

  function newDraw() {
    setDraw(null);
    setDrawId(null);
  }

  if (activePeople.length === 0) {
    return (
      <div className="page narrow">
        <div className="topbar"><h1>מסדר</h1><MenuButton /></div>
        <div className="empty">
          <Icon name="users" size={56} stroke={1.5} />
          <h2>עוד אין רשימת צוערים</h2>
          <p className="muted" style={{ margin: 0 }}>הדבק את הרשימה מאקסל או מטקסט: שם, צוות, חדר. שורה לכל צוער.</p>
          <Link to="/roster" className="btn primary big">לייבוא הרשימה</Link>
        </div>
      </div>
    );
  }

  const onTiles = sectors.filter((s) => countOf(s).c > 0);
  const offTiles = sectors.filter((s) => countOf(s).c === 0);
  const groups = [...r.teams.map((t) => ({ id: t.id as number | null, name: t.name })), { id: null, name: "בלי צוות" }]
    .map((g) => ({ ...g, people: activePeople.filter((p) => p.team_id === g.id) }))
    .filter((g) => g.people.length);
  const absentByReason = new Map<string, string[]>();
  for (const id of absentIds) {
    const rs = absences[id];
    if (!absentByReason.has(rs)) absentByReason.set(rs, []);
    absentByReason.get(rs)!.push(activePeople.find((p) => p.id === id)?.display_name ?? "");
  }
  const isRedraw = !!draw && draw.status === "draft";

  return (
    <div className="page">
      <div className="topbar">
        <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
          <span className="kicker">מסדר{time ? ` · ${time}` : ""}</span>
          <h1>{weekday(date)}<br />{dayMonth(date)}</h1>
        </div>
        <MenuButton />
      </div>

      <div className="today-grid">
        <div className="col settings">
          <div className="date-row">
            <input className="input" type="date" aria-label="תאריך המסדר" value={date} onChange={(e) => e.target.value && setDate(e.target.value)} />
            <input className="input" type="time" aria-label="שעה (לא חובה)" value={time} onChange={(e) => setTime(e.target.value)} />
          </div>

          <div className={"counter" + (free < 0 ? " bad" : "")} aria-live="polite">
            <div className="big">
              <span className="num">{Math.abs(free)}</span>
              <span className="label">{free < 0 ? "חסרים! הורד מספרים או החזר אנשים" : "פנויים אחרי השיבוץ"}</span>
            </div>
            <div className="bar" aria-hidden="true">
              <span className="need" style={{ width: `${available ? Math.min(100, (needed / available) * 100) : 100}%` }} />
              <span className="free" style={{ width: `${available && free > 0 ? (free / available) * 100 : 0}%` }} />
            </div>
            <div className="legend">
              <span><b>{needed}</b> נדרשים</span>
              <span><b>{available}</b> זמינים מתוך {activePeople.length}</span>
            </div>
          </div>

          <div className="section-head">
            <h2>גזרות</h2>
            <button className="link-btn" onClick={saveDefaults}>שמור כברירת מחדל</button>
          </div>
          <div className="tiles">
            {onTiles.map((s) => {
              const { c } = countOf(s);
              const av = availOf(s);
              return (
                <div key={s.id} className="tile" style={{ background: tileColor(s.color) }}>
                  <div className="name"><Icon name={s.icon} /><span>{s.name} <span className="units">{unitsLabel(s, r)}</span></span></div>
                  {av != null && (
                    <div className={"gender-note" + (c * unitCount(s, r) > av ? " bad" : "")}>
                      {s.gender === "f" ? `${av} בנות זמינות` : `${av} בנים זמינים`}
                      {c * unitCount(s, r) > av ? " · לא מספיק!" : ""}
                    </div>
                  )}
                  <div className="pair">
                    <label>מנקים
                      <select className="num-select" value={c} onChange={(e) => setCount(s, Number(e.target.value))}>
                        {CLEANER_OPTS.map((n) => <option key={n} value={n}>{n}</option>)}
                      </select>
                    </label>
                  </div>
                </div>
              );
            })}
          </div>
          {offTiles.length > 0 && (
            <>
              <div className="off-pills">
                {offTiles.map((s) => (
                  <button key={s.id} className="off-pill" onClick={() => setCount(s, Math.max(1, s.cleaners))}>
                    <span className="dot" style={{ background: tileColor(s.color) }} />{s.name}
                  </button>
                ))}
              </div>
              <span className="hint" style={{ marginTop: -10 }}>גזרות בלי מנקים היום. הקש כדי להפעיל.</span>
            </>
          )}

          <div className="section-head">
            <h2>לא משתתפים <span className="sub">· {absentIds.length}</span></h2>
            {absentIds.length > 0 && <button className="link-btn" onClick={() => setAbsences({})}>נקה הכל</button>}
          </div>
          <div className="seg" role="group" aria-label="סיבה">
            {r.settings.absence_reasons.map((rs) => (
              <button key={rs} className={reason === rs ? "on" : ""} onClick={() => setReason(rs)}>{rs}</button>
            ))}
          </div>
          {reason === "אחר" && (
            <input className="input" placeholder="סיבה חופשית (לא חובה)" value={otherText} onChange={(e) => setOtherText(e.target.value)} />
          )}
          <span className="hint" style={{ marginTop: -8 }}>בחר סיבה, ואז הקש על שמות. הקשה נוספת מחזירה.</span>
          <div className="team-groups">
            {groups.map((g) => (
              <div key={String(g.id)} className="team-group">
                <span className="tname">{g.name}</span>
                <div className="chips">
                  {g.people.map((p) => (
                    <button key={p.id} className={"chip" + (absences[p.id] ? " sel" : "")} aria-pressed={!!absences[p.id]} onClick={() => toggleAbsent(p.id)}>
                      {p.display_name}
                      {absences[p.id] && <span className="tag">{absences[p.id]}</span>}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
          {absentByReason.size > 0 && (
            <div className="reason-sum">
              {[...absentByReason.entries()].map(([rs, names]) => <span key={rs}>{rs}: {names.join(", ")}</span>)}
            </div>
          )}
        </div>

        <div className="col res" ref={resultRef}>
          {draw ? (
            <>
              <DrawView draw={draw} setDraw={(d) => { setDraw(d); if (!d) setDrawId(null); }} roster={r} spinKey={spinKey} />
              {draw.status === "final" && (
                <button className="btn" onClick={newDraw}><Icon name="plus" size={18} />מסדר חדש</button>
              )}
            </>
          ) : (
            <div className="card" style={{ alignItems: "center", textAlign: "center", padding: 28 }}>
              <Icon name="dice" size={40} stroke={1.5} />
              <b>עוד לא הוגרל</b>
              <span className="muted small">כוון מספרים, סמן מי לא משתתף, ולחץ "הגרל".</span>
            </div>
          )}
        </div>
      </div>

      <div className="draw-bar">
        <button className="draw-btn" onClick={doDraw} disabled={busy || needed === 0}>
          <Icon name="dice" size={26} stroke={2.2} className={busy ? "spin" : undefined} />
          {busy ? "מגריל…" : isRedraw ? "הגרל שוב" : "הגרל!"}
        </button>
      </div>
    </div>
  );
}
