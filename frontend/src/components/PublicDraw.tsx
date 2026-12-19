import { useMemo, useState } from "react";
import type { Draw } from "../types";
import { dayMonth, weekday } from "../util";
import DrawBoard, { type PersonLite } from "./DrawBoard";

/** תוצאת מסדר לקריאה בלבד — לצופים בלי קוד ולקישורי צפייה.
 *  רק השיבוץ: בלי "לא משתתפים", בלי "פנויים" (השרת לא שולח אותם), ובלי העתקה/תמונות — אלה לעורך בלבד. */
export default function PublicDraw({ draw, headerAction, children }: { draw: Draw; headerAction?: React.ReactNode; children?: React.ReactNode }) {
  const [mode, setMode] = useState<"sector" | "team">("sector");
  const people = useMemo(() => new Map<number, PersonLite>((draw.people ?? []).map((p) => [p.id, p])), [draw]);
  const teams = draw.teams ?? [];

  return (
    <div className="page narrow">
      <div className="topbar">
        <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
          <span className="kicker">שיבוץ למסדר{draw.target_time ? ` · ${draw.target_time}` : ""}</span>
          <h1>{weekday(draw.target_date)}<br />{dayMonth(draw.target_date)}</h1>
        </div>
        {headerAction}
      </div>
      {children}
      <div className="row">
        <div className="seg grow" role="group" aria-label="תצוגה">
          <button className={mode === "sector" ? "on" : ""} onClick={() => setMode("sector")}>לפי גזרה</button>
          <button className={mode === "team" ? "on" : ""} onClick={() => setMode("team")}>לפי צוות</button>
        </div>
      </div>
      <DrawBoard draw={draw} people={people} teams={teams} mode={mode} />
      <p className="hint">תצוגה בלבד.</p>
    </div>
  );
}
