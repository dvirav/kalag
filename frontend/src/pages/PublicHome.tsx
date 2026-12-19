import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api";
import PublicDraw from "../components/PublicDraw";
import { Icon } from "../icons";
import type { Draw } from "../types";
import { ImportantLink } from "./Important";

/** מה שרואה מי שנכנס בלי קוד: המסדר האחרון שפורסם. */
export default function PublicHome() {
  const [draw, setDraw] = useState<Draw | null>(null);
  const [state, setState] = useState<"loading" | "none" | "error" | "ok">("loading");
  const [err, setErr] = useState("");

  useEffect(() => {
    const load = () =>
      api.publicLatest()
        .then((d) => { setDraw(d); setState("ok"); })
        .catch((e) => {
          if (e instanceof ApiError && e.status === 404) setState("none");
          else { setErr((e as Error).message); setState("error"); }
        });
    load();
    // חוזרים לאפליקציה (למשל מוואטסאפ) — מרעננים
    const onVis = () => document.visibilityState === "visible" && load();
    document.addEventListener("visibilitychange", onVis);
    return () => document.removeEventListener("visibilitychange", onVis);
  }, []);

  const editorBtn = (
    <Link to="/login" className="btn" style={{ textDecoration: "none" }}><Icon name="lock" size={18} />כניסת עורך</Link>
  );

  if (state === "ok" && draw) return <PublicDraw draw={draw} headerAction={editorBtn}><ImportantLink /></PublicDraw>;
  if (state === "loading") return null;
  return (
    <div className="page narrow">
      <div className="topbar"><h1>מסדר</h1>{editorBtn}</div>
      <ImportantLink />
      <div className="empty">
        <Icon name="calendar" size={52} stroke={1.5} />
        <h2>{state === "none" ? "עוד לא פורסם מסדר" : err}</h2>
        {state === "none" && <p className="muted" style={{ margin: 0 }}>כשהשיבוץ למסדר הבא יפורסם, הוא יופיע כאן.</p>}
      </div>
    </div>
  );
}
