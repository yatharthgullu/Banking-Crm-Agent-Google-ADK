"""SQLite connection helpers and schema initialization for the Banking CRM."""
import sqlite3

import config


def get_connection() -> sqlite3.Connection:
    """Open a SQLite connection with dict-like row access.

    Returns:
        A `sqlite3.Connection` with `row_factory` set to `sqlite3.Row` so rows
        can be accessed by column name.
    """
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create all five CRM tables if they do not already exist."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS customers (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                age INTEGER,
                city TEXT,
                employment_type TEXT,
                income_monthly REAL,
                credit_score INTEGER,
                relationship_years REAL,
                products_held TEXT,
                rm_assigned TEXT,
                last_contact_date TEXT
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT REFERENCES customers(id),
                date TEXT, type TEXT, amount REAL, category TEXT, description TEXT
            );

            CREATE TABLE IF NOT EXISTS loans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT REFERENCES customers(id),
                loan_type TEXT, principal REAL, outstanding REAL, emi REAL,
                tenure_months INTEGER, months_remaining INTEGER,
                status TEXT, start_date TEXT, close_date TEXT
            );

            CREATE TABLE IF NOT EXISTS interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT REFERENCES customers(id),
                date TEXT, channel TEXT, topic TEXT, outcome TEXT
            );

            CREATE TABLE IF NOT EXISTS products (
                id TEXT PRIMARY KEY,
                name TEXT, min_income REAL, min_credit_score INTEGER,
                min_relationship_months INTEGER, max_emi_burden_ratio REAL,
                eligible_employment_types TEXT
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def execute_query(sql: str, params: tuple = ()) -> list[dict]:
    """Run a SQL query and return all rows as a list of dicts.

    Args:
        sql: The SQL statement to execute.
        params: Parameter tuple bound to placeholders in the statement.

    Returns:
        A list of dicts, one per result row, keyed by column name.
    """
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        rows = cur.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()
