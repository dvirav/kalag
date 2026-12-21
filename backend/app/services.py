"""לוגיקה שמחברת בין ה-DB לאלגוריתם: הרצת הגרלה, היסטוריה, בניית תגובה."""

from __future__ import annotations

import secrets
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from . import algorithm as alg
from . import models as m
from . import schemas as s
from .seed_data import ABSENCE_REASONS

DEFAULT_SETTINGS = {
    "absence_reasons": ABSENCE_REASONS,
    "balance": True,
    "balance_rooms": True,
    "balance_teams": True,
}


# ------------------------------------------------------------------ הגדרות


def get_settings_dict(db: Session) -> dict:
    out = dict(DEFAULT_SETTINGS)
    for row in db.scalars(select(m.Setting)):
        out[row.key] = row.value
    return out


def set_setting(db: Session, key: str, value) -> None:
    row = db.get(m.Setting, key)
    if row is None:
        db.add(m.Setting(key=key, value=value))
    else:
        row.value = value


# ------------------------------------------------------------------ רשימה


def ordered(db: Session, model):
    return list(db.scalars(select(model).order_by(model.order, model.id)))


def roster_out(db: Session) -> s.RosterOut:
    return s.RosterOut(
        teams=[s.TeamOut.model_validate(t) for t in ordered(db, m.Team)],
        rooms=[s.RoomOut.model_validate(r) for r in ordered(db, m.Room)],
        people=[
            s.PersonOut.model_validate(p)
            for p in db.scalars(select(m.Person).order_by(m.Person.display_name))
        ],
        sectors=[s.SectorOut.model_validate(x) for x in ordered(db, m.Sector)],
        settings=get_settings_dict(db),
    )


# ------------------------------------------------------------------ היסטוריה


def compute_history(db: Session, exclude_draw_id: Optional[int] = None) -> dict:
    """היסטוריה לכל צוער, רק ממסדרים שסומנו כ'בוצע' (final)."""
    hist: dict[int, alg.PersonHistory] = {}
    q = (
        select(m.Draw)
        .where(m.Draw.status == "final")
        .options(selectinload(m.Draw.assignments), selectinload(m.Draw.absences))
    )
    for d in db.scalars(q):
        if d.id == exclude_draw_id:
            continue
        absent = {a.person_id for a in d.absences}
        for pid in d.settings_snapshot.get("pool", []):
            if pid not in absent:
                hist.setdefault(pid, alg.PersonHistory()).attended += 1
        for a in d.assignments:
            h = hist.setdefault(a.person_id, alg.PersonHistory())
            h.cleaned += 1
            h.by_sector[a.sector_id] = h.by_sector.get(a.sector_id, 0) + 1
    return hist


# ------------------------------------------------------------------ הגרלה


def _sector_configs(db: Session, overrides: Optional[list[s.SectorSetting]]) -> list[m.Sector]:
    """הגזרות הפעילות, עם המספרים של היום (אם נשלחו). מחזיר אובייקטים מנותקים."""
    sectors = [x for x in ordered(db, m.Sector) if x.enabled]
    by_id = {x.id: x for x in sectors}
    vals = {x.id: (x.cleaners, x.units) for x in sectors}
    for o in overrides or []:
        if o.sector_id not in by_id:
            raise HTTPException(422, f"גזרה {o.sector_id} לא קיימת או לא פעילה")
        vals[o.sector_id] = (o.cleaners, o.units or by_id[o.sector_id].units)
    out = []
    for x in sectors:
        c, u = vals[x.id]
        out.append(
            m.Sector(
                id=x.id, name=x.name, scope=x.scope, units=u, cleaners=c,
                icon=x.icon, color=x.color, order=x.order, enabled=True, gender=x.gender,
            )
        )
    return out


def _snapshot_sectors(sectors: list[m.Sector], teams, rooms) -> list[dict]:
    out = []
    for x in sectors:
        a = alg.Sector(x.id, x.name, x.scope, x.cleaners, x.units, gender=x.gender)
        units = alg.build_units(a, teams, rooms)
        out.append(
            dict(
                id=x.id, name=x.name, scope=x.scope, units=x.units, cleaners=x.cleaners,
                icon=x.icon, color=x.color, gender=x.gender,
                unit_keys=[[u.key, u.label] for u in units],
            )
        )
    return out


def _girls_rooms(db: Session) -> set[int]:
    return set(db.scalars(select(m.Room.id).where(m.Room.girls.is_(True))))


def _validate_absences(db: Session, absences: list[s.AbsenceIn]) -> list[s.AbsenceIn]:
    ids = {p.id for p in db.scalars(select(m.Person))}
    seen = {}
    for a in absences:
        if a.person_id not in ids:
            raise HTTPException(422, f"צוער {a.person_id} לא קיים")
        seen[a.person_id] = a  # האחרון קובע
    return list(seen.values())


def run_draw(
    db: Session,
    draw: m.Draw,
    sector_settings: Optional[list[s.SectorSetting]],
    absences: list[s.AbsenceIn],
    seed: Optional[int],
    balance: Optional[bool],
    locks: list[alg.Lock] = (),
) -> None:
    """מריץ את האלגוריתם וממלא את draw (שיבוצים, היעדרויות, snapshot)."""
    cfg = get_settings_dict(db)
    if balance is None:
        balance = bool(cfg.get("balance", True))
    balance_rooms = bool(cfg.get("balance_rooms", True))
    balance_teams = bool(cfg.get("balance_teams", True))
    absences = _validate_absences(db, absences)

    teams = [alg.Named(t.id, t.name) for t in ordered(db, m.Team)]
    rooms = [alg.Named(r.id, r.name) for r in ordered(db, m.Room)]
    people_rows = list(db.scalars(select(m.Person).where(m.Person.active.is_(True))))
    girls_rooms = _girls_rooms(db)
    people = [alg.Person(p.id, p.team_id, p.room_id, p.room_id in girls_rooms) for p in people_rows]
    sectors = _sector_configs(db, sector_settings)
    alg_sectors = [
        alg.Sector(x.id, x.name, x.scope, x.cleaners, x.units, gender=x.gender) for x in sectors
    ]
    history = compute_history(db, exclude_draw_id=draw.id) if balance else {}

    res = alg.assign(
        people, alg_sectors, teams, rooms,
        absent={a.person_id for a in absences},
        history=history, seed=seed, balance=balance, balance_rooms=balance_rooms,
        balance_teams=balance_teams, locks=locks,
    )

    draw.settings_snapshot = {
        "sectors": _snapshot_sectors(sectors, teams, rooms),
        "pool": [p.id for p in people],
        "seed": res.seed,
        "balance": balance,
        "balance_rooms": balance_rooms,
        "balance_teams": balance_teams,
    }
    draw.assignments.clear()
    draw.absences.clear()
    db.flush()
    for a in res.assignments:
        draw.assignments.append(
            m.Assignment(
                person_id=a.person_id, sector_id=a.sector_id, unit_key=a.unit_key,
                unit_label=a.unit_label, locked=a.locked, manual=False,
            )
        )
    for a in absences:
        draw.absences.append(m.Absence(person_id=a.person_id, reason=a.reason))


def new_token() -> str:
    return secrets.token_urlsafe(16)


def locks_of(draw: m.Draw) -> list[alg.Lock]:
    return [
        alg.Lock(a.person_id, a.sector_id, a.unit_key)
        for a in draw.assignments
        if a.locked
    ]


def current_sector_settings(draw: m.Draw) -> list[s.SectorSetting]:
    return [
        s.SectorSetting(
            sector_id=x["id"], cleaners=x["cleaners"], units=x["units"]
        )
        for x in draw.settings_snapshot.get("sectors", [])
    ]


# ------------------------------------------------------------------ תגובה


def _alg_world(db: Session, snap_sectors: list[dict]):
    teams = [alg.Named(t.id, t.name) for t in ordered(db, m.Team)]
    rooms = [alg.Named(r.id, r.name) for r in ordered(db, m.Room)]
    girls_rooms = _girls_rooms(db)
    people = [
        alg.Person(p.id, p.team_id, p.room_id, p.room_id in girls_rooms)
        for p in db.scalars(select(m.Person))
    ]
    sectors = [
        alg.Sector(x["id"], x["name"], x["scope"], x["cleaners"], x["units"], gender=x.get("gender"))
        for x in snap_sectors
    ]
    return people, sectors, teams, rooms


def compute_violations(db: Session, draw: m.Draw) -> list[str]:
    snap = draw.settings_snapshot.get("sectors", [])
    people, sectors, teams, rooms = _alg_world(db, snap)
    names = {p.id: p.display_name for p in db.scalars(select(m.Person))}
    sector_ids = {x["id"] for x in snap}
    known_units = {(x["id"], k) for x in snap for k, _ in x["unit_keys"]}
    out = []
    for a in draw.assignments:
        if a.sector_id not in sector_ids or (a.sector_id, a.unit_key) not in known_units:
            out.append(f"{names.get(a.person_id, a.person_id)} משובץ ליחידה שלא קיימת במסדר")
    as_alg = [
        alg.Assignment(a.person_id, a.sector_id, a.unit_key, a.unit_label, a.locked)
        for a in draw.assignments
        if (a.sector_id, a.unit_key) in known_units
    ]
    raw = alg.violations(as_alg, people, sectors, teams, rooms, {x.person_id for x in draw.absences})
    for v in raw:
        # מחליפים מזהי צוערים בשמות
        for pid, n in names.items():
            v = v.replace(f"צוער {pid} ", f"{n} ")
        out.append(v)
    return out


def draw_out(db: Session, draw: m.Draw, *, public: bool = False) -> s.DrawOut:
    snap = draw.settings_snapshot or {}
    sectors = snap.get("sectors", [])
    absent = {a.person_id for a in draw.absences}
    assigned = {a.person_id for a in draw.assignments}
    pool = snap.get("pool", [])
    free = [pid for pid in pool if pid not in absent and pid not in assigned]

    count: dict = {}
    for a in draw.assignments:
        count[(a.sector_id, a.unit_key)] = count.get((a.sector_id, a.unit_key), 0) + 1
    shortages = []
    for x in sectors:
        for key, label in x["unit_keys"]:
            n = count.get((x["id"], key), 0)
            if x["cleaners"] > n:
                shortages.append(
                    s.ShortageOut(sector_id=x["id"], unit_key=key, unit_label=label, missing=x["cleaners"] - n)
                )

    sector_order = {x["id"]: i for i, x in enumerate(sectors)}
    unit_order = {(x["id"], k): i for x in sectors for i, (k, _) in enumerate(x["unit_keys"])}
    asg = sorted(
        draw.assignments,
        key=lambda a: (
            sector_order.get(a.sector_id, 999),
            unit_order.get((a.sector_id, a.unit_key), 999),
            a.id or 0,
        ),
    )

    out = s.DrawOut(
        id=draw.id,
        created_at=draw.created_at,
        target_date=draw.target_date,
        target_time=draw.target_time,
        status=draw.status,
        published=draw.published_at is not None,
        note=draw.note,
        share_token=None if public else draw.share_token,
        seed=None if public else snap.get("seed"),
        balance=snap.get("balance", True),
        sectors=[s.DrawSector(**x) for x in sectors],
        assignments=[
            s.AssignmentIO(
                person_id=a.person_id, sector_id=a.sector_id, unit_key=a.unit_key,
                unit_label=a.unit_label, manual=a.manual, locked=a.locked,
            )
            for a in asg
        ],
        # צופים (בלי קוד) רואים רק את השיבוץ — לא מי לא משתתף (וסיבתו) ולא מי פנוי
        absences=[] if public else [s.AbsenceIn(person_id=a.person_id, reason=a.reason) for a in draw.absences],
        free=[] if public else free,
        shortages=shortages,
        violations=[] if public else compute_violations(db, draw),
    )
    if public:
        people = db.scalars(select(m.Person).where(m.Person.id.in_(assigned)))
        out.people = [
            {"id": p.id, "display_name": p.display_name, "team_id": p.team_id, "room_id": p.room_id}
            for p in people
        ]
        out.teams = [s.TeamOut.model_validate(t) for t in ordered(db, m.Team)]
    return out


def draw_summary(draw: m.Draw) -> s.DrawSummary:
    snap = draw.settings_snapshot or {}
    count: dict = {}
    for a in draw.assignments:
        count[(a.sector_id, a.unit_key)] = count.get((a.sector_id, a.unit_key), 0) + 1
    shortage = sum(
        max(0, x["cleaners"] - count.get((x["id"], k), 0))
        for x in snap.get("sectors", [])
        for k, _ in x["unit_keys"]
    )
    return s.DrawSummary(
        id=draw.id, created_at=draw.created_at, target_date=draw.target_date,
        target_time=draw.target_time, status=draw.status, note=draw.note,
        published=draw.published_at is not None, assigned=len(draw.assignments), absent=len(draw.absences), shortage=shortage,
    )
