
import sqlite3

DATABASE = "smart_timetable.db"

connection = sqlite3.connect(DATABASE)
connection.execute("PRAGMA foreign_keys = OFF")

try:
    connection.execute("BEGIN IMMEDIATE")

    # Preserve the original venue records and IDs.
    original_venues = connection.execute("""
        SELECT id, name, capacity, institution_id
        FROM classroom
        ORDER BY id
    """).fetchall()

    original_count = len(original_venues)

    # Ensure every venue belongs to an institution.
    if any(row[3] is None for row in original_venues):
        raise Exception("A venue has no institution_id. Migration stopped.")

    # Ensure there are no duplicate names within an institution.
    duplicates = connection.execute("""
        SELECT institution_id, name, COUNT(*)
        FROM classroom
        GROUP BY institution_id, name
        HAVING COUNT(*) > 1
    """).fetchall()

    if duplicates:
        raise Exception(f"Duplicate venue names found: {duplicates}")

    # Record timetable references before migration.
    original_references = connection.execute("""
        SELECT id, venue_id
        FROM timetable_entry
        ORDER BY id
    """).fetchall()

    # Build the replacement table.
    connection.execute("""
        CREATE TABLE classroom_new (
            id INTEGER NOT NULL PRIMARY KEY,
            name VARCHAR(60) NOT NULL,
            capacity INTEGER NOT NULL,
            institution_id INTEGER NOT NULL,
            CONSTRAINT uq_venue_institution_name
                UNIQUE (institution_id, name),
            FOREIGN KEY (institution_id)
                REFERENCES institution(id)
        )
    """)

    # Copy all existing records, preserving their IDs.
    connection.executemany("""
        INSERT INTO classroom_new
            (id, name, capacity, institution_id)
        VALUES (?, ?, ?, ?)
    """, original_venues)

    # Replace the old table.
    connection.execute("DROP TABLE classroom")
    connection.execute("""
        ALTER TABLE classroom_new RENAME TO classroom
    """)

    # Verify venue records.
    migrated_venues = connection.execute("""
        SELECT id, name, capacity, institution_id
        FROM classroom
        ORDER BY id
    """).fetchall()

    if migrated_venues != original_venues:
        raise Exception("Venue records did not match after migration.")

    if len(migrated_venues) != original_count:
        raise Exception("Venue record count changed.")

    # Verify timetable references.
    migrated_references = connection.execute("""
        SELECT id, venue_id
        FROM timetable_entry
        ORDER BY id
    """).fetchall()

    if migrated_references != original_references:
        raise Exception("Timetable references changed.")

    connection.commit()

    print("SUCCESS: Venue uniqueness migration completed.")
    print(f"Venue records preserved: {original_count}")
    print("Venue IDs preserved.")
    print("Timetable references preserved.")
    print("New rule: venue names are unique per institution.")

except Exception as error:
    connection.rollback()
    print("MIGRATION FAILED:", error)
    raise

finally:
    connection.close()

# Check foreign-key integrity after migration.
connection = sqlite3.connect(DATABASE)
violations = connection.execute("PRAGMA foreign_key_check").fetchall()

print("Foreign-key violations:", violations)

if violations:
    connection.close()
    raise Exception("Foreign-key integrity check failed.")

connection.close()
