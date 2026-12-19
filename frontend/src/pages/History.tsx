import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { MenuButton } from "../components/Menu";
import { Icon } from "../icons";
import { useApp } from "../store";
import type { DrawSummary } from "../types";
import { titleDate } from "../util";
import Fairness from "../components/Fairness";

export default function History() {
  const { toast } = useApp();
  const [list, setList] = useState<DrawSummary[] | null>(null);

  useEffect(() => {
    api.listDraws().then(setList).catch((e) => toast((e as Error).message, true));
  }, [toast]);

  async function remove(d: DrawSummary) {
    if (!window.confirm(`למחוק את המסדר של ${titleDate(d.target_date)}?`)) return;
    try {
      await api.deleteDraw(d.id);
      setList((l) => (l ?? []).filter((x) => x.id !== d.id));
    } catch (e) {
      toast((e as Error).message, true);
    }
  }

  return (
    <div className="page narrow">
      <div className="topbar"><h1>היסטוריה</h1><MenuButton /></div>
      {list && list.length === 0 && (
        <div className="empty">
          <Icon name="history" size={48} stroke={1.5} />
          <h2>עוד אין מסדרים</h2>
          <p className="muted" style={{ margin: 0 }}>אחרי שמגרילים ומסמנים מסדר כ"בוצע", הוא נשמר כאן. ההגרלות הבאות מאזנות את העומס לפי המסדרים האלה.</p>
        </div>
      )}
      {list && list.length > 0 && (
        <div className="card" style={{ gap: 0 }}>
          {list.map((d) => (
            <div key={d.id} className="row" style={{ padding: "8px 0", borderBottom: "1px solid var(--line)", flexWrap: "nowrap" }}>
              <Link to={`/draws/${d.id}`} className="grow" style={{ color: "var(--ink)", textDecoration: "none", display: "flex", flexDirection: "column", minHeight: 44, justifyContent: "center" }}>
                <b>{titleDate(d.target_date)}{d.target_time ? ` · ${d.target_time}` : ""}</b>
                <span className="small muted">{d.assigned} משובצים · {d.absent} לא משתתפים{d.shortage ? ` · חסרים ${d.shortage}` : ""}</span>
              </Link>
              {d.published && <span className="badge pub">מפורסם</span>}
              <span className={"badge" + (d.status === "final" ? " final" : "")}>{d.status === "final" ? "בוצע" : "טיוטה"}</span>
              <button className="icon-btn" aria-label="מחק" onClick={() => remove(d)}><Icon name="trash" size={18} /></button>
            </div>
          ))}
        </div>
      )}
      <Fairness />
    </div>
  );
}
