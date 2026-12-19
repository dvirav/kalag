import { useEffect, useState } from "react";
import { renderDrawImages, type RenderedImage } from "../exportImage";
import { Icon } from "../icons";
import type { Draw } from "../types";
import { titleDate, type NameInfo } from "../util";

/** חלון שיתוף: מצייר את התמונות מראש (כך שהלחיצה על "שלח" עדיין נחשבת לחיצת משתמש
 *  ב-Safari), ומציג אותן — גם כ-fallback ללחיצה ארוכה ושמירה. */
export default function ShareImages({ draw, info, onClose }: { draw: Draw; info: NameInfo; onClose: () => void }) {
  const [imgs, setImgs] = useState<RenderedImage[] | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    let live = true;
    renderDrawImages(draw, info)
      .then((r) => live && setImgs(r))
      .catch((e) => live && setErr(String(e)));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draw]);

  const files = imgs?.map((im, i) => new File([im.blob], `misdar-${draw.target_date}${imgs.length > 1 ? `-${i + 1}` : ""}.png`, { type: "image/png" }));
  const canShare = !!files && typeof navigator.canShare === "function" && navigator.canShare({ files });

  async function share() {
    if (!files) return;
    try {
      await navigator.share({ files, title: `שיבוץ למסדר ${titleDate(draw.target_date)}` });
      onClose();
    } catch (e) {
      if ((e as Error).name !== "AbortError") setErr("השיתוף לא הצליח. אפשר ללחוץ לחיצה ארוכה על התמונה ולשמור.");
    }
  }

  return (
    <div className="sheet-bg" onClick={onClose}>
      <div className="sheet" role="dialog" aria-label="שיתוף תמונות" onClick={(e) => e.stopPropagation()}>
        <div className="section-head">
          <h2>תמונות לוואטסאפ</h2>
          <button className="icon-btn" aria-label="סגור" onClick={onClose}><Icon name="x" /></button>
        </div>
        {!imgs && !err && <p className="muted">מכין תמונות…</p>}
        {imgs && canShare && (
          <button className="btn yellow big" onClick={share}><Icon name="share" />שלח {imgs.length > 1 ? `${imgs.length} תמונות` : "תמונה"}</button>
        )}
        {imgs && (
          <p className="hint" style={{ margin: 0 }}>
            {canShare ? "או: " : ""}לחיצה ארוכה על תמונה ← "שמור בתמונות" או "שתף".
          </p>
        )}
        {err && <div className="warn">{err}</div>}
        {imgs?.map((im, i) => (
          <img key={i} src={im.url} alt={`שיבוץ למסדר ${i + 1}`} style={{ width: "100%", borderRadius: 12, border: "1px solid var(--line)", background: "#fff" }} />
        ))}
      </div>
    </div>
  );
}
