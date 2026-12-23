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

for table in tables:
    print(f"\n--- {table}: FOREIGN KEYS ---")
    foreign_keys = connection.execute(
        f"PRAGMA foreign_key_list({table})"
    ).fetchall()

    if foreign_keys:
        for fk in foreign_keys:
            print(f"References {fk[2]}.{fk[4]} from {fk[3]}")
    else:
        print("No foreign keys found")

    print(f"--- {table}: INDEXES ---")
    indexes = connection.execute(
        f"PRAGMA index_list({table})"
    ).fetchall()

    if indexes:
        for index in indexes:
            print("-", index[1])
    else:
        print("No indexes found")

connection.close()
