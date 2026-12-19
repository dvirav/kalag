from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from . import models as m
from . import schemas as s
from . import services as sv
from .auth import editor
from .db import get_db
from .importer import parse_and_apply
from .seed_data import IMPORTANT_AREAS

router = APIRouter(dependencies=[editor])
public = APIRouter()


def _commit(db: Session, what: str = "השם"):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"{what} כבר קיים")


def _get(db: Session, model, id_: int):
    obj = db.get(model, id_)
    if obj is None:
        raise HTTPException(404, "לא נמצא")
    return obj


def _next_order(db: Session, model) -> int:
    return (db.scalar(select(func.max(model.order))) or 0) + 1


# ------------------------------------------------------------------ רשימה


@router.get("/roster", response_model=s.RosterOut)
def get_roster(db: Session = Depends(get_db)):
    return sv.roster_out(db)


@router.put("/roster/import", response_model=s.ImportOut)
def import_roster(body: s.ImportIn, dry_run: bool = Query(False), db: Session = Depends(get_db)):
    return parse_and_apply(db, body, dry_run)


@router.put("/settings")
def put_settings(body: s.SettingsIn, db: Session = Depends(get_db)):
    if body.absence_reasons is not None:
        reasons = [r.strip() for r in body.absence_reasons if r.strip()]
        if not reasons:
            raise HTTPException(422, "צריך לפחות סיבה אחת")
        sv.set_setting(db, "absence_reasons", list(dict.fromkeys(reasons)))
    if body.balance is not None:
        sv.set_setting(db, "balance", body.balance)
    if body.balance_rooms is not None:
        sv.set_setting(db, "balance_rooms", body.balance_rooms)
    if body.balance_teams is not None:
        sv.set_setting(db, "balance_teams", body.balance_teams)
    db.commit()
    return sv.get_settings_dict(db)


# --- צוותים וחדרים (אותו CRUD)


def _named_crud(path: str, model, label: str):
    @router.post(f"/{path}", response_model=s.TeamOut, name=f"create_{path}")
    def create(body: s.TeamIn, db: Session = Depends(get_db)):
        obj = model(name=body.name, order=body.order if body.order is not None else _next_order(db, model))
        db.add(obj)
        _commit(db, f"{label} בשם הזה")
        return obj

    @router.patch(f"/{path}/{{id_}}", response_model=s.TeamOut, name=f"update_{path}")
    def update(id_: int, body: s.TeamIn, db: Session = Depends(get_db)):
        obj = _get(db, model, id_)
        obj.name = body.name
        if body.order is not None:
            obj.order = body.order
        _commit(db, f"{label} בשם הזה")
        return obj

    @router.delete(f"/{path}/{{id_}}", name=f"delete_{path}")
    def delete(id_: int, db: Session = Depends(get_db)):
        obj = _get(db, model, id_)
        col = m.Person.team_id if model is m.Team else m.Person.room_id
        n = db.scalar(select(func.count()).where(col == id_))
        if n:
            raise HTTPException(409, f"יש {n} צוערים שמשויכים ל{label}. העבר אותם קודם.")
        db.delete(obj)
        db.commit()
        return {"deleted": True}

    @router.put(f"/{path}/order", name=f"order_{path}")
    def reorder(body: s.ReorderIn, db: Session = Depends(get_db)):
        for i, id_ in enumerate(body.ids):
            _get(db, model, id_).order = i
        db.commit()
        return {"ok": True}


_named_crud("teams", m.Team, "צוות")
_named_crud("rooms", m.Room, "חדר")


# --- צוערים


def _check_refs(db: Session, team_id: Optional[int], room_id: Optional[int]):
    if team_id is not None:
        _get(db, m.Team, team_id)
    if room_id is not None:
        _get(db, m.Room, room_id)


@router.post("/people", response_model=s.PersonOut)
def create_person(body: s.PersonIn, db: Session = Depends(get_db)):
    _check_refs(db, body.team_id, body.room_id)
    p = m.Person(**body.model_dump())
    db.add(p)
    _commit(db, "צוער בשם הזה")
    return p


@router.patch("/people/{id_}", response_model=s.PersonOut)
def update_person(id_: int, body: s.PersonPatch, db: Session = Depends(get_db)):
    p = _get(db, m.Person, id_)
    data = body.model_dump(exclude_unset=True)
    _check_refs(db, data.get("team_id"), data.get("room_id"))
    if "display_name" in data and data["display_name"]:
        data["display_name"] = " ".join(data["display_name"].split())
    for k, v in data.items():
        setattr(p, k, v)
    _commit(db, "צוער בשם הזה")
    return p


@router.delete("/people/{id_}")
def delete_person(id_: int, db: Session = Depends(get_db)):
    p = _get(db, m.Person, id_)
    used = db.scalar(select(func.count()).select_from(m.Assignment).where(m.Assignment.person_id == id_)) or 0
    used += db.scalar(select(func.count()).select_from(m.Absence).where(m.Absence.person_id == id_)) or 0
    if used:
        # יש לו היסטוריה — לא מוחקים, רק מכבים
        p.active = False
        db.commit()
        return {"deleted": False, "deactivated": True}
    db.delete(p)
    db.commit()
    return {"deleted": True}


# --- גזרות


@router.post("/sectors", response_model=s.SectorOut)
def create_sector(body: s.SectorIn, db: Session = Depends(get_db)):
    data = body.model_dump()
    if data["order"] is None:
        data["order"] = _next_order(db, m.Sector)
    obj = m.Sector(**data)
    db.add(obj)
    _commit(db, "גזרה בשם הזה")
    return obj


@router.patch("/sectors/{id_}", response_model=s.SectorOut)
def update_sector(id_: int, body: s.SectorPatch, db: Session = Depends(get_db)):
    obj = _get(db, m.Sector, id_)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    _commit(db, "גזרה בשם הזה")
    return obj


@router.put("/sectors/defaults", response_model=list[s.SectorOut])
def save_sector_defaults(body: list[s.SectorSetting], db: Session = Depends(get_db)):
    """'שמור כברירת מחדל' ממסך מסדר היום."""
    for x in body:
        obj = _get(db, m.Sector, x.sector_id)
        obj.cleaners = x.cleaners
        if x.units is not None:
            obj.units = x.units
    db.commit()
    return sv.ordered(db, m.Sector)


@router.put("/sectors/order")
def reorder_sectors(body: s.ReorderIn, db: Session = Depends(get_db)):
    for i, id_ in enumerate(body.ids):
        _get(db, m.Sector, id_).order = i
    db.commit()
    return {"ok": True}


@router.delete("/sectors/{id_}")
def delete_sector(id_: int, db: Session = Depends(get_db)):
    obj = _get(db, m.Sector, id_)
    used = db.scalar(select(func.count()).select_from(m.Assignment).where(m.Assignment.sector_id == id_))
    if used:
        obj.enabled = False
        db.commit()
        return {"deleted": False, "disabled": True}
    db.delete(obj)
    db.commit()
    return {"deleted": True}


# ------------------------------------------------------------------ הגרלות


def _load_draw(db: Session, id_: int) -> m.Draw:
    d = db.scalar(
        select(m.Draw)
        .where(m.Draw.id == id_)
        .options(selectinload(m.Draw.assignments), selectinload(m.Draw.absences))
    )
    if d is None:
        raise HTTPException(404, "מסדר לא נמצא")
    return d


@router.post("/draws", response_model=s.DrawOut)
def create_draw(body: s.DrawCreate, db: Session = Depends(get_db)):
    d = m.Draw(
        target_date=body.target_date, target_time=body.target_time, status="draft",
        note=body.note, share_token=sv.new_token(), settings_snapshot={},
    )
    db.add(d)
    db.flush()
    sv.run_draw(db, d, body.sectors, body.absences, body.seed, body.balance)
    db.commit()
    return sv.draw_out(db, d)


@router.get("/draws", response_model=list[s.DrawSummary])
def list_draws(limit: int = Query(100, le=500), db: Session = Depends(get_db)):
    q = (
        select(m.Draw)
        .order_by(m.Draw.target_date.desc(), m.Draw.created_at.desc())
        .limit(limit)
        .options(selectinload(m.Draw.assignments), selectinload(m.Draw.absences))
    )
    return [sv.draw_summary(d) for d in db.scalars(q)]


@router.get("/draws/{id_}", response_model=s.DrawOut)
def get_draw(id_: int, db: Session = Depends(get_db)):
    return sv.draw_out(db, _load_draw(db, id_))


@router.post("/draws/{id_}/redraw", response_model=s.DrawOut)
def redraw(id_: int, body: s.RedrawIn, db: Session = Depends(get_db)):
    d = _load_draw(db, id_)
    settings = body.sectors if body.sectors is not None else sv.current_sector_settings(d)
    absences = (
        body.absences
        if body.absences is not None
        else [s.AbsenceIn(person_id=a.person_id, reason=a.reason) for a in d.absences]
    )
    locks = sv.locks_of(d) if body.keep_locks else []
    sv.run_draw(db, d, settings, absences, body.seed, body.balance, locks)
    d.published_at = None  # הגרלה חדשה פרטית עד שמפרסמים שוב
    db.commit()
    return sv.draw_out(db, d)


@router.put("/draws/{id_}/state", response_model=s.DrawOut)
def put_state(id_: int, body: s.DrawStateIn, db: Session = Depends(get_db)):
    """שומר מצב שיבוץ מלא (אחרי החלפה / נעילה / undo). הפרות מוחזרות כאזהרות."""
    d = _load_draw(db, id_)
    snap = d.settings_snapshot.get("sectors", [])
    labels = {(x["id"], k): lab for x in snap for k, lab in x["unit_keys"]}
    people_ids = {p for p in db.scalars(select(m.Person.id))}
    seen = set()
    for a in body.assignments:
        if a.person_id not in people_ids:
            raise HTTPException(422, f"צוער {a.person_id} לא קיים")
        if a.person_id in seen:
            raise HTTPException(422, "צוער משובץ פעמיים")
        seen.add(a.person_id)
        if (a.sector_id, a.unit_key) not in labels:
            raise HTTPException(422, "יחידה לא קיימת במסדר הזה")
    d.assignments.clear()
    db.flush()
    for a in body.assignments:
        d.assignments.append(
            m.Assignment(
                person_id=a.person_id, sector_id=a.sector_id, unit_key=a.unit_key,
                unit_label=labels[(a.sector_id, a.unit_key)],
                manual=a.manual, locked=a.locked,
            )
        )
    if body.absences is not None:
        absences = sv._validate_absences(db, body.absences)
        if {a.person_id for a in absences} & seen:
            raise HTTPException(422, "צוער מסומן כלא משתתף וגם משובץ")
        d.absences.clear()
        db.flush()
        for a in absences:
            d.absences.append(m.Absence(person_id=a.person_id, reason=a.reason))
    db.commit()
    return sv.draw_out(db, d)


@router.patch("/draws/{id_}", response_model=s.DrawOut)
def patch_draw(id_: int, body: s.DrawPatch, db: Session = Depends(get_db)):
    d = _load_draw(db, id_)
    data = body.model_dump(exclude_unset=True)
    if "target_time" in data and data["target_time"] == "":
        data["target_time"] = None
    if "published" in data:
        if data.pop("published"):
            # פרסום דורס את הקודם: רק מסדר אחד מפורסם בכל רגע
            db.execute(
                update(m.Draw)
                .where(m.Draw.id != d.id, m.Draw.published_at.is_not(None))
                .values(published_at=None)
            )
            d.published_at = m.utcnow()
        else:
            d.published_at = None
    for k, v in data.items():
        setattr(d, k, v)
    db.commit()
    return sv.draw_out(db, d)


@router.delete("/draws/{id_}")
def delete_draw(id_: int, db: Session = Depends(get_db)):
    d = _load_draw(db, id_)
    db.delete(d)
    db.commit()
    return {"deleted": True}


@router.post("/draws/{id_}/rotate-token", response_model=s.DrawOut)
def rotate_token(id_: int, db: Session = Depends(get_db)):
    """מבטל את קישור הצפייה הישן ויוצר חדש."""
    d = _load_draw(db, id_)
    d.share_token = sv.new_token()
    db.commit()
    return sv.draw_out(db, d)


# ------------------------------------------------------------------ סטטיסטיקה


@router.get("/stats", response_model=s.StatsOut)
def stats(db: Session = Depends(get_db)):
    hist = sv.compute_history(db)
    n_draws = db.scalar(select(func.count()).select_from(m.Draw).where(m.Draw.status == "final")) or 0
    ids = set(hist) | {p.id for p in db.scalars(select(m.Person).where(m.Person.active.is_(True)))}
    people = []
    for pid in sorted(ids):
        h = hist.get(pid)
        if h is None:
            people.append(s.PersonStats(person_id=pid, attended=0, cleaned=0, by_sector={}, rate=None))
        else:
            people.append(
                s.PersonStats(
                    person_id=pid, attended=h.attended, cleaned=h.cleaned,
                    by_sector=h.by_sector, rate=(h.cleaned / h.attended) if h.attended else None,
                )
            )
    sectors = [
        {"id": x.id, "name": x.name, "color": x.color, "icon": x.icon}
        for x in sv.ordered(db, m.Sector)
    ]
    return s.StatsOut(draws=n_draws, people=people, sectors=sectors)


# ------------------------------------------------------------------ דגשים למסדר


def _important_out(db: Session) -> list[s.ImportantOut]:
    rows = {r.area: r for r in db.scalars(select(m.Important))}
    return [
        s.ImportantOut(
            key=key, name=name, icon=icon, color=color,
            text=rows[key].text if key in rows else "",
            updated_at=rows[key].updated_at if key in rows else None,
        )
        for key, name, icon, color in IMPORTANT_AREAS
    ]


@router.put("/important/{key}", response_model=s.ImportantOut)
def put_important(key: str, body: s.ImportantIn, db: Session = Depends(get_db)):
    if key not in {a[0] for a in IMPORTANT_AREAS}:
        raise HTTPException(404, "אין מתחם כזה")
    # שורות ריקות בסוף ורווחים בקצות השורות לא נשמרים
    text = "\n".join(line.rstrip() for line in body.text.strip().splitlines())
    row = db.get(m.Important, key)
    if row is None:
        row = m.Important(area=key)
        db.add(row)
    row.text = text
    row.updated_at = m.utcnow()
    db.commit()
    return next(d for d in _important_out(db) if d.key == key)


@public.get("/public/important", response_model=list[s.ImportantOut])
def public_important(db: Session = Depends(get_db)):
    """הדגשים לכל המתחמים — לכולם, גם בלי קוד (אין בהם שמות)."""
    return _important_out(db)


# ------------------------------------------------------------------ שיתוף (ציבורי)


@public.get("/public/latest", response_model=s.DrawOut)
def public_latest(response: Response, db: Session = Depends(get_db)):
    """המסדר שפורסם אחרון — לכל מי שנכנס בלי קוד. רק תוצאה, בלי רשימה ובלי עריכה.
    (פרסום מבטל את הקודם, כך שבפועל יש לכל היותר אחד; הסדר כאן רק ליתר ביטחון.)"""
    d = db.scalar(
        select(m.Draw)
        .where(m.Draw.published_at.is_not(None))
        .order_by(m.Draw.published_at.desc(), m.Draw.id.desc())
        .limit(1)
        .options(selectinload(m.Draw.assignments), selectinload(m.Draw.absences))
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Robots-Tag"] = "noindex"
    if d is None:
        raise HTTPException(404, "עוד לא פורסם מסדר")
    return sv.draw_out(db, d, public=True)


@public.get("/share/{token}", response_model=s.DrawOut)
def get_shared(token: str, response: Response, db: Session = Depends(get_db)):
    d = db.scalar(
        select(m.Draw)
        .where(m.Draw.share_token == token)
        .options(selectinload(m.Draw.assignments), selectinload(m.Draw.absences))
    )
    if d is None or len(token) < 16:
        raise HTTPException(404, "הקישור לא תקף")
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Robots-Tag"] = "noindex"
    return sv.draw_out(db, d, public=True)
