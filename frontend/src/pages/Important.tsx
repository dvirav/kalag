import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { MenuButton } from "../components/Menu";
import { Icon } from "../icons";
import { useApp } from "../store";
import type { ImportantArea } from "../types";
import { tileColor } from "../util";

/** דגשים למסדר: כפתור לכל מתחם. כולם רואים; רק העורך משנה. */

function useImportant() {
  const [areas, setAreas] = useState<ImportantArea[] | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    api.important().then(setAreas).catch((e) => setErr((e as Error).message));
  }, []);
  return { areas, setAreas, err };
}

/** שורה לכל דגש. שורה שמסתיימת בנקודתיים היא כותרת. "-" או "•" בתחילת שורה לא נחוצים. */
type Block = { kind: "head"; text: string } | { kind: "items"; items: string[] };

function parse(text: string): Block[] {
  const out: Block[] = [];
  for (const raw of text.split("\n")) {
    const line = raw.trim().replace(/^[-•*]\s*/, "");
    if (!line) continue;
    if (/[:：]$/.test(line)) {
      out.push({ kind: "head", text: line.slice(0, -1).trim() });
      continue;
    }
    const last = out[out.length - 1];
    if (last?.kind === "items") last.items.push(line);
    else out.push({ kind: "items", items: [line] });
  }
  return out;
}

const countItems = (text: string) => parse(text).reduce((n, b) => n + (b.kind === "items" ? b.items.length : 0), 0);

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
      {editor && <p className="hint">כל מי שנכנס לאפליקציה רואה את הדגשים, גם בלי קוד. רק עם קוד העריכה אפשר לשנות אותם.</p>}
    </div>
  );
}

export function ImportantAreaPage({ editor }: { editor: boolean }) {
  const { key } = useParams();
  const { areas, setAreas, err } = useImportant();
  const { toast } = useApp();
  const [draft, setDraft] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const area = areas?.find((a) => a.key === key);
  const others = areas?.filter((a) => a.key !== key) ?? [];

  useEffect(() => setDraft(null), [key]);

  async function save() {
    if (!area || draft == null) return;
    setBusy(true);
    try {
      const saved = await api.putImportant(area.key, draft);
      setAreas((list) => list && list.map((a) => (a.key === saved.key ? saved : a)));
      setDraft(null);
      toast("הדגשים נשמרו");
    } catch (e) {
      toast((e as Error).message, true);
    } finally {
      setBusy(false);
    }
  }

  const blocks = area ? parse(area.text) : [];

  return (
    <div className="page narrow">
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
          {blocks.length ? (
            <div className="card important">
              {blocks.map((b, i) =>
                b.kind === "head"
                  ? <h3 key={i}>{b.text}</h3>
                  : <ul key={i}>{b.items.map((t, j) => <li key={j}>{t}</li>)}</ul>,
              )}
            </div>
          ) : (
            <div className="empty" style={{ padding: "24px 16px" }}>
              <Icon name="list" size={48} stroke={1.5} />
              <h2>עוד לא נכתבו דגשים</h2>
            </div>
          )}
          {area.updated_at && blocks.length > 0 && <p className="hint" style={{ margin: 0 }}>עודכן {when(area.updated_at)}</p>}
          {editor && (
            <button className="btn primary big" onClick={() => setDraft(area.text)}>
              <Icon name="edit" />{blocks.length ? "ערוך דגשים" : "כתוב דגשים"}
            </button>
          )}
        </>
      )}

      {area && draft != null && (
        <div className="result">
          <label htmlFor="imp" className="small">דגשים ל{area.name}</label>
          <textarea id="imp" className="input" dir="rtl" autoFocus value={draft} maxLength={8000}
            style={{ minHeight: 280 }} onChange={(e) => setDraft(e.target.value)}
            placeholder={"שורה לכל דגש. לדוגמה:\nמיטות:\nשמיכה מתוחה בלי קמטים\nאין חפצים מתחת למיטה"} />
          <p className="hint" style={{ margin: 0 }}>שורה לכל דגש. שורה שנגמרת בנקודתיים (:) תהיה כותרת.</p>
          <div className="actions">
            <button className="btn primary" disabled={busy} onClick={save}><Icon name="check" />שמור</button>
            <button className="btn" disabled={busy} onClick={() => setDraft(null)}>ביטול</button>
          </div>
        </div>
      )}

      {others.length > 0 && draft == null && (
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

/** כפתור הכניסה לדגשים — במסך הראשי של הצופים */
export function ImportantLink() {
  return (
    <Link to="/important" className="menu-item imp-link">
      <Icon name="list" />דגשים למסדר<span className="grow" /><Icon name="back" size={18} className="flip" />
    </Link>
  );
}
