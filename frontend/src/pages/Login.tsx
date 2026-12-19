import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";

export default function Login({ onDone }: { onDone: () => void }) {
  const [code, setCode] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      await api.login(code);
      onDone();
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login">
      <form onSubmit={submit}>
        <h1>מסדר</h1>
        <p className="muted" style={{ margin: 0 }}>כניסת עורך. הגרלה ועריכה רק עם קוד העריכה.</p>
        <label htmlFor="code" className="small">קוד עריכה</label>
        <input id="code" className="input" type="password" autoComplete="current-password" autoFocus
          value={code} onChange={(e) => setCode(e.target.value)} style={{ fontSize: 22, letterSpacing: 4 }} />
        {err && <div className="err-text" role="alert">{err}</div>}
        <button className="btn primary big" disabled={busy || !code.trim()}>כניסה</button>
        <Link to="/" className="btn" style={{ textDecoration: "none" }}>חזרה לצפייה בשיבוץ</Link>
      </form>
    </div>
  );
}
