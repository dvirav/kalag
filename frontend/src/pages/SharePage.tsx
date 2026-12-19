import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api } from "../api";
import PublicDraw from "../components/PublicDraw";
import { Icon } from "../icons";
import type { Draw } from "../types";

/** קישור צפייה למסדר מסוים: בלי קוד, בלי עריכה, רק האנשים שבמסדר. */
export default function SharePage() {
  const { token } = useParams();
  const [draw, setDraw] = useState<Draw | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.share(token ?? "").then(setDraw).catch((e) => setErr((e as Error).message));
  }, [token]);

  if (err) return <div className="page narrow"><div className="empty"><Icon name="link" size={48} /><h2>{err}</h2></div></div>;
  if (!draw) return null;
  return <PublicDraw draw={draw} />;
}
