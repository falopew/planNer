"""SQLAlchemy mappings for implemented tables only."""

from datetime import datetime, time

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class TaskRecord(Base):
    __tablename__ = "flexible_tasks"
    __table_args__ = (
        CheckConstraint("length(trim(title)) BETWEEN 1 AND 200"),
        CheckConstraint("estimated_minutes > 0"),
        CheckConstraint("minimum_block_minutes BETWEEN 1 AND estimated_minutes"),
        CheckConstraint("priority IN ('low','medium','high')"),
        CheckConstraint(
            "status IN ('pending','partially_scheduled','scheduled',"
            "'completed','cancelled')"
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str]
    category: Mapped[str]
    deadline: Mapped[datetime] = mapped_column(index=True)
    estimated_minutes: Mapped[int]
    priority: Mapped[str]
    can_split: Mapped[bool]
    minimum_block_minutes: Mapped[int]
    status: Mapped[str] = mapped_column(default="pending")
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]
    completed_at: Mapped[datetime | None]
    blocks: Mapped[list["BlockRecord"]] = relationship(
        order_by="BlockRecord.start_datetime",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )


class BlockRecord(Base):
    __tablename__ = "task_blocks"
    __table_args__ = (CheckConstraint("end_datetime > start_datetime"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(
        ForeignKey("flexible_tasks.id", ondelete="CASCADE"), index=True
    )
    start_datetime: Mapped[datetime] = mapped_column(index=True)
    end_datetime: Mapped[datetime]
    created_at: Mapped[datetime]


class PreferencesRecord(Base):
    __tablename__ = "user_preferences"
    __table_args__ = (CheckConstraint("id = 1", name="single_profile"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    preferred_wake_time: Mapped[time]
    preferred_sleep_minutes: Mapped[int]
    morning_preparation_minutes: Mapped[int]
    default_commute_minutes: Mapped[int]
    lunch_window_start: Mapped[time]
    lunch_window_end: Mapped[time]
    lunch_duration_minutes: Mapped[int]
    dinner_window_start: Mapped[time]
    dinner_window_end: Mapped[time]
    dinner_duration_minutes: Mapped[int]


class EventRecord(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("length(trim(title)) BETWEEN 1 AND 200", name="event_title"),
        CheckConstraint("end_datetime > start_datetime", name="event_interval"),
        CheckConstraint("length(trim(category)) > 0", name="event_category"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    start_datetime: Mapped[datetime] = mapped_column(DateTime, index=True)
    end_datetime: Mapped[datetime] = mapped_column(DateTime)
    category: Mapped[str] = mapped_column(String, default="Other")
    location: Mapped[str] = mapped_column(String, default="")
    recurrence_rule: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class ReminderRecord(Base):
    __tablename__ = "reminders"
    __table_args__ = (
        CheckConstraint("length(trim(title)) BETWEEN 1 AND 200", name="reminder_title"),
        CheckConstraint("length(trim(category)) > 0", name="reminder_category"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    reminder_datetime: Mapped[datetime] = mapped_column(DateTime, index=True)
    recurrence_rule: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String, default="Other")
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)
