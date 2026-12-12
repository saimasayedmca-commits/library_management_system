"""
Optional helper: creates the database, tables and sample data by running
database/library.sql through mysql-connector (no mysql command line needed).

    python setup_database.py
"""
from config.settings import DB_CONFIG, SQL_SCRIPT
from database import Database
from exceptions import AppError


def main() -> int:
    """Prompt for confirmation and execute the schema/seed SQL script."""
    if not SQL_SCRIPT.is_file():
        print(f"Setup failed:\nSQL script not found: {SQL_SCRIPT}")
        return 1

    if DB_CONFIG.get("password") == "your_mysql_password":
        print("Warning: DB_CONFIG['password'] is still set to the placeholder value in config/settings.py.")

    try:
        answer = input("This will DROP and recreate all library tables. Continue? (yes/no): ")
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled.")
        return 1

    if answer.strip().lower() != "yes":
        print("Cancelled.")
        return 1

    try:
        count = Database.run_script(SQL_SCRIPT)
        print(f"Done - {count} SQL statements executed. Login: admin / Admin@123")
        return 0
    except (AppError, OSError) as error:
        print(f"Setup failed:\n{error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
