from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Team(Base):
    __tablename__ = "teams"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    order: Mapped[int] = mapped_column(Integer, default=0)


class Room(Base):
    __tablename__ = "rooms"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    order: Mapped[int] = mapped_column(Integer, default=0)
    # חדר בנות: דיירותיו משובצות לגזרות "רק בנות", ולא לגזרות "רק בנים"
    girls: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")


class Person(Base):
    __tablename__ = "people"
    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str] = mapped_column(String(60), unique=True)
    team_id: Mapped[Optional[int]] = mapped_column(ForeignKey("teams.id", ondelete="SET NULL"))
    room_id: Mapped[Optional[int]] = mapped_column(ForeignKey("rooms.id", ondelete="SET NULL"))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Sector(Base):
    __tablename__ = "sectors"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    scope: Mapped[str] = mapped_column(String(10), default="all")  # all | team | room
    units: Mapped[int] = mapped_column(Integer, default=1)
    cleaners: Mapped[int] = mapped_column(Integer, default=0)
    icon: Mapped[str] = mapped_column(String(30), default="broom")
    color: Mapped[str] = mapped_column(String(9), default="#1d4ed8")
    order: Mapped[int] = mapped_column(Integer, default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    gender: Mapped[Optional[str]] = mapped_column(String(1), nullable=True)  # None | "m" | "f"


class Draw(Base):
    __tablename__ = "draws"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    target_date: Mapped[date] = mapped_column(Date)
    target_time: Mapped[Optional[str]] = mapped_column(String(5))  # "07:30"
    status: Mapped[str] = mapped_column(String(10), default="draft")  # draft | final
    # הגדרות הגזרות כפי שהיו בהגרלה + מי היה נוכח (לחישוב קצב), seed, איזון
    settings_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    note: Mapped[Optional[str]] = mapped_column(String(500))
    share_token: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    # מתי פורסם לצופים (בלי קוד). None = פרטי לעורך.
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    assignments: Mapped[list[Assignment]] = relationship(
        back_populates="draw", cascade="all, delete-orphan", passive_deletes=True
    )
    absences: Mapped[list[Absence]] = relationship(
        back_populates="draw", cascade="all, delete-orphan", passive_deletes=True
    )


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (UniqueConstraint("draw_id", "person_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    draw_id: Mapped[int] = mapped_column(ForeignKey("draws.id", ondelete="CASCADE"), index=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id", ondelete="CASCADE"))
    sector_id: Mapped[int] = mapped_column(ForeignKey("sectors.id", ondelete="CASCADE"))
    unit_key: Mapped[str] = mapped_column(String(30))
    unit_label: Mapped[Optional[str]] = mapped_column(String(60))
    manual: Mapped[bool] = mapped_column(Boolean, default=False)
    locked: Mapped[bool] = mapped_column(Boolean, default=False)

    draw: Mapped[Draw] = relationship(back_populates="assignments")


class Absence(Base):
    __tablename__ = "absences"
    __table_args__ = (UniqueConstraint("draw_id", "person_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    draw_id: Mapped[int] = mapped_column(ForeignKey("draws.id", ondelete="CASCADE"), index=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id", ondelete="CASCADE"))
    reason: Mapped[str] = mapped_column(String(60))

    draw: Mapped[Draw] = relationship(back_populates="absences")


class Setting(Base):
    """הגדרות כלליות: רשימת סיבות היעדרות, ברירות מחדל וכו'."""

    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict | list | str | int | bool | None] = mapped_column(JSON)


class Important(Base):
    """דגשים למסדר לכל מתחם (רשימת המתחמים קבועה ב-seed_data.IMPORTANT_AREAS)."""

    __tablename__ = "important"
    area: Mapped[str] = mapped_column(String(30), primary_key=True)
    text: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
