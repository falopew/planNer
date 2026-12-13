-- SQLite schema dumped from a29cdb9 before V1. Synthetic rows below.
BEGIN TRANSACTION;
CREATE TABLE events (
	id INTEGER NOT NULL,
	title VARCHAR(200) NOT NULL,
	description TEXT NOT NULL,
	start_datetime DATETIME NOT NULL,
	end_datetime DATETIME NOT NULL,
	category VARCHAR NOT NULL,
	location VARCHAR NOT NULL,
	recurrence_rule TEXT,
	created_at DATETIME NOT NULL,
	updated_at DATETIME NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT event_title CHECK (length(trim(title)) BETWEEN 1 AND 200),
	CONSTRAINT event_interval CHECK (end_datetime > start_datetime),
	CONSTRAINT event_category CHECK (length(trim(category)) > 0)
);
CREATE TABLE reminders (
	id INTEGER NOT NULL,
	title VARCHAR(200) NOT NULL,
	description TEXT NOT NULL,
	reminder_datetime DATETIME NOT NULL,
	recurrence_rule TEXT,
	category VARCHAR NOT NULL,
	created_at DATETIME NOT NULL,
	updated_at DATETIME NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT reminder_title CHECK (length(trim(title)) BETWEEN 1 AND 200),
	CONSTRAINT reminder_category CHECK (length(trim(category)) > 0)
);
CREATE INDEX ix_events_start_datetime ON events (start_datetime);
CREATE INDEX ix_reminders_reminder_datetime ON reminders (reminder_datetime);
COMMIT;
INSERT INTO events VALUES (7,'Lecture','Notes','2026-09-21 10:00:00','2026-09-21 12:00:00','Study','Campus','FREQ=WEEKLY;INTERVAL=1;BYDAY=MO,WE','2026-09-20 08:00:00','2026-09-20 09:00:00');
INSERT INTO reminders VALUES (11,'Bell','Water','2026-09-21 11:00:00','FREQ=DAILY;INTERVAL=1','Health','2026-09-20 08:00:00','2026-09-20 09:00:00');
