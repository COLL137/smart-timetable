
import sqlite3
import os

DB_PATH = "smart_timetable.db"

if not os.path.exists(DB_PATH):
    raise FileNotFoundError(DB_PATH)

connection = sqlite3.connect(DB_PATH)

try:
    connection.execute("PRAGMA foreign_keys = OFF")
    connection.execute("BEGIN IMMEDIATE")

    # Confirm the current course table exists.
    table = connection.execute("""
        SELECT sql
        FROM sqlite_master
        WHERE type = 'table' AND name = 'course'
    """).fetchone()

    if not table:
        raise RuntimeError("Course table was not found.")

    # Confirm there are no duplicate codes within institutions.
    duplicates = connection.execute("""
        SELECT institution_id, code, COUNT(*)
        FROM course
        GROUP BY institution_id, code
        HAVING COUNT(*) > 1
    """).fetchall()

    if duplicates:
        raise RuntimeError(
            f"Duplicate course codes found: {duplicates}"
        )

    # Preserve the original course table and all its IDs.
    connection.execute("""
        CREATE TABLE course_new (
            id INTEGER NOT NULL PRIMARY KEY,
            code VARCHAR(20) NOT NULL,
            title VARCHAR(120) NOT NULL,
            department VARCHAR(100) NOT NULL,
            level VARCHAR(20) NOT NULL,
            duration INTEGER NOT NULL,
            lecturer_id INTEGER REFERENCES lecturer(id),
            institution_id INTEGER REFERENCES institution(id),
            CONSTRAINT uq_course_institution_code
                UNIQUE (institution_id, code)
        )
    """)

    connection.execute("""
        INSERT INTO course_new (
            id, code, title, department, level,
            duration, lecturer_id, institution_id
        )
        SELECT
            id, code, title, department, level,
            duration, lecturer_id, institution_id
        FROM course
    """)

    connection.execute("DROP TABLE course")
    connection.execute("ALTER TABLE course_new RENAME TO course")

    # Confirm all course records were preserved.
    count = connection.execute(
        "SELECT COUNT(*) FROM course"
    ).fetchone()[0]

    if count != 18:
        raise RuntimeError(
            f"Expected 18 courses, found {count}."
        )

    connection.commit()

    print("SUCCESS: Course uniqueness migration completed.")
    print("Course records preserved:", count)
    print("New rule: course codes are unique per institution.")

except Exception:
    connection.rollback()
    raise

finally:
    connection.close()

# Reopen with foreign keys enabled and check references.
check = sqlite3.connect(DB_PATH)

try:
    check.execute("PRAGMA foreign_keys = ON")

    violations = check.execute(
        "PRAGMA foreign_key_check"
    ).fetchall()

    print("Foreign-key violations:", violations)

    print("\nUpdated course table:")
    print(check.execute("""
        SELECT sql
        FROM sqlite_master
        WHERE type = 'table' AND name = 'course'
    """).fetchone()[0])

    if violations:
        raise RuntimeError("Foreign-key validation failed.")

finally:
    check.close()
