"""ייבוא רשימת צוערים מטקסט: "שם, צוות, חדר" לכל שורה, או הדבקה מאקסל (טאבים)."""

from __future__ import annotations

import csv
import io
import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models as m
from . import schemas as s

_HEADER_WORDS = {"שם", "צוות", "חדר", "name", "team", "room"}


def _split(line: str) -> list[str]:
    if "\t" in line:
        parts = line.split("\t")
    else:
        delim = "," if "," in line else (";" if ";" in line else None)
        if delim is None:
            return [line]
        parts = next(csv.reader(io.StringIO(line), delimiter=delim, skipinitialspace=True))
    return [" ".join(p.replace("\u200f", "").replace("\u200e", "").split()) for p in parts]


def _norm_team(v: str) -> str:
    return re.sub(r"^צוות\s+", "", v).strip()


def _norm_room(v: str) -> str:
    return re.sub(r"^חדר\s+", "", v).strip()


def parse_and_apply(db: Session, data: s.ImportIn, dry_run: bool) -> s.ImportOut:
    teams = {t.name: t for t in db.scalars(select(m.Team))}
    rooms = {r.name: r for r in db.scalars(select(m.Room))}
    people = {p.display_name: p for p in db.scalars(select(m.Person))}

    rows: list[s.ImportRow] = []
    seen: dict[str, int] = {}
    new_teams: list[str] = []
    new_rooms: list[str] = []
    lines = data.text.replace("\r\n", "\n").replace("\r", "\n").split("\n")

    for i, raw in enumerate(lines, start=1):
        if not raw.strip():
            continue
        parts = [p for p in _split(raw)]
        while parts and parts[-1] == "":
            parts.pop()
        if not rows and {p.lower() for p in parts} & _HEADER_WORDS and len(parts) >= 2:
            rows.append(s.ImportRow(line=i, raw=raw, status="skip", message="שורת כותרת"))
            continue
        if len(parts) < 3:
            rows.append(
                s.ImportRow(
                    line=i, raw=raw, status="error",
                    message="צריך 3 עמודות: שם, צוות, חדר",
                    name=parts[0] if parts else None,
                )
            )
            continue
        if len(parts) > 3:
            rows.append(s.ImportRow(line=i, raw=raw, status="error", message="יותר מ-3 עמודות", name=parts[0]))
            continue
        name, team, room = parts[0], _norm_team(parts[1]), _norm_room(parts[2])
        row = s.ImportRow(line=i, raw=raw, name=name, team=team, room=room, status="new")
        if not name:
            row.status, row.message = "error", "שם ריק"
        elif len(name) > 60:
            row.status, row.message = "error", "שם ארוך מדי"
        elif not team:
            row.status, row.message = "error", "חסר צוות"
        elif not room:
            row.status, row.message = "error", "חסר חדר"
        elif name in seen:
            row.status, row.message = "error", f"השם כבר מופיע בשורה {seen[name]}"
        if row.status == "error":
            rows.append(row)
            continue
        seen[name] = i
        if team not in teams and team not in new_teams:
            new_teams.append(team)
        if room not in rooms and room not in new_rooms:
            new_rooms.append(room)
        existing = people.get(name)
        if existing is not None:
            changes = []
            if existing.team_id != (teams[team].id if team in teams else None):
                changes.append("צוות")
            if existing.room_id != (rooms[room].id if room in rooms else None):
                changes.append("חדר")
            if not existing.active:
                changes.append("הופעל מחדש")
            if changes:
                row.status, row.message = "update", "שינוי: " + ", ".join(changes)
            else:
                row.status = "same"
        rows.append(row)

    deactivated: list[str] = []
    if data.deactivate_missing:
        deactivated = sorted(n for n, p in people.items() if p.active and n not in seen)

    counts = {k: sum(1 for r in rows if r.status == k) for k in ("new", "update", "same", "error", "skip")}
    out = s.ImportOut(
        rows=rows, new_teams=new_teams, new_rooms=new_rooms, deactivated=deactivated,
        counts=counts, applied=False,
    )
    if dry_run:
        return out

    max_t = db.scalar(select(func.max(m.Team.order))) or 0
    for k, n in enumerate(new_teams, start=1):
        t = m.Team(name=n, order=max_t + k)
        db.add(t)
        teams[n] = t
    max_r = db.scalar(select(func.max(m.Room.order))) or 0
    for k, n in enumerate(new_rooms, start=1):
        r = m.Room(name=n, order=max_r + k)
        db.add(r)
        rooms[n] = r
    db.flush()
    for r in rows:
        if r.status == "new":
            db.add(m.Person(display_name=r.name, team_id=teams[r.team].id, room_id=rooms[r.room].id, active=True))
        elif r.status == "update":
            p = people[r.name]
            p.team_id, p.room_id, p.active = teams[r.team].id, rooms[r.room].id, True
    for n in deactivated:
        people[n].active = False
    db.commit()
    out.applied = True
    return out
