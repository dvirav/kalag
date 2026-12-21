import { useEffect, useState } from "react";
import { Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { api } from "./api";
import { AppProvider, useApp } from "./store";
import Login from "./pages/Login";
import Today from "./pages/Today";
import DrawPage from "./pages/DrawPage";
import RosterPage from "./pages/RosterPage";
import History from "./pages/History";
import SharePage from "./pages/SharePage";
import PublicHome from "./pages/PublicHome";
import { ImportantAreaPage, ImportantHome } from "./pages/Important";

export default function App() {
  return (
    <AppProvider>
      <Shell />
      <ToastView />
    </AppProvider>
  );
}

function Shell() {
  const loc = useLocation();
  const nav = useNavigate();
  const [editor, setEditor] = useState<boolean | null>(null);
  const { reloadRoster, roster } = useApp();

  useEffect(() => {
    if (loc.pathname.startsWith("/s/")) return;
    api.me().then((r) => setEditor(r.editor)).catch(() => setEditor(false));
    const onUnauth = () => setEditor(false);
    window.addEventListener("misdar:unauthorized", onUnauth);
    return () => window.removeEventListener("misdar:unauthorized", onUnauth);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (editor) reloadRoster();
  }, [editor, reloadRoster]);

  if (loc.pathname.startsWith("/s/")) {
    return (
      <Routes>
        <Route path="/s/:token" element={<SharePage />} />
      </Routes>
    );
  }
  if (editor === null) return null;
  if (!editor) {
    // בלי קוד: רואים את המסדר האחרון שפורסם. קוד נדרש רק לעורך.
    return (
      <Routes>
        <Route path="/login" element={<Login onDone={() => { setEditor(true); nav("/"); }} />} />
        <Route path="/important" element={<ImportantHome editor={false} />} />
        <Route path="/important/:key" element={<ImportantAreaPage editor={false} />} />
        <Route path="*" element={<PublicHome />} />
      </Routes>
    );
  }
  if (!roster) return null;

  return (
    <Routes>
      <Route path="/" element={<Today />} />
      <Route path="/draws/:id" element={<DrawPage />} />
      <Route path="/roster" element={<RosterPage />} />
      <Route path="/history" element={<History />} />
      <Route path="/important" element={<ImportantHome editor />} />
      <Route path="/important/:key" element={<ImportantAreaPage editor />} />
      <Route path="*" element={<Today />} />
    </Routes>
  );
}

function ToastView() {
  const { current, dismissToast } = useApp();
  if (!current) return null;
  const { action } = current;
  return (
    <div className={"toast" + (current.err ? " err" : "") + (action ? " with-action" : "")} role="status" aria-live="polite">
      <span>{current.msg}</span>
      {action && (
        <button className="toast-action" onClick={() => { dismissToast(); action.run(); }}>{action.label}</button>
      )}
    </div>
  );
}
