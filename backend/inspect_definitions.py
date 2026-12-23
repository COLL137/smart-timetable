import sqlite3

connection = sqlite3.connect("smart_timetable.db")

tables = [
    "institution_setting",
    "school_class",
    "class_arm",
    "subject",
    "teacher",
    "generation_job",
    "generation_candidate",
    "generation_candidate_entry",
    "timetable_version",
    "timetable_version_entry"
]

print("SQLITE FOREIGN KEY ENFORCEMENT:")
print(connection.execute("PRAGMA foreign_keys").fetchone()[0])

for table in tables:
    print(f"\n{'=' * 55}")
    print(f"TABLE: {table}")
    print("=" * 55)

    result = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
        (table,)
    ).fetchone()

    print(result[0] if result else "TABLE NOT FOUND")

connection.close()
