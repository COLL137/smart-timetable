import sqlite3

connection = sqlite3.connect("smart_timetable.db")

tables = [
    "institution",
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

for table in tables:
    print(f"\n--- {table} ---")
    columns = connection.execute(f"PRAGMA table_info({table})").fetchall()
    for column in columns:
        print(f"{column[1]} | {column[2]} | NOT NULL: {column[3]}")

connection.close()
