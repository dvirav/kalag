"""אלגוריתם השיבוץ למסדר — פונקציה טהורה, בלי DB ובלי I/O.

הרעיון: בעיית השמה (assignment problem) שנפתרת באלגוריתם ההונגרי
(scipy.optimize.linear_sum_assignment).

שורות:
  * "מקומות אמיתיים" — כל יחידה של כל גזרה, כפול מספר המנקים ביחידה.
  * "מקומות פנויים" — לכל חדר, כמה מדייריו צריכים להישאר פנויים כדי שהעומס
    יתחלק שוויונית בין החדרים (מכסה יחסית למספר הדיירים הזמינים).
עמודות:
  * צוערים זמינים.
  * עמודות דמה ל"חסר", רק למקומות אמיתיים.

עלות מקום אמיתי לצוער חוקי:
    2 * (כמה ניקה, מנורמל לנוכחות) + 2 * (כמה ניקה את אותה גזרה, מנורמל) + random()
עלות מקום פנוי: 0 לדייר החדר, ROOM_PENALTY לדייר של חדר אחר
(אילוץ "רך": מאוזן כמעט תמיד, אבל לא חוסם פתרון).

עומדים: כל יחידה מתפצלת למקומות "עומד" ו"מנקה". במקום "עומד" העלות כוללת גם
    2 * (כמה עמד, מנורמל)
כך מי שעמד הכי מעט הופך לעומד — באיזון גלובלי ולא רק בתוך היחידה.
"""

from __future__ import annotations

import random as _random
from dataclasses import dataclass, field
from typing import Hashable, Iterable, Literal, Optional, Sequence

import numpy as np
from scipy.optimize import linear_sum_assignment

Scope = Literal["all", "team", "room"]
Id = Hashable

INVALID = 1e9  # שיבוץ שמפר אילוץ קשה
SHORTAGE = 1e6  # השארת מקום ריק ("חסר")
ROOM_PENALTY = 6.0  # צוער מחדר אחר "תופס" מקום פנוי של חדר אחר
FAIR_WEIGHT = 2.0  # משקל ניקיון כולל
SECTOR_WEIGHT = 2.0  # משקל ניקיון באותה גזרה
STAND_WEIGHT = 2.0  # משקל עמידה (רק במקומות "עומד")


# ---------------------------------------------------------------- קלט/פלט


@dataclass(frozen=True)
class Person:
    id: Id
    team_id: Optional[Id] = None
    room_id: Optional[Id] = None


@dataclass(frozen=True)
class Unit:
    """יחידה אחת לשיבוץ: למשל 'חדר 110' או 'צוות ממן'."""

    key: str  # מזהה יציב, למשל "room:3"
    label: Optional[str]  # לתצוגה: "חדר 110" / "צוות ממן" / None
    team_id: Optional[Id] = None  # אם מוגדר — רק אנשי הצוות
    room_id: Optional[Id] = None  # אם מוגדר — רק דיירי החדר


@dataclass(frozen=True)
class Sector:
    id: Id
    name: str
    scope: Scope
    cleaners: int
    standers: int
    units: int = 1  # רלוונטי רק ל-scope="all"
    enabled: bool = True


@dataclass(frozen=True)
class Named:
    id: Id
    name: str


@dataclass
class PersonHistory:
    attended: int = 0  # בכמה מסדרים סופיים היה זמין (לא נעדר)
    cleaned: int = 0  # כמה פעמים שובץ לגזרה כלשהי
    stood: int = 0  # כמה פעמים היה עומד
    by_sector: dict = field(default_factory=dict)  # sector_id -> כמה פעמים


@dataclass(frozen=True)
class Lock:
    """שיבוץ נעול: הגרלה חוזרת לא מזיזה אותו."""

    person_id: Id
    sector_id: Id
    unit_key: str
    is_stander: bool = False


@dataclass(frozen=True)
class Assignment:
    person_id: Id
    sector_id: Id
    unit_key: str
    unit_label: Optional[str]
    is_stander: bool
    locked: bool = False


@dataclass(frozen=True)
class Shortage:
    sector_id: Id
    unit_key: str
    unit_label: Optional[str]
    missing: int


@dataclass
class DrawResult:
    assignments: list[Assignment]
    free: list[Id]  # זמינים שלא שובצו
    shortages: list[Shortage]
    seed: int


# ---------------------------------------------------------------- עזרים


def build_units(sector: Sector, teams: Sequence[Named], rooms: Sequence[Named]) -> list[Unit]:
    if sector.scope == "room":
        return [Unit(f"room:{r.id}", f"חדר {r.name}", room_id=r.id) for r in rooms]
    if sector.scope == "team":
        return [Unit(f"team:{t.id}", f"צוות {t.name}", team_id=t.id) for t in teams]
    n = max(0, sector.units)
    if n == 1:
        return [Unit("all:1", None)]
    return [Unit(f"all:{i}", str(i)) for i in range(1, n + 1)]


def eligible(person: Person, unit: Unit) -> bool:
    if unit.room_id is not None and person.room_id != unit.room_id:
        return False
    if unit.team_id is not None and person.team_id != unit.team_id:
        return False
    return True


class _Normalizer:
    """ממיר ספירות היסטוריה ל"ספירה אפקטיבית": קצב לכל מסדר שבו היה נוכח,
    כפול מספר המסדרים של מי שנכח הכי הרבה. כך מי שהיה ברוחב לא "משלים חוב"."""

    def __init__(self, people: Iterable[Person], history: dict):
        hs = [history.get(p.id) for p in people]
        hs = [h for h in hs if h is not None and h.attended > 0]
        self.max_att = max((h.attended for h in hs), default=0)
        tot_att = sum(h.attended for h in hs)
        self.mean_clean = sum(h.cleaned for h in hs) / tot_att if tot_att else 0.0
        self.mean_stood = sum(h.stood for h in hs) / tot_att if tot_att else 0.0
        self.history = history

    def _scale(self, count: float, attended: int, mean_rate: float) -> float:
        if attended <= 0:
            # צוער חדש: מניחים שהוא בממוצע
            return mean_rate * self.max_att
        return count * self.max_att / attended

    def cleaned(self, pid) -> float:
        h = self.history.get(pid)
        if h is None:
            return self._scale(0, 0, self.mean_clean)
        return self._scale(h.cleaned, h.attended, self.mean_clean)

    def stood(self, pid) -> float:
        h = self.history.get(pid)
        if h is None:
            return self._scale(0, 0, self.mean_stood)
        return self._scale(h.stood, h.attended, self.mean_stood)

    def sector(self, pid, sector_id) -> float:
        h = self.history.get(pid)
        if h is None or h.attended <= 0:
            return 0.0
        return self._scale(h.by_sector.get(sector_id, 0), h.attended, 0.0)


def _room_quotas(
    avail_by_room: dict, total_slots: int, rng: _random.Random, load: Optional[dict] = None
) -> dict:
    """כמה מקומות (בסך הכל) כל חדר "אמור" לתת — יחסית למספר הדיירים הזמינים.
    השארית (מקומות "עודפים" אחרי עיגול) הולכת לחדרים שדייריהם ניקו הכי מעט
    עד היום (load = ממוצע ניקיונות מנורמל לדייר), ואז לשארית הגדולה, ואז אקראי."""
    load = load or {}
    n = sum(avail_by_room.values())
    if n == 0:
        return {r: 0 for r in avail_by_room}
    total = min(total_slots, n)
    exact = {r: a * total / n for r, a in avail_by_room.items()}
    q = {r: int(v) for r, v in exact.items()}
    left = total - sum(q.values())
    order = sorted(
        avail_by_room,
        key=lambda r: (load.get(r, 0.0) - (exact[r] - q[r]), rng.random()),
    )
    for r in order[:left]:
        q[r] += 1
    return q


# ---------------------------------------------------------------- האלגוריתם


def assign(
    people: Sequence[Person],
    sectors: Sequence[Sector],
    teams: Sequence[Named],
    rooms: Sequence[Named],
    absent: Iterable[Id] = (),
    history: Optional[dict] = None,
    seed: Optional[int] = None,
    balance: bool = True,
    balance_rooms: bool = True,
    locks: Sequence[Lock] = (),
) -> DrawResult:
    """מגריל שיבוץ. דטרמיניסטי עבור אותו seed."""
    if seed is None:
        seed = _random.SystemRandom().randrange(2**31)
    rng = _random.Random(seed)
    history = history or {}
    absent = set(absent)

    available = [p for p in people if p.id not in absent]
    by_id = {p.id: p for p in available}
    norm = _Normalizer(available, history)

    # --- יחידות ומקומות
    units_of: dict = {}  # sector_id -> [Unit]
    for s in sectors:
        if s.enabled and s.cleaners > 0:
            units_of[s.id] = build_units(s, teams, rooms)
    sector_by_id = {s.id: s for s in sectors}

    # --- נעילות: מורידים מהבעיה. נעילה לא חוקית (נעדר/יחידה לא קיימת) — מתעלמים.
    valid_locks: list[Lock] = []
    lock_count: dict = {}  # (sector_id, unit_key) -> [עומדים נעולים, מנקים נעולים]
    for lk in locks:
        units = {u.key for u in units_of.get(lk.sector_id, [])}
        if lk.person_id not in by_id or lk.unit_key not in units:
            continue
        if any(v.person_id == lk.person_id for v in valid_locks):
            continue
        s = sector_by_id[lk.sector_id]
        k = (lk.sector_id, lk.unit_key)
        c = lock_count.setdefault(k, [0, 0])
        if c[0] + c[1] >= s.cleaners:
            continue
        stander = lk.is_stander and c[0] < s.standers
        c[0 if stander else 1] += 1
        valid_locks.append(Lock(lk.person_id, lk.sector_id, lk.unit_key, stander))
    locked_ids = {lk.person_id for lk in valid_locks}

    # כל יחידה מתפצלת למקומות "עומד" ולמקומות "מנקה", כך שגם העמידה מאוזנת גלובלית
    slots: list[tuple] = []  # (sector, unit, is_stander_slot)
    for s in sectors:
        for u in units_of.get(s.id, []):
            ls, ln = lock_count.get((s.id, u.key), [0, 0])
            st_rows = max(0, s.standers - ls)
            reg_rows = (s.cleaners - s.standers) - ln
            if reg_rows < 0:
                st_rows += reg_rows
                reg_rows = 0
            slots += [(s, u, True)] * max(0, st_rows) + [(s, u, False)] * reg_rows

    free_people = [p for p in available if p.id not in locked_ids]
    rng.shuffle(free_people)  # שלא יהיה תלות בסדר הקלט

    # --- מכסות לחדרים (לפי כל הזמינים, כולל נעולים)
    group = (lambda p: p.room_id) if balance_rooms else (lambda p: None)
    avail_by_room: dict = {}
    for p in available:
        avail_by_room[group(p)] = avail_by_room.get(group(p), 0) + 1
    load: dict = {}
    if balance:
        for p in available:
            load[group(p)] = load.get(group(p), 0.0) + norm.cleaned(p.id) / avail_by_room[group(p)]
    quotas = _room_quotas(avail_by_room, len(slots) + len(valid_locks), rng, load)
    for lk in valid_locks:
        quotas[group(by_id[lk.person_id])] -= 1
    remaining_by_room: dict = {}
    for p in free_people:
        remaining_by_room[group(p)] = remaining_by_room.get(group(p), 0) + 1
    free_rows: list = []  # room_id לכל מקום פנוי
    for g, n in remaining_by_room.items():
        free_rows.extend([g] * max(0, n - max(0, quotas.get(g, 0))))
    n_people = len(free_people)
    max_free = max(0, n_people - min(len(slots), n_people))
    if len(free_rows) > max_free:
        rng.shuffle(free_rows)
        free_rows = free_rows[:max_free]

    # --- מטריצת עלויות
    n_slots = len(slots)
    n_rows = n_slots + len(free_rows)
    n_cols = n_people + n_slots
    cost = np.full((max(n_rows, 1), max(n_cols, 1)), INVALID)
    if n_rows and n_cols:
        rnd = np.array([[rng.random() for _ in range(n_people)] for _ in range(n_rows)])
        if balance:
            base = [norm.cleaned(p.id) for p in free_people]
            stood = [norm.stood(p.id) for p in free_people]
        for i, (s, u, is_st) in enumerate(slots):
            for j, p in enumerate(free_people):
                if not eligible(p, u):
                    continue
                c = rnd[i, j]
                if balance:
                    c += FAIR_WEIGHT * base[j] + SECTOR_WEIGHT * norm.sector(p.id, s.id)
                    if is_st:
                        c += STAND_WEIGHT * stood[j]
                cost[i, j] = c
            # דמה "חסר" ייעודי למקום. חוסר בעומד יקר יותר — קודם ממלאים עומדים.
            cost[i, n_people + i] = SHORTAGE * (2 if is_st else 1)
        for k, g in enumerate(free_rows):
            i = n_slots + k
            for j, p in enumerate(free_people):
                cost[i, j] = rnd[i, j] * 1e-3 + (0.0 if group(p) == g else ROOM_PENALTY)
        rows, cols = linear_sum_assignment(cost[:n_rows, :n_cols])
    else:
        rows, cols = [], []

    # --- תוצאה
    members: dict = {}  # (sector_id, unit_key) -> [[person_id, locked, is_stander]]
    for lk in valid_locks:
        members.setdefault((lk.sector_id, lk.unit_key), []).append(
            [lk.person_id, True, lk.is_stander]
        )
    assigned = set(locked_ids)
    for i, j in zip(rows, cols):
        if i >= n_slots or j >= n_people:
            continue
        assert cost[i, j] < INVALID, "שיבוץ לא חוקי — באג באלגוריתם"
        s, u, is_st = slots[i]
        pid = free_people[j].id
        members.setdefault((s.id, u.key), []).append([pid, False, is_st])
        assigned.add(pid)

    assignments: list[Assignment] = []
    shortages: list[Shortage] = []
    for s in sectors:
        for u in units_of.get(s.id, []):
            mem = members.get((s.id, u.key), [])
            _fix_standers(mem, s.standers, norm, rng)
            for pid, locked, is_st in mem:
                assignments.append(Assignment(pid, s.id, u.key, u.label, is_st, locked))
            if len(mem) < s.cleaners:
                shortages.append(Shortage(s.id, u.key, u.label, s.cleaners - len(mem)))

    free = [p.id for p in available if p.id not in assigned]
    return DrawResult(assignments, free, shortages, seed)


def _fix_standers(mem: list, n: int, norm: _Normalizer, rng) -> None:
    """במקרי קצה (חוסר, נעילות) מספר העומדים ביחידה עלול לצאת לא נכון — מתקנים."""
    want = min(n, len(mem))
    have = [m for m in mem if m[2]]
    if len(have) > want:  # יותר מדי: מורידים קודם לא-נעולים
        for m in sorted(have, key=lambda m: (m[1], -norm.stood(m[0])))[: len(have) - want]:
            m[2] = False
    elif len(have) < want:  # חסר: מקדמים את מי שעמד הכי מעט, קודם לא-נעולים
        cand = sorted((m for m in mem if not m[2]), key=lambda m: (m[1], norm.stood(m[0]), rng.random()))
        for m in cand[: want - len(have)]:
            m[2] = True


# ---------------------------------------------------------------- בדיקת שיבוץ ידני


def violations(
    result_assignments: Sequence[Assignment],
    people: Sequence[Person],
    sectors: Sequence[Sector],
    teams: Sequence[Named],
    rooms: Sequence[Named],
    absent: Iterable[Id] = (),
) -> list[str]:
    """מחזיר רשימת הפרות אילוצים (בעברית) — לשימוש בהחלפות ידניות ובבדיקות."""
    out: list[str] = []
    by_id = {p.id: p for p in people}
    absent = set(absent)
    sector_by_id = {s.id: s for s in sectors}
    unit_by_key = {}
    for s in sectors:
        for u in build_units(s, teams, rooms):
            unit_by_key[(s.id, u.key)] = u
    seen: set = set()
    count: dict = {}
    stand: dict = {}
    for a in result_assignments:
        if a.person_id in seen:
            out.append(f"צוער {a.person_id} משובץ יותר מפעם אחת")
        seen.add(a.person_id)
        if a.person_id in absent:
            out.append(f"צוער {a.person_id} מסומן כלא משתתף אבל משובץ")
        p = by_id.get(a.person_id)
        u = unit_by_key.get((a.sector_id, a.unit_key))
        s = sector_by_id.get(a.sector_id)
        if p is None or u is None or s is None:
            out.append(f"שיבוץ לא מוכר: {a}")
            continue
        if not eligible(p, u):
            what = "לא גר ב" + (u.label or "") if u.room_id is not None else "לא שייך ל" + (u.label or "")
            out.append(f"צוער {a.person_id} {what}")
        k = (a.sector_id, a.unit_key)
        count[k] = count.get(k, 0) + 1
        stand[k] = stand.get(k, 0) + (1 if a.is_stander else 0)
    for (sid, key), n in count.items():
        s = sector_by_id.get(sid)
        if s and n > s.cleaners:
            out.append(f"{s.name} {unit_by_key[(sid, key)].label or ''}: {n} מנקים במקום {s.cleaners}".strip())
        if s and stand.get((sid, key), 0) > s.standers:
            out.append(f"{s.name}: יותר מדי עומדים")
    return out
