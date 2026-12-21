import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { MenuButton } from "../components/Menu";
import { Icon } from "../icons";
import { useApp } from "../store";
import type { ImportantArea } from "../types";
import { tileColor } from "../util";

/** דגשים למסדר: כפתור לכל מתחם. כולם רואים ומוסיפים/מורידים נקודות; את הטקסט המלא (כותרות, הערות) — רק העורך. */

function useImportant() {
  const [areas, setAreas] = useState<ImportantArea[] | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    api.important().then(setAreas).catch((e) => setErr((e as Error).message));
  }, []);
  return { areas, setAreas, err };
}

/** פורמט הטקסט: שורה = נקודה; שורה שנגמרת בנקודתיים = כותרת; שורה שמתחילה ב-"!" = הערה מודגשת.
 *  "-" או "•" בתחילת שורה לא נחוצים. אותו פורמט מפרש השרת כשמוסיפים/מורידים נקודה. */
type Row = { kind: "point"; text: string; idx: number } | { kind: "note"; text: string };
type Section = { head: string | null; rows: Row[] };

function parse(text: string): Section[] {
  const out: Section[] = [{ head: null, rows: [] }];
  for (const raw of text.split("\n")) {
    const line = raw.trim().replace(/^[-•*]\s*/, "");
    if (!line) continue;
    const cur = out[out.length - 1];
    if (/[:：]$/.test(line)) out.push({ head: line.slice(0, -1).trim(), rows: [] });
    else if (line.startsWith("!")) cur.rows.push({ kind: "note", text: line.slice(1).trim() });
    else cur.rows.push({ kind: "point", text: line, idx: cur.rows.filter((r) => r.kind === "point").length });
  }
  return out[0].rows.length ? out : out.slice(1);
}

const countItems = (text: string) => parse(text).reduce((n, b) => n + b.rows.filter((r) => r.kind === "point").length, 0);

/** "תווית: טקסט" — התווית מודגשת (רק כשהיא קצרה, ורק עם רווח אחרי הנקודתיים, כך ש-08:00 לא נחתך) */
function PointText({ text }: { text: string }) {
  const m = text.match(/^(.{1,48}?):\s+(.+)$/);
  if (!m) return <>{text}</>;
  return <><b className="pl">{m[1]}:</b> {m[2]}</>;
}

function when(iso: string): string {
  const d = new Date(iso);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${p(d.getDate())}/${p(d.getMonth() + 1)} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

function BackLink({ to, label }: { to: string; label: string }) {
  return (
    <Link to={to} className="icon-btn" aria-label={label} style={{ textDecoration: "none" }}>
      <Icon name="back" />
    </Link>
  );
}

export function ImportantHome({ editor }: { editor: boolean }) {
  const { areas, err } = useImportant();
  return (
    <div className="page narrow">
      <div className="topbar">
        <div className="row" style={{ flexWrap: "nowrap", gap: 12 }}>
          <BackLink to="/" label="חזרה למסדר" />
          <h1>דגשים למסדר</h1>
        </div>
        {editor && <MenuButton />}
      </div>
      {err && <div className="warn"><Icon name="alert" />{err}</div>}
      {areas && (
        <div className="area-grid">
          {areas.map((a) => {
            const n = countItems(a.text);
            return (
              <Link key={a.key} to={`/important/${a.key}`} className="area-btn" style={{ background: tileColor(a.color) }}>
                <Icon name={a.icon} size={30} />
                <span className="an">{a.name}</span>
                <span className="ac">{n ? `${n} דגשים` : "עוד אין דגשים"}</span>
              </Link>
            );
          })}
        </div>
      )}
      <p className="hint">כל אחד יכול להוסיף ולהסיר נקודות בתוך מתחם.{editor ? " כותרות והערות — רק בעריכת הטקסט המלא (עם קוד)." : ""}</p>
    </div>
  );
}

export function ImportantAreaPage({ editor }: { editor: boolean }) {
  const { key } = useParams();
  const { areas, setAreas, err } = useImportant();
  const { toast } = useApp();
  const [draft, setDraft] = useState<string | null>(null);
  const [points, setPoints] = useState(false); // מצב "הוסף / הסר נקודות" — לכולם
  const [busy, setBusy] = useState(false);

  const area = areas?.find((a) => a.key === key);
  const others = areas?.filter((a) => a.key !== key) ?? [];

  useEffect(() => {
    setDraft(null);
    setPoints(false);
  }, [key]);

  const replace = (saved: ImportantArea) => setAreas((list) => list && list.map((a) => (a.key === saved.key ? saved : a)));
  const refresh = () => api.important().then(setAreas).catch(() => {});

  async function save() {
    if (!area || draft == null) return;
    setBusy(true);
    try {
      replace(await api.putImportant(area.key, draft));
      setDraft(null);
      toast("הדגשים נשמרו");
    } catch (e) {
      toast((e as Error).message, true);
    } finally {
      setBusy(false);
    }
  }

  async function add(text: string, section: string | null, index?: number): Promise<boolean> {
    if (!area) return false;
    setBusy(true);
    try {
      replace(await api.addPoint(area.key, text, section, index));
      return true;
    } catch (e) {
      toast((e as Error).message, true);
      refresh();
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function remove(row: { text: string; idx: number }, section: string | null) {
    if (!area) return;
    setBusy(true);
    try {
      replace(await api.removePoint(area.key, row.text, section));
      toast("הנקודה הוסרה", false, { label: "בטל", run: () => add(row.text, section, row.idx) });
    } catch (e) {
      toast((e as Error).message, true);
      refresh();
    } finally {
      setBusy(false);
    }
  }

  const sections = area ? parse(area.text) : [];
  const style = area ? ({ "--area": tileColor(area.color) } as React.CSSProperties) : undefined;

  return (
    <div className="page narrow" style={style}>
      <div className="topbar">
        <div className="row" style={{ flexWrap: "nowrap", gap: 12 }}>
          <BackLink to="/important" label="חזרה לכל המתחמים" />
          <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
            <span className="kicker">דגשים למסדר</span>
            <h1>{area?.name ?? (areas ? "אין מתחם כזה" : "")}</h1>
          </div>
        </div>
        {area && <span className="sq big" style={{ background: tileColor(area.color) }}><Icon name={area.icon} size={26} /></span>}
      </div>

      {err && <div className="warn"><Icon name="alert" />{err}</div>}

      {area && draft == null && (
        <>
          {sections.length ? (
            <div className={"card important" + (points ? " editing" : "")}>
              {sections.map((sec, i) => (
                <section key={i} className="imp-sec">
                  {sec.head && <h3>{sec.head}</h3>}
                  {sec.rows.map((r, j) =>
                    r.kind === "note" ? (
                      <div key={j} className="imp-note"><Icon name="alert" size={18} /><span>{r.text}</span></div>
                    ) : (
                      <div key={j} className="imp-pt">
                        <span className="bullet" aria-hidden="true" />
                        <span className="grow"><PointText text={r.text} /></span>
                        {points && (
                          <button className="icon-btn pt-x" aria-label={`הסר: ${r.text}`} disabled={busy} onClick={() => remove(r, sec.head)}>
                            <Icon name="x" size={18} />
                          </button>
                        )}
                      </div>
                    ),
                  )}
                  {points && <AddPoint busy={busy} label={sec.head ?? area.name} onAdd={(t) => add(t, sec.head)} />}
                </section>
              ))}
            </div>
          ) : points ? (
            <div className="card important editing">
              <AddPoint busy={busy} label={area.name} onAdd={(t) => add(t, null)} />
            </div>
          ) : (
            <div className="empty" style={{ padding: "24px 16px" }}>
              <Icon name="list" size={48} stroke={1.5} />
              <h2>עוד לא נכתבו דגשים</h2>
            </div>
          )}
          {area.updated_at && sections.length > 0 && <p className="hint" style={{ margin: 0 }}>עודכן {when(area.updated_at)}</p>}
          {points ? (
            <>
              <button className="btn primary big" onClick={() => setPoints(false)}><Icon name="check" />סיום</button>
              <p className="hint" style={{ margin: 0 }}>כל מי שנכנס לאפליקציה יכול להוסיף ולהסיר נקודות. נקודה שהוסרה בטעות — "בטל" בהודעה שקופצת.</p>
            </>
          ) : (
            <button className="btn big" onClick={() => setPoints(true)}><Icon name="edit" />הוסף / הסר נקודות</button>
          )}
          {editor && !points && (
            <button className="link-btn" onClick={() => setDraft(area.text)}>עריכת הטקסט המלא (כותרות והערות)</button>
          )}
        </>
      )}

      {area && draft != null && (
        <div className="result">
          <label htmlFor="imp" className="small">דגשים ל{area.name}</label>
          <textarea id="imp" className="input" dir="rtl" autoFocus value={draft} maxLength={8000}
            style={{ minHeight: 320 }} onChange={(e) => setDraft(e.target.value)}
            placeholder={"שורה לכל דגש. לדוגמה:\n! רק כשהפלוגה שלנו מעמידה את המסדר\nמיטות:\nשמיכה מתוחה בלי קמטים\nאבק: מדפים, תריסים וחלונות"} />
          <p className="hint" style={{ margin: 0 }}>שורה לכל דגש. שורה שנגמרת בנקודתיים (:) היא כותרת. שורה שמתחילה ב-! היא הערה מודגשת. "תווית: טקסט" — התווית מודגשת.</p>
          <div className="actions">
            <button className="btn primary" disabled={busy} onClick={save}><Icon name="check" />שמור</button>
            <button className="btn" disabled={busy} onClick={() => setDraft(null)}>ביטול</button>
          </div>
        </div>
      )}

      {others.length > 0 && draft == null && !points && (
        <div className="off-pills" aria-label="מתחמים אחרים">
          {others.map((a) => (
            <Link key={a.key} to={`/important/${a.key}`} className="off-pill area-pill" style={{ textDecoration: "none" }}>
              <span className="dot" style={{ background: tileColor(a.color) }} />{a.name}
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

function AddPoint({ busy, label, onAdd }: { busy: boolean; label: string; onAdd: (text: string) => Promise<boolean> }) {
  const [text, setText] = useState("");
  const submit = async () => {
    const t = text.trim();
    if (!t || busy) return;
    if (await onAdd(t)) setText("");
  };
  return (
    <form className="imp-add" onSubmit={(e) => { e.preventDefault(); submit(); }}>
      <input className="input grow" dir="rtl" value={text} maxLength={200} placeholder="נקודה חדשה…"
        aria-label={`נקודה חדשה ל${label}`} onChange={(e) => setText(e.target.value)} />
      <button className="btn" type="submit" disabled={busy || !text.trim()} aria-label="הוסף נקודה"><Icon name="plus" size={18} /></button>
    </form>
  );
}

/** כפתור הכניסה לדגשים — במסך הראשי של הצופים */
export function ImportantLink() {
  return (
    <Link to="/important" className="menu-item imp-link">
      <Icon name="list" />דגשים למסדר<span className="grow" /><Icon name="back" size={18} className="flip" />
    </Link>
  );
}
