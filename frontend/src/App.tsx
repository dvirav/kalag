import { useEffect, useState } from "react";
import { Route, Routes, useLocation } from "react-router-dom";
import { api } from "./api";
import { AppProvider, useApp } from "./store";
import Login from "./pages/Login";
import Today from "./pages/Today";
import DrawPage from "./pages/DrawPage";
import RosterPage from "./pages/RosterPage";
import History from "./pages/History";
import SharePage from "./pages/SharePage";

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
  if (!editor) return <Login onDone={() => setEditor(true)} />;
  if (!roster) return null;

  return (
    <Routes>
      <Route path="/" element={<Today />} />
      <Route path="/draws/:id" element={<DrawPage />} />
      <Route path="/roster" element={<RosterPage />} />
      <Route path="/history" element={<History />} />
      <Route path="*" element={<Today />} />
    </Routes>
  );
}

function ToastView() {
  const { current } = useApp();
  if (!current) return null;
  return (
    <div className={"toast" + (current.err ? " err" : "")} role="status" aria-live="polite">
      {current.msg}
    </div>
  );
}
