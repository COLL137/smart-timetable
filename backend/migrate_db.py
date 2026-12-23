import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "smart_timetable.db"

connection = sqlite3.connect(DB_PATH)

try:
    cursor = connection.cursor()

    # Migration 1: Add lecturer_id to course if missing.
    cursor.execute("PRAGMA table_info(course)")
    course_columns = [column[1] for column in cursor.fetchall()]

    if "lecturer_id" not in course_columns:
        cursor.execute("""
            ALTER TABLE course
            ADD COLUMN lecturer_id INTEGER
            REFERENCES lecturer(id)
        """)
        print("Success: lecturer_id column added.")
    else:
        print("The lecturer_id column already exists.")

    # Migration 2: Add is_active to institution if missing.
    cursor.execute("PRAGMA table_info(institution)")
    institution_columns = [column[1] for column in cursor.fetchall()]

    if institution_columns and "is_active" not in institution_columns:
        cursor.execute("""
            ALTER TABLE institution
            ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1
        """)
        print("Success: is_active column added to institution.")

    elif "is_active" in institution_columns:
        print("The is_active column already exists.")

    else:
        print(
            "The institution table does not exist yet. "
            "Start the Flask application first."
        )

    # Migration 3: Add institution_id to course if missing.
    cursor.execute("PRAGMA table_info(course)")
    course_columns = [column[1] for column in cursor.fetchall()]

    if "institution_id" not in course_columns:
        cursor.execute("""
            ALTER TABLE course
            ADD COLUMN institution_id INTEGER
            REFERENCES institution(id)
        """)
        print("Success: institution_id column added to course.")

    else:
        print("The institution_id column already exists in course.")

    # Migration 4: Add institution_id to lecturer if missing.
    cursor.execute("PRAGMA table_info(lecturer)")
    lecturer_columns = [column[1] for column in cursor.fetchall()]

    if "institution_id" not in lecturer_columns:
        cursor.execute("""
            ALTER TABLE lecturer
            ADD COLUMN institution_id INTEGER
            REFERENCES institution(id)
        """)
        print("Success: institution_id column added to lecturer.")

    else:
        print("The institution_id column already exists in lecturer.")

    # Migration 5: Add institution_id to classroom if missing.
    cursor.execute("PRAGMA table_info(classroom)")
    venue_columns = [column[1] for column in cursor.fetchall()]

    if "institution_id" not in venue_columns:
        cursor.execute("""
            ALTER TABLE classroom
            ADD COLUMN institution_id INTEGER
            REFERENCES institution(id)
        """)
        print("Success: institution_id column added to classroom.")

    else:
        print("The institution_id column already exists in classroom.")

    # Migration 6: Add institution_id to student_group if missing.
    cursor.execute("PRAGMA table_info(student_group)")
    group_columns = [column[1] for column in cursor.fetchall()]

    if group_columns and "institution_id" not in group_columns:
        cursor.execute("""
            ALTER TABLE student_group
            ADD COLUMN institution_id INTEGER
            REFERENCES institution(id)
        """)
        print("Success: institution_id column added to student_group.")

    elif "institution_id" in group_columns:
        print("The institution_id column already exists in student_group.")

    else:
        print("The student_group table does not exist.")

    connection.commit()

except Exception:
    connection.rollback()
    raise

finally:
    connection.close()
