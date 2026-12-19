import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { useApp } from "../store";
import type { Stats } from "../types";
import { tileColor } from "../util";

type SortKey = "name" | "cleaned" | "stood" | "rate" | "attended";

/** מאזן הוגנות: טבלה ממוינת + התפלגות כמה פעמים כל אחד ניקה. */
export default function Fairness() {
  const { roster, toast } = useApp();
  const [stats, setStats] = useState<Stats | null>(null);
  const [sort, setSort] = useState<SortKey>("cleaned");
  const [desc, setDesc] = useState(true);

  useEffect(() => {
    api.stats().then(setStats).catch((e) => toast((e as Error).message, true));
  }, [toast]);

  const people = useMemo(() => new Map((roster?.people ?? []).map((p) => [p.id, p])), [roster]);
  const teamName = (id: number | null | undefined) => roster?.teams.find((t) => t.id === id)?.name ?? "";

  if (!stats || stats.draws === 0) {
    return stats ? <p className="hint">טבלת ההוגנות תופיע אחרי המסדר הראשון שסומן כ"בוצע".</p> : null;
  }

  const rows = stats.people
    .filter((s) => people.has(s.person_id))
    .map((s) => ({ ...s, name: people.get(s.person_id)!.display_name, team: teamName(people.get(s.person_id)!.team_id), active: people.get(s.person_id)!.active }));
  const val = (r: (typeof rows)[number]) => (sort === "name" ? r.name : sort === "rate" ? r.rate ?? -1 : r[sort]);
  rows.sort((a, b) => {
    const x = val(a), y = val(b);
    const c = typeof x === "string" ? x.localeCompare(y as string, "he") : (x as number) - (y as number);
    return desc ? -c : c;
  });

  // התפלגות לפי קצב, מנורמל ל"אילו היה בכל המסדרים"
  const present = rows.filter((r) => r.attended > 0 && r.active);
  const scaled = present.map((r) => Math.round(((r.rate ?? 0) * stats.draws)));
  const min = Math.min(...scaled), max = Math.max(...scaled);
  const hist = new Map<number, number>();
  for (const v of scaled) hist.set(v, (hist.get(v) ?? 0) + 1);
  const peak = Math.max(...hist.values());
  const gap = max - min;
  const sectorById = new Map(stats.sectors.map((s) => [String(s.id), s]));

  const th = (k: SortKey, label: string) => (
    <th>
      <button className="link-btn" style={{ padding: 0, fontSize: 13, color: sort === k ? "var(--accent)" : "var(--muted)" }}
        onClick={() => { if (sort === k) setDesc(!desc); else { setSort(k); setDesc(k !== "name"); } }}>
        {label}{sort === k ? (desc ? " ▼" : " ▲") : ""}
      </button>
    </th>
  );

  return (
    <>
      <div className="section-head"><h2>הוגנות <span className="sub">· {stats.draws} מסדרים</span></h2></div>
      <div className="card">
        <div className="row" style={{ alignItems: "baseline" }}>
          <span style={{ fontSize: 40, fontWeight: 800, lineHeight: 1, color: gap <= 2 ? "var(--accent)" : "var(--danger)" }}>{gap}</span>
          <span>פער בין מי שניקה הכי הרבה להכי מעט{gap <= 2 ? " · מאוזן" : ""}</span>
        </div>
        <div aria-label="כמה צוערים ניקו כל מספר פעמים" style={{ display: "flex", alignItems: "flex-end", gap: 6, height: 120 }}>
          {Array.from({ length: max - min + 1 }, (_, i) => min + i).map((v) => (
            <div key={v} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 4, height: "100%", justifyContent: "flex-end" }}>
              <span className="small">{hist.get(v) ?? 0}</span>
              <div style={{ width: "100%", maxWidth: 56, background: "var(--accent)", borderRadius: "6px 6px 0 0", height: `${((hist.get(v) ?? 0) / peak) * 80}%`, minHeight: hist.get(v) ? 4 : 0 }} />
              <span className="small muted">{v}</span>
            </div>
          ))}
        </div>
        <span className="hint">ציר: כמה פעמים ניקה (מנורמל לנוכחות). גובה: כמה צוערים.</span>
      </div>
      <div className="row small" aria-label="מקרא גזרות">
        {stats.sectors.filter((s) => rows.some((r) => r.by_sector[String(s.id)])).map((s) => (
          <span key={s.id} className="row" style={{ gap: 4 }}><span className="dot" style={{ background: tileColor(s.color) }} />{s.name}</span>
        ))}
      </div>
      <div className="card scroll" style={{ padding: "4px 8px" }}>
        <table className="t">
          <thead>
            <tr>{th("name", "שם")}<th>צוות</th>{th("cleaned", "ניקה")}{th("stood", "עמד")}{th("attended", "נוכח")}{th("rate", "קצב")}<th>גזרות</th></tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.person_id} style={{ opacity: r.active ? 1 : 0.5 }}>
                <td>{r.name}</td>
                <td className="muted">{r.team}</td>
                <td><b>{r.cleaned}</b></td>
                <td>{r.stood}</td>
                <td>{r.attended}</td>
                <td>{r.rate == null ? "—" : `${Math.round(r.rate * 100)}%`}</td>
                <td>
                  <span style={{ display: "inline-flex", gap: 3 }}>
                    {Object.entries(r.by_sector).map(([sid, n]) => {
                      const s = sectorById.get(sid);
                      return <span key={sid} title={`${s?.name ?? ""}: ${n}`} style={{ background: tileColor(s?.color ?? "#888888"), color: "#fff", borderRadius: 6, padding: "0 6px", fontSize: 13 }}>{n}</span>;
                    })}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
