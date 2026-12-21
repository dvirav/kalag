"""מילוי מבנה בסיסי ב-DB ריק: צוותים, חדרים, גזרות. בלי שמות צוערים.

    python -m app.bootstrap            # מבנה בלבד (כמו בייצור)
    python -m app.bootstrap --fake     # + 47 צוערים פיקטיביים לפיתוח
"""

from __future__ import annotations

import sys

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models as m
from .seed_data import GIRLS_ROOMS, ROOMS, SECTORS, TEAMS, fake_roster


def seed_structure(db: Session) -> bool:
    """ממלא רק אם הטבלאות ריקות. מחזיר True אם מילא משהו."""
    changed = False
    if not db.scalar(select(func.count()).select_from(m.Team)):
        db.add_all(m.Team(name=n, order=i) for i, n in enumerate(TEAMS))
        changed = True
    if not db.scalar(select(func.count()).select_from(m.Room)):
        db.add_all(m.Room(name=n, order=i, girls=n in GIRLS_ROOMS) for i, n in enumerate(ROOMS))
        changed = True
    if not db.scalar(select(func.count()).select_from(m.Sector)):
        for i, (name, scope, units, cleaners, icon, color, gender) in enumerate(SECTORS):
            db.add(
                m.Sector(
                    name=name, scope=scope, units=units, cleaners=cleaners,
                    icon=icon, color=color, order=i, enabled=True, gender=gender,
                )
            )
        changed = True
    if changed:
        db.commit()
    return changed


def seed_fake_people(db: Session) -> int:
    if db.scalar(select(func.count()).select_from(m.Person)):
        return 0
    teams = {t.name: t.id for t in db.scalars(select(m.Team))}
    rooms = {r.name: r.id for r in db.scalars(select(m.Room))}
    rows = fake_roster()
    for name, t, r in rows:
        db.add(m.Person(display_name=name, team_id=teams[t], room_id=rooms[r], active=True))
    db.commit()
    return len(rows)


if __name__ == "__main__":
    from .db import SessionLocal

    with SessionLocal() as db:
        print("structure:", "seeded" if seed_structure(db) else "exists")
        if "--fake" in sys.argv:
            print("fake people:", seed_fake_people(db))
