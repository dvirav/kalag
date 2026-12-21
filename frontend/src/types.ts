export type Scope = "all" | "team" | "room";
/** null = כולם, "m" = רק בנים, "f" = רק בנות (מי שגרה בחדר שמסומן "חדר בנות") */
export type Gender = "m" | "f" | null;

export interface Team { id: number; name: string; order: number }
export interface Room extends Team { girls: boolean }

export interface Person {
  id: number;
  display_name: string;
  team_id: number | null;
  room_id: number | null;
  active: boolean;
}

export interface Sector {
  id: number;
  name: string;
  scope: Scope;
  units: number;
  cleaners: number;
  icon: string;
  color: string;
  order: number;
  enabled: boolean;
  gender: Gender;
}

export interface AppSettings {
  absence_reasons: string[];
  balance: boolean;
  balance_rooms: boolean;
  balance_teams: boolean;
}

export interface Roster {
  teams: Team[];
  rooms: Room[];
  people: Person[];
  sectors: Sector[];
  settings: AppSettings;
}

export interface SectorSetting { sector_id: number; cleaners: number; units?: number }
export interface Absence { person_id: number; reason: string }

export interface Assignment {
  person_id: number;
  sector_id: number;
  unit_key: string;
  unit_label: string | null;
  manual: boolean;
  locked: boolean;
}

export interface DrawSector {
  id: number;
  name: string;
  scope: Scope;
  units: number;
  cleaners: number;
  icon: string;
  color: string;
  gender?: Gender;
  unit_keys: [string, string | null][];
}

export interface Shortage { sector_id: number; unit_key: string; unit_label: string | null; missing: number }

export interface Draw {
  id: number;
  created_at: string;
  target_date: string; // YYYY-MM-DD
  target_time: string | null;
  status: "draft" | "final";
  published: boolean;
  note: string | null;
  share_token: string | null;
  seed: number | null;
  balance: boolean;
  sectors: DrawSector[];
  assignments: Assignment[];
  absences: Absence[];
  free: number[];
  shortages: Shortage[];
  violations: string[];
  people?: { id: number; display_name: string; team_id: number | null; room_id: number | null }[] | null;
  teams?: Team[] | null;
}

export interface DrawSummary {
  id: number;
  created_at: string;
  target_date: string;
  target_time: string | null;
  status: "draft" | "final";
  published: boolean;
  note: string | null;
  assigned: number;
  absent: number;
  shortage: number;
}

export interface ImportRow {
  line: number;
  raw: string;
  name: string | null;
  team: string | null;
  room: string | null;
  status: "new" | "update" | "same" | "error" | "skip";
  message: string | null;
}

export interface ImportResult {
  rows: ImportRow[];
  new_teams: string[];
  new_rooms: string[];
  deactivated: string[];
  counts: Record<string, number>;
  applied: boolean;
}

export interface PersonStats {
  person_id: number;
  attended: number;
  cleaned: number;
  by_sector: Record<string, number>;
  rate: number | null;
}

export interface Stats {
  draws: number;
  people: PersonStats[];
  sectors: { id: number; name: string; color: string; icon: string }[];
}

export interface ImportantArea {
  key: string;
  name: string;
  icon: string;
  color: string;
  text: string;
  updated_at: string | null;
}
