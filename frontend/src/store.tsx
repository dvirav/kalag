import { createContext, useCallback, useContext, useMemo, useRef, useState } from "react";
import { api } from "./api";
import type { Roster } from "./types";

interface Toast { msg: string; err?: boolean }

interface Ctx {
  roster: Roster | null;
  reloadRoster: () => Promise<Roster | null>;
  setRoster: (r: Roster) => void;
  toast: (msg: string, err?: boolean) => void;
  current: Toast | null;
}

const AppCtx = createContext<Ctx | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [roster, setRoster] = useState<Roster | null>(null);
  const [current, setCurrent] = useState<Toast | null>(null);
  const timer = useRef<number>();

  const toast = useCallback((msg: string, err?: boolean) => {
    setCurrent({ msg, err });
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setCurrent(null), err ? 4500 : 2200);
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

  const value = useMemo(() => ({ roster, reloadRoster, setRoster, toast, current }), [roster, reloadRoster, toast, current]);
  return <AppCtx.Provider value={value}>{children}</AppCtx.Provider>;
}

export function useApp() {
  const c = useContext(AppCtx);
  if (!c) throw new Error("useApp outside provider");
  return c;
}
