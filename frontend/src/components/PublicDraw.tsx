import { useMemo, useState } from "react";
import { Icon } from "../icons";
import type { Draw } from "../types";
import { copyText, dayMonth, drawToText, weekday } from "../util";
import DrawBoard, { type PersonLite } from "./DrawBoard";
import ShareImages from "./ShareImages";

/** תוצאת מסדר לקריאה בלבד — לצופים בלי קוד ולקישורי צפייה. */
export default function PublicDraw({ draw, headerAction }: { draw: Draw; headerAction?: React.ReactNode }) {
  const [mode, setMode] = useState<"sector" | "team">("sector");
  const [copied, setCopied] = useState(false);
  const [sharing, setSharing] = useState(false);
  const people = useMemo(() => new Map<number, PersonLite>((draw.people ?? []).map((p) => [p.id, p])), [draw]);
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
        {headerAction}
      </div>
      <div className="row">
        <div className="seg grow" role="group" aria-label="תצוגה">
          <button className={mode === "sector" ? "on" : ""} onClick={() => setMode("sector")}>לפי גזרה</button>
          <button className={mode === "team" ? "on" : ""} onClick={() => setMode("team")}>לפי צוות</button>
        </div>
      </div>
      <div className="actions">
        <button className="btn yellow" onClick={() => setSharing(true)}><Icon name="share" size={18} />תמונות</button>
        <button className="btn" onClick={async () => setCopied(await copyText(drawToText(draw, { name, team })))}>
          <Icon name={copied ? "check" : "copy"} size={18} />{copied ? "הועתק" : "העתק טקסט"}
        </button>
      </div>
      <DrawBoard draw={draw} people={people} teams={teams} mode={mode} />
      <p className="hint">תצוגה בלבד.</p>
      {sharing && <ShareImages draw={draw} info={{ name, team }} onClose={() => setSharing(false)} />}
    </div>
  );
}
