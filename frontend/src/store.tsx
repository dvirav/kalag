import { createContext, useCallback, useContext, useMemo, useRef, useState } from "react";
import { api } from "./api";
import type { Roster } from "./types";

export interface ToastAction { label: string; run: () => void }
interface Toast { msg: string; err?: boolean; action?: ToastAction }

interface Ctx {
  roster: Roster | null;
  reloadRoster: () => Promise<Roster | null>;
  setRoster: (r: Roster) => void;
  toast: (msg: string, err?: boolean, action?: ToastAction) => void;
  current: Toast | null;
  dismissToast: () => void;
}

const AppCtx = createContext<Ctx | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [roster, setRoster] = useState<Roster | null>(null);
  const [current, setCurrent] = useState<Toast | null>(null);
  const timer = useRef<number>();

  const toast = useCallback((msg: string, err?: boolean, action?: ToastAction) => {
    setCurrent({ msg, err, action });
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setCurrent(null), action ? 6000 : err ? 4500 : 2200);
  }, []);
  const dismissToast = useCallback(() => {
    window.clearTimeout(timer.current);
    setCurrent(null);
  }, []);

  const reloadRoster = useCallback(async () => {
    try {
      const r = await api.roster();
      setRoster(r);
      return r;
    } catch (e) {
      toast((e as Error).message, true);
      return null;
    }
  }, [toast]);

  const value = useMemo(
    () => ({ roster, reloadRoster, setRoster, toast, current, dismissToast }),
    [roster, reloadRoster, toast, current, dismissToast],
  );
  return <AppCtx.Provider value={value}>{children}</AppCtx.Provider>;
}

export function useApp() {
  const c = useContext(AppCtx);
  if (!c) throw new Error("useApp outside provider");
  return c;
}
