"""
migrate_db.py — Safe schema migration for the HR Policy Chatbot SQLite database.

Adds any missing columns to existing tables without destroying data.
Run this once whenever you get OperationalError: no such column ...
"""
import os
import sys
import sqlite3

# Locate the database relative to this script (backend/scripts/ -> data/chatbot.db)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "..", "data", "chatbot.db")
DB_PATH = os.path.normpath(DB_PATH)

if not os.path.exists(DB_PATH):
    print(f"[ERROR] Database not found at: {DB_PATH}")
    sys.exit(1)

print(f"[Migrate] Using database: {DB_PATH}")

# ── Columns to ensure exist in each table ──────────────────────────
MIGRATIONS = {
    "tickets": [
        ("user_id",         "INTEGER"),
        ("answer_type",     "TEXT DEFAULT 'text'"),
        ("employee_viewed", "INTEGER DEFAULT 0"),
        ("employee_name",   "TEXT DEFAULT ''"),
        ("team_name",       "TEXT DEFAULT ''"),
        ("hr_response",     "TEXT"),
        ("status",          "TEXT DEFAULT 'open'"),
        ("created_at",      "TEXT"),
    ],
    "hr_users": [
        ("full_name",  "TEXT DEFAULT ''"),
        ("team_name",  "TEXT DEFAULT ''"),
        ("is_active",  "INTEGER DEFAULT 1"),
    ],
    "chat_sessions": [
        ("user_id",    "INTEGER"),
        ("title",      "TEXT DEFAULT 'New conversation'"),
        ("updated_at", "TEXT"),
    ],
    "chat_messages": [
        ("session_id", "TEXT"),
        ("role",       "TEXT"),
        ("content",    "TEXT"),
        ("created_at", "TEXT"),
    ],
    "ingestion_jobs": [
        ("progress_pct",  "INTEGER DEFAULT 0"),
        ("message",       "TEXT DEFAULT ''"),
        ("chunks_count",  "INTEGER DEFAULT 0"),
        ("error",         "TEXT"),
        ("updated_at",    "TEXT"),
    ],
}


def get_existing_columns(cursor, table: str) -> set:
    cursor.execute(f"PRAGMA table_info({table})")
    return {row[1] for row in cursor.fetchall()}


def get_existing_tables(cursor) -> set:
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    return {row[0] for row in cursor.fetchall()}


def run_migrations():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    existing_tables = get_existing_tables(cursor)
    total_added = 0

    for table, columns in MIGRATIONS.items():
        if table not in existing_tables:
            print(f"  [SKIP] Table '{table}' does not exist yet -- will be created at startup.")
            continue

        existing_cols = get_existing_columns(cursor, table)

        for col_name, col_def in columns:
            if col_name not in existing_cols:
                sql = f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}"
                print(f"  [ADD ] {table}.{col_name}  ({col_def})")
                cursor.execute(sql)
                total_added += 1
            else:
                print(f"  [OK  ] {table}.{col_name} already exists")

    conn.commit()
    conn.close()

    if total_added:
        print(f"\n[Migrate] Done -- {total_added} column(s) added. Restart the backend server.")
    else:
        print("\n[Migrate] Nothing to do -- all columns are up to date.")


if __name__ == "__main__":
    run_migrations()
