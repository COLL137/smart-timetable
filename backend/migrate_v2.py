"""Additive, repeatable schema migration for multi-institution scheduling.

This migration deliberately does not rename, rebuild, or delete legacy tables or
records. Run it against a backed-up database first.
"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "smart_timetable.db"

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS institution_setting (
        id INTEGER PRIMARY KEY,
        institution_id INTEGER NOT NULL UNIQUE REFERENCES institution(id) ON DELETE CASCADE,
        timezone TEXT NOT NULL DEFAULT 'Africa/Lagos',
        school_days TEXT NOT NULL DEFAULT '[\"Monday\",\"Tuesday\",\"Wednesday\",\"Thursday\",\"Friday\"]',
        day_start TEXT NOT NULL DEFAULT '08:00',
        day_end TEXT NOT NULL DEFAULT '16:00',
        period_minutes INTEGER NOT NULL DEFAULT 60 CHECK(period_minutes > 0),
        break_rules TEXT NOT NULL DEFAULT '[]',
        scheduling_rules TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS teacher (
        id INTEGER PRIMARY KEY,
        institution_id INTEGER NOT NULL REFERENCES institution(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        email TEXT,
        department TEXT,
        is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS subject (
        id INTEGER PRIMARY KEY,
        institution_id INTEGER NOT NULL REFERENCES institution(id) ON DELETE CASCADE,
        code TEXT,
        name TEXT NOT NULL,
        class_level TEXT,
        periods_per_week INTEGER NOT NULL DEFAULT 1 CHECK(periods_per_week > 0),
        duration_minutes INTEGER NOT NULL DEFAULT 40 CHECK(duration_minutes > 0),
        teacher_id INTEGER REFERENCES teacher(id) ON DELETE SET NULL,
        is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS school_class (
        id INTEGER PRIMARY KEY,
        institution_id INTEGER NOT NULL REFERENCES institution(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        level TEXT NOT NULL,
        student_count INTEGER NOT NULL DEFAULT 0 CHECK(student_count >= 0),
        is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS class_arm (
        id INTEGER PRIMARY KEY,
        institution_id INTEGER NOT NULL REFERENCES institution(id) ON DELETE CASCADE,
        class_id INTEGER NOT NULL REFERENCES school_class(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        student_count INTEGER NOT NULL DEFAULT 0 CHECK(student_count >= 0),
        is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS timetable_version (
        id INTEGER PRIMARY KEY,
        institution_id INTEGER NOT NULL REFERENCES institution(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','approved','published','archived')),
        source TEXT NOT NULL DEFAULT 'manual',
        created_by INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        published_at TEXT,
        notes TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS timetable_version_entry (
        id INTEGER PRIMARY KEY,
        version_id INTEGER NOT NULL REFERENCES timetable_version(id) ON DELETE CASCADE,
        institution_id INTEGER NOT NULL REFERENCES institution(id) ON DELETE CASCADE,
        activity_type TEXT NOT NULL DEFAULT 'course' CHECK(activity_type IN ('course','subject')),
        activity_id INTEGER NOT NULL,
        group_type TEXT NOT NULL DEFAULT 'student_group' CHECK(group_type IN ('student_group','class_arm','school_class')),
        group_id INTEGER NOT NULL,
        teacher_id INTEGER,
        lecturer_id INTEGER,
        venue_id INTEGER,
        day TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        is_locked INTEGER NOT NULL DEFAULT 0 CHECK(is_locked IN (0,1)),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS generation_job (
        id INTEGER PRIMARY KEY,
        institution_id INTEGER NOT NULL REFERENCES institution(id) ON DELETE CASCADE,
        requested_by INTEGER,
        method TEXT NOT NULL,
        scope_type TEXT NOT NULL DEFAULT 'institution',
        scope_id INTEGER,
        preserve_existing INTEGER NOT NULL DEFAULT 1 CHECK(preserve_existing IN (0,1)),
        alternatives_requested INTEGER NOT NULL DEFAULT 3 CHECK(alternatives_requested > 0),
        status TEXT NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','running','completed','partial','failed','cancelled')),
        settings_snapshot TEXT NOT NULL DEFAULT '{}',
        error_summary TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        completed_at TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS generation_candidate (
        id INTEGER PRIMARY KEY,
        job_id INTEGER NOT NULL REFERENCES generation_job(id) ON DELETE CASCADE,
        institution_id INTEGER NOT NULL REFERENCES institution(id) ON DELETE CASCADE,
        candidate_number INTEGER NOT NULL,
        strategy TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','valid','invalid','selected','rejected')),
        hard_conflict_count INTEGER NOT NULL DEFAULT 0,
        unscheduled_count INTEGER NOT NULL DEFAULT 0,
        quality_score REAL,
        metrics TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(job_id, candidate_number)
    )""",
    """CREATE TABLE IF NOT EXISTS generation_candidate_entry (
        id INTEGER PRIMARY KEY,
        candidate_id INTEGER NOT NULL REFERENCES generation_candidate(id) ON DELETE CASCADE,
        institution_id INTEGER NOT NULL REFERENCES institution(id) ON DELETE CASCADE,
        activity_type TEXT NOT NULL CHECK(activity_type IN ('course','subject')),
        activity_id INTEGER NOT NULL,
        group_type TEXT NOT NULL CHECK(group_type IN ('student_group','class_arm','school_class')),
        group_id INTEGER NOT NULL,
        teacher_id INTEGER,
        lecturer_id INTEGER,
        venue_id INTEGER,
        day TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        is_preserved INTEGER NOT NULL DEFAULT 0 CHECK(is_preserved IN (0,1))
    )""",
    "CREATE INDEX IF NOT EXISTS ix_teacher_institution ON teacher(institution_id)",
    "CREATE INDEX IF NOT EXISTS ix_subject_institution ON subject(institution_id)",
    "CREATE INDEX IF NOT EXISTS ix_school_class_institution ON school_class(institution_id)",
    "CREATE INDEX IF NOT EXISTS ix_class_arm_institution ON class_arm(institution_id)",
    "CREATE INDEX IF NOT EXISTS ix_version_institution_status ON timetable_version(institution_id, status)",
    "CREATE INDEX IF NOT EXISTS ix_generation_job_institution ON generation_job(institution_id, created_at)",
    "CREATE INDEX IF NOT EXISTS ix_candidate_job ON generation_candidate(job_id)",
    "CREATE INDEX IF NOT EXISTS ix_candidate_entry_candidate ON generation_candidate_entry(candidate_id)",
]


def main():
    if not DB_PATH.exists():
        raise SystemExit(f"Database not found: {DB_PATH}")
    con = sqlite3.connect(DB_PATH)
    try:
        con.execute("PRAGMA foreign_keys = ON")
        con.execute("BEGIN IMMEDIATE")
        for statement in SCHEMA:
            con.execute(statement)
        con.commit()
        tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        expected = {
            'institution_setting', 'teacher', 'subject', 'school_class', 'class_arm',
            'timetable_version', 'timetable_version_entry', 'generation_job',
            'generation_candidate', 'generation_candidate_entry'
        }
        missing = expected - tables
        if missing:
            raise RuntimeError(f"Migration verification failed; missing: {sorted(missing)}")
        print(f"Migration successful. Created/verified {len(expected)} new tables.")
        print("Legacy tables and records were not deleted or rebuilt.")
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

if __name__ == '__main__':
    main()
