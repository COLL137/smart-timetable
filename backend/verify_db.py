import sqlite3

connection = sqlite3.connect("smart_timetable.db")

print("DATABASE TABLES:")
tables = connection.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
).fetchall()

for table in tables:
    print("-", table[0])

print("\nFOREIGN KEY CHECK:")
print(connection.execute("PRAGMA foreign_key_check").fetchall())

connection.close()
