import { useEffect, useMemo, useState } from "react";
import { useParams } from "react-router-dom";
import { api } from "../api";
import DrawBoard, { type PersonLite } from "../components/DrawBoard";
import ShareImages from "../components/ShareImages";
import { Icon } from "../icons";
import type { Draw } from "../types";
import { copyText, dayMonth, drawToText, weekday } from "../util";

/** קישור צפייה בלבד: בלי קוד, בלי עריכה, רק האנשים שבמסדר. */
export default function SharePage() {
  const { token } = useParams();
  const [draw, setDraw] = useState<Draw | null>(null);
  const [err, setErr] = useState("");
  const [mode, setMode] = useState<"sector" | "team">("sector");
  const [copied, setCopied] = useState(false);
  const [sharing, setSharing] = useState(false);

  useEffect(() => {
    api.share(token ?? "").then(setDraw).catch((e) => setErr((e as Error).message));
  }, [token]);

  const people = useMemo(() => new Map<number, PersonLite>((draw?.people ?? []).map((p) => [p.id, p])), [draw]);

  if (err) return <div className="page narrow"><div className="empty"><Icon name="link" size={48} /><h2>{err}</h2></div></div>;
  if (!draw) return null;
  const teams = draw.teams ?? [];
  const name = (id: number) => people.get(id)?.display_name ?? "?";
  const team = (id: number) => teams.find((t) => t.id === people.get(id)?.team_id)?.name ?? null;

  return (
    <div className="page narrow">
      <div className="topbar">
        <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
          <span className="kicker">שיבוץ למסדר{draw.target_time ? ` · ${draw.target_time}` : ""}</span>
          <h1>{weekday(draw.target_date)}<br />{dayMonth(draw.target_date)}</h1>
        </div>
      </div>
      <div className="row">
        <div className="seg grow" role="group" aria-label="תצוגה">
          <button className={mode === "sector" ? "on" : ""} onClick={() => setMode("sector")}>לפי גזרה</button>
          <button className={mode === "team" ? "on" : ""} onClick={() => setMode("team")}>לפי צוות</button>
        </div>
        <button className="btn" onClick={async () => setCopied(await copyText(drawToText(draw, { name, team })))}>
          <Icon name={copied ? "check" : "copy"} size={18} />{copied ? "הועתק" : "העתק"}
        </button>
      </div>
      <button className="btn yellow" onClick={() => setSharing(true)}><Icon name="share" size={18} />תמונות</button>
      <DrawBoard draw={draw} people={people} teams={teams} mode={mode} />
      {sharing && <ShareImages draw={draw} info={{ name, team }} onClose={() => setSharing(false)} />}
      <p className="hint">תצוגה בלבד.</p>
    </div>
  );
}
