import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import DrawView from "../components/DrawView";
import { MenuButton } from "../components/Menu";
import { Icon } from "../icons";
import { useApp } from "../store";
import type { Draw } from "../types";

export default function DrawPage() {
  const { id } = useParams();
  const { roster } = useApp();
  const [draw, setDraw] = useState<Draw | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.getDraw(Number(id)).then(setDraw).catch((e) => setErr((e as Error).message));
  }, [id]);

  return (
    <div className="page narrow">
      <div className="topbar">
        <Link to="/history" className="icon-btn" aria-label="חזרה להיסטוריה"><Icon name="back" /></Link>
        <MenuButton />
      </div>
      {err && <div className="warn">{err}</div>}
      {draw && roster && <DrawView draw={draw} setDraw={setDraw} roster={roster} showTitle />}
    </div>
  );
}
