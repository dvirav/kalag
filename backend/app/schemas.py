from __future__ import annotations

import datetime as dt
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Scope = Literal["all", "team", "room"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------------ רשימה


class TeamIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    order: Optional[int] = None

    @field_validator("name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("שם ריק")
        return v


class TeamOut(ORM):
    id: int
    name: str
    order: int


RoomIn = TeamIn
RoomOut = TeamOut


class PersonIn(BaseModel):
    display_name: str = Field(min_length=1, max_length=60)
    team_id: Optional[int] = None
    room_id: Optional[int] = None
    active: bool = True

    @field_validator("display_name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("שם ריק")
        return v


class PersonPatch(BaseModel):
    display_name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    team_id: Optional[int] = None
    room_id: Optional[int] = None
    active: Optional[bool] = None


class PersonOut(ORM):
    id: int
    display_name: str
    team_id: Optional[int]
    room_id: Optional[int]
    active: bool


class SectorIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    scope: Scope = "all"
    units: int = Field(default=1, ge=1, le=20)
    cleaners: int = Field(default=0, ge=0, le=60)
    standers: int = Field(default=0, ge=0, le=60)
    icon: str = "broom"
    color: str = Field(default="#1d4ed8", pattern=r"^#[0-9a-fA-F]{6}$")
    order: Optional[int] = None
    enabled: bool = True

    @model_validator(mode="after")
    def _standers_le_cleaners(self):
        if self.standers > self.cleaners:
            raise ValueError("מספר העומדים לא יכול להיות גדול ממספר המנקים")
        return self


class SectorPatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    scope: Optional[Scope] = None
    units: Optional[int] = Field(default=None, ge=1, le=20)
    cleaners: Optional[int] = Field(default=None, ge=0, le=60)
    standers: Optional[int] = Field(default=None, ge=0, le=60)
    icon: Optional[str] = None
    color: Optional[str] = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    order: Optional[int] = None
    enabled: Optional[bool] = None


class SectorOut(ORM):
    id: int
    name: str
    scope: Scope
    units: int
    cleaners: int
    standers: int
    icon: str
    color: str
    order: int
    enabled: bool


class ReorderIn(BaseModel):
    ids: list[int]


class RosterOut(BaseModel):
    teams: list[TeamOut]
    rooms: list[RoomOut]
    people: list[PersonOut]
    sectors: list[SectorOut]
    settings: dict


class ImportIn(BaseModel):
    text: str = Field(max_length=200_000)
    deactivate_missing: bool = False


class ImportRow(BaseModel):
    line: int
    raw: str
    name: Optional[str] = None
    team: Optional[str] = None
    room: Optional[str] = None
    status: Literal["new", "update", "same", "error", "skip"]
    message: Optional[str] = None


class ImportOut(BaseModel):
    rows: list[ImportRow]
    new_teams: list[str]
    new_rooms: list[str]
    deactivated: list[str]
    counts: dict[str, int]
    applied: bool


class SettingsIn(BaseModel):
    absence_reasons: Optional[list[str]] = None
    balance: Optional[bool] = None
    balance_rooms: Optional[bool] = None


# ------------------------------------------------------------------ הגרלות


class SectorSetting(BaseModel):
    sector_id: int
    cleaners: int = Field(ge=0, le=60)
    standers: int = Field(ge=0, le=60)
    units: Optional[int] = Field(default=None, ge=1, le=20)

    @model_validator(mode="after")
    def _check(self):
        if self.standers > self.cleaners:
            raise ValueError("מספר העומדים לא יכול להיות גדול ממספר המנקים")
        return self


class AbsenceIn(BaseModel):
    person_id: int
    reason: str = Field(min_length=1, max_length=60)


class DrawCreate(BaseModel):
    target_date: dt.date
    target_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    sectors: Optional[list[SectorSetting]] = None  # None = ברירות המחדל השמורות
    absences: list[AbsenceIn] = []
    seed: Optional[int] = None
    balance: Optional[bool] = None
    note: Optional[str] = Field(default=None, max_length=500)


class RedrawIn(BaseModel):
    sectors: Optional[list[SectorSetting]] = None
    absences: Optional[list[AbsenceIn]] = None
    seed: Optional[int] = None
    balance: Optional[bool] = None
    keep_locks: bool = True


class AssignmentIO(BaseModel):
    person_id: int
    sector_id: int
    unit_key: str
    unit_label: Optional[str] = None
    is_stander: bool = False
    manual: bool = False
    locked: bool = False


class DrawStateIn(BaseModel):
    """מצב מלא של השיבוץ (החלפות, נעילה, undo — מחושבים בצד הלקוח)."""

    assignments: list[AssignmentIO]
    absences: Optional[list[AbsenceIn]] = None


class DrawPatch(BaseModel):
    status: Optional[Literal["draft", "final"]] = None
    published: Optional[bool] = None
    note: Optional[str] = Field(default=None, max_length=500)
    target_date: Optional[dt.date] = None
    target_time: Optional[str] = Field(default=None, pattern=r"^(\d{2}:\d{2})?$")


class ShortageOut(BaseModel):
    sector_id: int
    unit_key: str
    unit_label: Optional[str]
    missing: int


class DrawSector(BaseModel):
    """גזרה כפי שהייתה בהגרלה (snapshot), כדי שהיסטוריה לא תשתנה כשעורכים גזרות."""

    id: int
    name: str
    scope: Scope
    units: int
    cleaners: int
    standers: int
    icon: str
    color: str
    unit_keys: list[list[Optional[str]]]  # [[key, label], ...]


class DrawOut(BaseModel):
    id: int
    created_at: dt.datetime
    target_date: dt.date
    target_time: Optional[str]
    status: str
    published: bool = False
    note: Optional[str]
    share_token: Optional[str] = None
    seed: Optional[int] = None
    balance: bool = True
    sectors: list[DrawSector]
    assignments: list[AssignmentIO]
    absences: list[AbsenceIn]
    free: list[int]
    shortages: list[ShortageOut]
    violations: list[str] = []
    # בתצוגת שיתוף: רק האנשים שמופיעים במסדר
    people: Optional[list[dict]] = None
    teams: Optional[list[TeamOut]] = None


class DrawSummary(BaseModel):
    id: int
    created_at: dt.datetime
    target_date: dt.date
    target_time: Optional[str]
    status: str
    published: bool = False
    note: Optional[str]
    assigned: int
    absent: int
    shortage: int


class PersonStats(BaseModel):
    person_id: int
    attended: int
    cleaned: int
    stood: int
    by_sector: dict[int, int]
    rate: Optional[float]  # ניקיונות למסדר שבו היה נוכח


class StatsOut(BaseModel):
    draws: int
    people: list[PersonStats]
    sectors: list[dict]
