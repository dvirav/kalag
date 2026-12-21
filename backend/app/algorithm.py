"""אלגוריתם השיבוץ למסדר — פונקציה טהורה, בלי DB ובלי I/O.

הרעיון: בעיית השמה (assignment problem) שנפתרת באלגוריתם ההונגרי
(scipy.optimize.linear_sum_assignment).

שורות:
  * "מקומות אמיתיים" — כל יחידה של כל גזרה, כפול מספר המנקים ביחידה.
  * "מקומות פנויים" — לכל תא (חדר × צוות), כמה מאנשיו צריכים להישאר פנויים כדי
    שבכל מסדר העומס יתחלק שוויונית גם בין החדרים וגם בין הצוותים (מכסה יחסית
    למספר הזמינים; ראו _cell_quotas).
עמודות:
  * צוערים זמינים.
  * עמודות דמה ל"חסר", רק למקומות אמיתיים.

עלות מקום אמיתי לצוער חוקי:
    2 * (כמה ניקה, מנורמל לנוכחות) + 2 * (כמה ניקה את אותה גזרה, מנורמל) + random()
עלות מקום פנוי: 0 למי שבתא, ROOM_PENALTY אם מחדר אחר, TEAM_PENALTY אם מצוות אחר
(אילוצים "רכים": מאוזן כמעט תמיד, אבל לא חוסם פתרון).
"""

from __future__ import annotations

import random as _random
from dataclasses import dataclass, field
from typing import Hashable, Iterable, Literal, Optional, Sequence

import numpy as np
from scipy.optimize import linear_sum_assignment, linprog

Scope = Literal["all", "team", "room"]
Gender = Optional[Literal["m", "f"]]  # None = כולם; "f" = רק דיירות חדר בנות; "m" = כל השאר
Id = Hashable

INVALID = 1e9  # שיבוץ שמפר אילוץ קשה
SHORTAGE = 1e6  # השארת מקום ריק ("חסר")
ROOM_PENALTY = 6.0  # צוער מחדר אחר "תופס" מקום פנוי של חדר אחר
TEAM_PENALTY = 6.0  # צוער מצוות אחר "תופס" מקום פנוי של צוות אחר
BIG = 1e4  # עלות לחריגה מהרצפה/תקרה של תא בעיגול המבוקר
FAIR_WEIGHT = 2.0  # משקל ניקיון כולל
SECTOR_WEIGHT = 2.0  # משקל ניקיון באותה גזרה


# ---------------------------------------------------------------- קלט/פלט


@dataclass(frozen=True)
class Person:
    id: Id
    team_id: Optional[Id] = None
    room_id: Optional[Id] = None
    girl: bool = False  # גרה בחדר שמסומן "חדר בנות"


@dataclass(frozen=True)
class Unit:
    """יחידה אחת לשיבוץ: למשל 'חדר 110' או 'צוות ממן'."""

    key: str  # מזהה יציב, למשל "room:3"
    label: Optional[str]  # לתצוגה: "חדר 110" / "צוות ממן" / None
    team_id: Optional[Id] = None  # אם מוגדר — רק אנשי הצוות
    room_id: Optional[Id] = None  # אם מוגדר — רק דיירי החדר
    gender: Gender = None  # אם מוגדר — רק בנות / רק בנים


@dataclass(frozen=True)
class Sector:
    id: Id
    name: str
    scope: Scope
    cleaners: int
    units: int = 1  # רלוונטי רק ל-scope="all"
    enabled: bool = True
    gender: Gender = None  # רק ל-scope="all": מגורי בנים / מגורי בנות


@dataclass(frozen=True)
class Named:
    id: Id
    name: str


@dataclass
class PersonHistory:
    attended: int = 0  # בכמה מסדרים סופיים היה זמין (לא נעדר)
    cleaned: int = 0  # כמה פעמים שובץ לגזרה כלשהי
    by_sector: dict = field(default_factory=dict)  # sector_id -> כמה פעמים


@dataclass(frozen=True)
class Lock:
    """שיבוץ נעול: הגרלה חוזרת לא מזיזה אותו."""

    person_id: Id
    sector_id: Id
    unit_key: str


@dataclass(frozen=True)
class Assignment:
    person_id: Id
    sector_id: Id
    unit_key: str
    unit_label: Optional[str]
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
    g = sector.gender
    if n == 1:
        return [Unit("all:1", None, gender=g)]
    return [Unit(f"all:{i}", str(i), gender=g) for i in range(1, n + 1)]


def eligible(person: Person, unit: Unit) -> bool:
    if unit.room_id is not None and person.room_id != unit.room_id:
        return False
    if unit.team_id is not None and person.team_id != unit.team_id:
        return False
    if unit.gender == "f" and not person.girl:
        return False
    if unit.gender == "m" and person.girl:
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


def _cell_quotas(
    avail: dict, room_q: dict, team_q: dict, rng: _random.Random, load: Optional[dict] = None
) -> Optional[dict]:
    """מכסה לכל תא (חדר, צוות) כך שסכומי השורות = room_q וסכומי העמודות = team_q,
    וכל תא קרוב ככל האפשר לחלק היחסי שלו (עיגול "מבוקר" דו-ממדי).
    מי מעוגל למעלה: התא שאנשיו ניקו הכי מעט (load), ואז השבר הגדול, ואז אקראי —
    אחרת תא של אדם אחד היה נופל תמיד לאותו צד.
    זו בעיית תובלה — המטריצה אוניםודולרית, ולכן פתרון הקודקוד של linprog שלם."""
    load = load or {}
    cells = [c for c, a in avail.items() if a > 0]
    n = sum(avail[c] for c in cells)
    total = sum(room_q.values())
    if not cells or total <= 0:
        return {c: 0 for c in cells}
    exact = {c: avail[c] * total / n for c in cells}
    lo = {c: int(exact[c]) for c in cells}
    # משתנים לכל תא: up1 ∈ [0,1] (עיגול למעלה, זול לפי השבר), up2 (עוד למעלה, יקר), down (מתחת לרצפה, יקר)
    costs, bounds = [], []
    for c in cells:
        frac = exact[c] - lo[c]
        costs += [load.get(c, 0.0) - frac + rng.random() * 1e-3, BIG, BIG + frac]
        bounds += [(0, min(1, avail[c] - lo[c])), (0, max(0, avail[c] - lo[c] - 1)), (0, lo[c])]
    rows_ = sorted({c[0] for c in cells}, key=repr)
    teams_ = sorted({c[1] for c in cells}, key=repr)
    a_eq, b_eq = [], []
    for key, idx, target in [(r, 0, room_q) for r in rows_] + [(t, 1, team_q) for t in teams_]:
        row = []
        for c in cells:
            v = 1.0 if c[idx] == key else 0.0
            row += [v, v, -v]
        a_eq.append(row)
        b_eq.append(target.get(key, 0) - sum(lo[c] for c in cells if c[idx] == key))
    res = linprog(costs, A_eq=a_eq, b_eq=b_eq, bounds=bounds, method="highs-ds")
    if res.status != 0:  # לא אמור לקרות; בכל מקרה — מוותרים על האיזון הכפול
        return None
    x = np.rint(res.x).astype(int)
    return {c: lo[c] + x[3 * i] + x[3 * i + 1] - x[3 * i + 2] for i, c in enumerate(cells)}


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
    balance_teams: bool = True,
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
    lock_count: dict = {}  # (sector_id, unit_key) -> כמה נעולים
    for lk in locks:
        units = {u.key for u in units_of.get(lk.sector_id, [])}
        if lk.person_id not in by_id or lk.unit_key not in units:
            continue
        if any(v.person_id == lk.person_id for v in valid_locks):
            continue
        s = sector_by_id[lk.sector_id]
        k = (lk.sector_id, lk.unit_key)
        if lock_count.get(k, 0) >= s.cleaners:
            continue
        lock_count[k] = lock_count.get(k, 0) + 1
        valid_locks.append(lk)
    locked_ids = {lk.person_id for lk in valid_locks}

    slots: list[tuple] = []  # (sector, unit)
    for s in sectors:
        for u in units_of.get(s.id, []):
            slots += [(s, u)] * max(0, s.cleaners - lock_count.get((s.id, u.key), 0))

    free_people = [p for p in available if p.id not in locked_ids]
    rng.shuffle(free_people)  # שלא יהיה תלות בסדר הקלט

    # --- מכסות: כמה כל חדר וכל צוות "נותנים" (לפי כל הזמינים, כולל נעולים).
    # השארית אחרי עיגול הולכת לחדר/צוות שניקה הכי מעט עד היום.
    room_of = (lambda p: p.room_id) if balance_rooms else (lambda p: None)
    team_of = (lambda p: p.team_id) if balance_teams else (lambda p: None)
    group = lambda p: (room_of(p), team_of(p))  # noqa: E731
    n_needed = len(slots) + len(valid_locks)

    def margin(key_of):
        avail_g: dict = {}
        for p in available:
            avail_g[key_of(p)] = avail_g.get(key_of(p), 0) + 1
        load: dict = {}
        if balance:
            for p in available:
                load[key_of(p)] = load.get(key_of(p), 0.0) + norm.cleaned(p.id) / avail_g[key_of(p)]
        return _room_quotas(avail_g, n_needed, rng, load)

    avail_cell: dict = {}
    for p in available:
        avail_cell[group(p)] = avail_cell.get(group(p), 0) + 1
    cell_load: dict = {}
    if balance:
        for p in available:
            cell_load[group(p)] = cell_load.get(group(p), 0.0) + norm.cleaned(p.id) / avail_cell[group(p)]
    quotas = _cell_quotas(avail_cell, margin(room_of), margin(team_of), rng, cell_load)
    if quotas is None:  # גיבוי: רק חדרים
        team_of = lambda p: None  # noqa: E731
        avail_cell = {}
        for p in available:
            avail_cell[group(p)] = avail_cell.get(group(p), 0) + 1
        quotas = {(r, None): q for r, q in margin(room_of).items()}
    for lk in valid_locks:
        quotas[group(by_id[lk.person_id])] -= 1
    remaining: dict = {}
    for p in free_people:
        remaining[group(p)] = remaining.get(group(p), 0) + 1
    free_rows: list = []  # (room_id, team_id) לכל מקום פנוי
    for g, n in remaining.items():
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
        for i, (s, u) in enumerate(slots):
            for j, p in enumerate(free_people):
                if not eligible(p, u):
                    continue
                c = rnd[i, j]
                if balance:
                    c += FAIR_WEIGHT * base[j] + SECTOR_WEIGHT * norm.sector(p.id, s.id)
                cost[i, j] = c
            cost[i, n_people + i] = SHORTAGE  # דמה "חסר" ייעודי למקום
        for k, (gr, gt) in enumerate(free_rows):
            i = n_slots + k
            for j, p in enumerate(free_people):
                cost[i, j] = (
                    rnd[i, j] * 1e-3
                    + (0.0 if room_of(p) == gr else ROOM_PENALTY)
                    + (0.0 if team_of(p) == gt else TEAM_PENALTY)
                )
        rows, cols = linear_sum_assignment(cost[:n_rows, :n_cols])
    else:
        rows, cols = [], []

    # --- תוצאה
    members: dict = {}  # (sector_id, unit_key) -> [(person_id, locked)]
    for lk in valid_locks:
        members.setdefault((lk.sector_id, lk.unit_key), []).append((lk.person_id, True))
    assigned = set(locked_ids)
    for i, j in zip(rows, cols):
        if i >= n_slots or j >= n_people:
            continue
        assert cost[i, j] < INVALID, "שיבוץ לא חוקי — באג באלגוריתם"
        s, u = slots[i]
        pid = free_people[j].id
        members.setdefault((s.id, u.key), []).append((pid, False))
        assigned.add(pid)

    assignments: list[Assignment] = []
    shortages: list[Shortage] = []
    for s in sectors:
        for u in units_of.get(s.id, []):
            mem = members.get((s.id, u.key), [])
            for pid, locked in mem:
                assignments.append(Assignment(pid, s.id, u.key, u.label, locked))
            if len(mem) < s.cleaners:
                shortages.append(Shortage(s.id, u.key, u.label, s.cleaners - len(mem)))

    free = [p.id for p in available if p.id not in assigned]
    return DrawResult(assignments, free, shortages, seed)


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
            if u.gender is not None:
                where = s.name if s else "הגזרה"
                what = f"לא גר/ה בחדר בנות — לא ל{where}" if u.gender == "f" else f"גרה בחדר בנות — לא ל{where}"
            elif u.room_id is not None:
                what = "לא גר ב" + (u.label or "")
            else:
                what = "לא שייך ל" + (u.label or "")
            out.append(f"צוער {a.person_id} {what}")
        k = (a.sector_id, a.unit_key)
        count[k] = count.get(k, 0) + 1
    for (sid, key), n in count.items():
        s = sector_by_id.get(sid)
        if s and n > s.cleaners:
            where = " ".join(x for x in (s.name, unit_by_key[(sid, key)].label) if x)
            out.append(f"{where}: {n} מנקים במקום {s.cleaners}")
    return out
