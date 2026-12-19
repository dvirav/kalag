import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { Icon } from "../icons";
import { useApp } from "../store";
import type { Assignment, Draw, Roster } from "../types";
import { copyText, drawToText, titleDate } from "../util";
import DrawBoard, { spinTotal, type PersonLite } from "./DrawBoard";
import ShareImages from "./ShareImages";

interface Props {
  draw: Draw;
  setDraw: (d: Draw | null) => void;
  roster: Roster;
  onRedraw?: () => void;
  redrawing?: boolean;
  showTitle?: boolean;
  /** משתנה בכל הגרלה חדשה — מפעיל את אנימציית מכונת המזל */
  spinKey?: number;
}

interface Pending { next: Assignment[]; problems: string[] }

/** תוצאה + פעולות: החלפה, נעילה, undo, סימון כבוצע, טקסט, קישור צפייה. */
export default function DrawView({ draw, setDraw, roster, onRedraw, redrawing, showTitle, spinKey }: Props) {
  const { toast } = useApp();
  const nav = useNavigate();
  const [mode, setMode] = useState<"sector" | "team">("sector");
  const [picked, setPicked] = useState<number | null>(null);
  const [undo, setUndo] = useState<Assignment[][]>([]);
  const [pending, setPending] = useState<Pending | null>(null);
  const [saving, setSaving] = useState(false);
  const [sharing, setSharing] = useState(false);
  const [spinT, setSpinT] = useState<number | null>(null);

  useEffect(() => {
    if (!spinKey) return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    const total = spinTotal(draw.sectors.length);
    const start = performance.now();
    let raf = 0;
    let last = -1;
    const step = (now: number) => {
      const t = now - start;
      if (t >= total) return setSpinT(null);
      const tick = Math.floor(t / 70);
      if (tick !== last) {
        last = tick;
        setSpinT(t);
      }
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => {
      cancelAnimationFrame(raf);
      setSpinT(null);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [spinKey]);

  const people = useMemo(() => new Map<number, PersonLite>(roster.people.map((p) => [p.id, p])), [roster.people]);
  const name = (id: number) => people.get(id)?.display_name ?? "?";
  const roomName = (id: number | null) => roster.rooms.find((r) => r.id === id)?.name;
  const teamName = (id: number | null) => roster.teams.find((t) => t.id === id)?.name ?? null;

  async function save(next: Assignment[], pushUndo = true) {
    setSaving(true);
    const prev = draw.assignments;
    try {
      const d = await api.putState(draw.id, next);
      if (pushUndo) setUndo((u) => [...u.slice(-29), prev]);
      setDraw(d);
    } catch (e) {
      toast((e as Error).message, true);
    } finally {
      setSaving(false);
    }
  }

  /** בעיות שההחלפה יוצרת: מישהו ביחידת חדר/צוות שהוא לא שייך אליה */
  function problemsOf(next: Assignment[], touched: number[]): string[] {
    const out: string[] = [];
    for (const a of next) {
      if (!touched.includes(a.person_id)) continue;
      const p = people.get(a.person_id);
      const [kind, idStr] = a.unit_key.split(":");
      const id = Number(idStr);
      if (kind === "room" && p?.room_id !== id) out.push(`${name(a.person_id)} לא גר בחדר ${roomName(id) ?? ""}`);
      if (kind === "team" && p?.team_id !== id) out.push(`${name(a.person_id)} לא בצוות ${teamName(id) ?? ""}`);
    }
    return out;
  }

  function pick(id: number) {
    if (picked === null) return setPicked(id);
    if (picked === id) return setPicked(null);
    const a = draw.assignments.find((x) => x.person_id === picked);
    const b = draw.assignments.find((x) => x.person_id === id);
    if (!a && !b) {
      setPicked(id); // שניהם פנויים — פשוט מחליפים בחירה
      return;
    }
    const next = draw.assignments.map((x) => {
      if (a && x === a) return { ...x, person_id: id, manual: true, locked: false };
      if (b && x === b) return { ...x, person_id: picked, manual: true, locked: false };
      return x;
    });
    const touched = [picked, id];
    setPicked(null);
    const problems = problemsOf(next, touched);
    if (problems.length) setPending({ next, problems });
    else save(next);
  }

  const pickedA = picked !== null ? draw.assignments.find((x) => x.person_id === picked) : undefined;

  function toggleLock() {
    if (!pickedA) return;
    save(draw.assignments.map((x) => (x === pickedA ? { ...x, locked: !x.locked } : x)));
    setPicked(null);
  }

  function toggleStander() {
    if (!pickedA) return;
    const sector = draw.sectors.find((s) => s.id === pickedA.sector_id);
    let next: Assignment[];
    if (pickedA.is_stander) {
      next = draw.assignments.map((x) => (x === pickedA ? { ...x, is_stander: false, manual: true } : x));
    } else {
      const sameUnit = draw.assignments.filter((x) => x.sector_id === pickedA.sector_id && x.unit_key === pickedA.unit_key && x.is_stander);
      const drop = sector && sameUnit.length >= sector.standers ? sameUnit[0] : undefined;
      next = draw.assignments.map((x) =>
        x === pickedA ? { ...x, is_stander: true, manual: true } : x === drop ? { ...x, is_stander: false, manual: true } : x,
      );
    }
    save(next);
    setPicked(null);
  }

  function doUndo() {
    const prev = undo[undo.length - 1];
    if (!prev) return;
    setUndo((u) => u.slice(0, -1));
    save(prev, false);
  }

  async function togglePublish() {
    try {
      const d = await api.patchDraw(draw.id, { published: !draw.published });
      setDraw(d);
      toast(d.published ? "פורסם. כל מי שנכנס בלי קוד רואה את השיבוץ." : "הפרסום בוטל");
    } catch (e) {
      toast((e as Error).message, true);
    }
  }

  async function toggleFinal() {
    try {
      const d = await api.patchDraw(draw.id, { status: draw.status === "final" ? "draft" : "final" });
      setDraw(d);
      toast(d.status === "final" ? "סומן כמסדר שבוצע. ייספר בהוגנות." : "הסימון בוטל");
    } catch (e) {
      toast((e as Error).message, true);
    }
  }

  const info = { name, team: (id: number) => teamName(people.get(id)?.team_id ?? null) };

  async function copy() {
    const ok = await copyText(drawToText(draw, info));
    toast(ok ? "הטקסט הועתק. הדבק בוואטסאפ." : "ההעתקה נכשלה", !ok);
  }

  async function copyLink() {
    if (!draw.share_token) return;
    const url = `${location.origin}/s/${draw.share_token}`;
    const ok = await copyText(url);
    toast(ok ? "קישור הצפייה הועתק" : url, !ok);
  }

  async function remove() {
    if (!window.confirm("למחוק את המסדר הזה?")) return;
    try {
      await api.deleteDraw(draw.id);
      setDraw(null);
      toast("נמחק");
      nav("/history");
    } catch (e) {
      toast((e as Error).message, true);
    }
  }

  const shortage = draw.shortages.reduce((n, s) => n + s.missing, 0);

  return (
    <div className="result">
      <div className="result-head">
        <h2 style={{ fontSize: 20, fontWeight: 700 }}>
          {showTitle ? titleDate(draw.target_date) + (draw.target_time ? ` · ${draw.target_time}` : "") : "תוצאה"}
        </h2>
        <span className={"badge" + (draw.status === "final" ? " final" : "")}>{draw.status === "final" ? "בוצע" : "טיוטה"}</span>
        {draw.published && <span className="badge pub">מפורסם</span>}
        <div className="seg" style={{ width: 190 }} role="group" aria-label="תצוגה">
          <button className={mode === "sector" ? "on" : ""} onClick={() => setMode("sector")}>לפי גזרה</button>
          <button className={mode === "team" ? "on" : ""} onClick={() => setMode("team")}>לפי צוות</button>
        </div>
      </div>

      {shortage > 0 && (
        <div className="warn" role="alert"><Icon name="alert" size={20} />חסרים {shortage} אנשים. אין מספיק צוערים זמינים שמתאימים.</div>
      )}
      {draw.violations.length > 0 && (
        <div className="warn" role="alert"><Icon name="alert" size={20} /><span>{draw.violations.join(" · ")}</span></div>
      )}

      {mode === "sector" && (
        <p className="hint" style={{ margin: 0 }}>
          {picked === null ? "להחלפה: לחץ על צוער ואז על צוער אחר (או על פנוי)." : `נבחר: ${name(picked)}. לחץ על צוער להחלפה איתו.`}
        </p>
      )}
      {picked !== null && pickedA && (
        <div className="row">
          <button className="btn" onClick={toggleLock}><Icon name={pickedA.locked ? "unlock" : "lock"} size={18} />{pickedA.locked ? "שחרר נעילה" : "נעל במקום"}</button>
          <button className="btn" onClick={toggleStander}><Icon name="star" size={18} />{pickedA.is_stander ? "הורד מעמידה" : "הפוך לעומד"}</button>
          <button className="btn" onClick={() => setPicked(null)}>ביטול</button>
        </div>
      )}

      <DrawBoard draw={draw} people={people} teams={roster.teams} mode={mode} picked={picked} spinT={spinT}
        onPick={mode === "sector" && !saving && spinT == null ? pick : undefined} />

      <button className={"btn big" + (draw.published ? "" : " primary")} onClick={togglePublish}>
        <Icon name={draw.published ? "x" : "users"} size={20} />{draw.published ? "בטל פרסום" : "פרסם לכולם"}
      </button>
      <p className="hint" style={{ margin: "-4px 0 0" }}>
        {draw.published ? "מפורסם: מי שנכנס בלי קוד רואה את השיבוץ הזה, כולל החלפות שתעשה עכשיו. הגרלה מחדש מבטלת את הפרסום." : "עד שתפרסם, רק אתה רואה את השיבוץ. הגרלות והחלפות נשארות פרטיות."}
      </p>
      <div className="actions">
        {onRedraw && draw.status === "draft" && (
          <button className="btn" onClick={onRedraw} disabled={redrawing}><Icon name="dice" size={18} />הגרל שוב</button>
        )}
        <button className="btn" onClick={doUndo} disabled={!undo.length || saving}><Icon name="undo" size={18} />בטל פעולה</button>
        <button className="btn yellow" onClick={() => setSharing(true)}><Icon name="share" size={18} />שתף תמונות</button>
        <button className="btn" onClick={copy}><Icon name="copy" size={18} />העתק טקסט</button>
        <button className="btn" onClick={copyLink}><Icon name="link" size={18} />קישור צפייה</button>
        <button className={"btn" + (draw.status === "final" ? "" : " primary")} onClick={toggleFinal}>
          <Icon name="check" size={18} />{draw.status === "final" ? "בטל סימון בוצע" : "סמן כמסדר שבוצע"}
        </button>
        <button className="btn danger" onClick={remove}><Icon name="trash" size={18} />מחק</button>
      </div>
      {draw.status === "draft" && <p className="hint" style={{ margin: 0 }}>רק מסדר שסומן כ"בוצע" נספר בהוגנות של ההגרלות הבאות.</p>}

      {sharing && <ShareImages draw={draw} info={info} onClose={() => setSharing(false)} />}
      {pending && (
        <div className="sheet-bg" onClick={() => setPending(null)}>
          <div className="sheet" role="alertdialog" aria-label="אזהרה" onClick={(e) => e.stopPropagation()}>
            <h2 style={{ fontSize: 20 }}>ההחלפה מפרה אילוץ</h2>
            {pending.problems.map((p) => <div key={p} className="warn"><Icon name="alert" size={20} />{p}</div>)}
            <button className="btn danger big" onClick={() => { save(pending.next); setPending(null); }}>להחליף בכל זאת</button>
            <button className="btn big" onClick={() => setPending(null)}>ביטול</button>
          </div>
        </div>
      )}
    </div>
  );
}
