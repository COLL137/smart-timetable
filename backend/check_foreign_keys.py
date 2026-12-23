from app import app, db

with app.app_context():
    with db.engine.connect() as connection:
        result = connection.exec_driver_sql(
            "PRAGMA foreign_keys"
        ).scalar()

        print("SQLite foreign-key enforcement:", result)

        if result == 1:
            print("SUCCESS: Foreign keys are enabled.")
        else:
            print("FAILED: Foreign keys are still disabled.")