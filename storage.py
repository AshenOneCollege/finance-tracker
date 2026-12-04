"""The ledger: everything to do with saving and loading data.

This file has no Kivy in it at all. The interface asks the Ledger for data
and tells it what to save, so the same code could sit behind any interface.
"""
import os
import re
import sqlite3

from csv_tools import build_csv, parse_csv
from demo import load_demo_data
from reports import TRANSACTIONS_QUERY, month_summary

HEX_COLOUR = re.compile(r"^#[0-9a-fA-F]{6}$")

SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL UNIQUE,
    colour        TEXT    NOT NULL DEFAULT '#8a8f98',
    monthly_limit INTEGER NOT NULL DEFAULT 0          -- in pence, 0 means no limit
);

CREATE TABLE IF NOT EXISTS transactions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    date        TEXT    NOT NULL,                     -- YYYY-MM-DD
    description TEXT    NOT NULL,
    amount      INTEGER NOT NULL CHECK (amount > 0),  -- in pence, always positive
    kind        TEXT    NOT NULL CHECK (kind IN ('income', 'expense')),
    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

DEFAULT_SETTINGS = {
    "app_name": "Lloyds finance tracker",
    "currency": "£",
    "theme": "dark",
    "accent": "#3ddc97",
    "monthly_budget": "60000",  # £600.00
}

DEFAULT_CATEGORIES = [
    # name, colour, monthly limit in pence
    ("Food", "#ff9f43", 15000),
    ("Transport", "#54a0ff", 6000),
    ("Bills", "#a29bfe", 10000),
    ("Fun", "#ff6b81", 8000),
    ("Shopping", "#feca57", 10000),
    ("Other", "#8a8f98", 0),
]


class Ledger:
    def __init__(self, path):
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row  # lets us write row["amount"] instead of row[3]
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._create()

    def _create(self):
        """Make the tables and fill in defaults. Safe to run every time the app starts."""
        self.conn.executescript(SCHEMA)
        for key, value in DEFAULT_SETTINGS.items():
            self.conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (key, value))
        if self.conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 0:
            self.conn.executemany(
                "INSERT INTO categories (name, colour, monthly_limit) VALUES (?, ?, ?)", DEFAULT_CATEGORIES
            )
        self.conn.commit()

    # ----- settings -----

    def settings(self):
        return {row["key"]: row["value"] for row in self.conn.execute("SELECT key, value FROM settings")}

    def save_settings(self, values):
        self.conn.executemany("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", list(values.items()))
        self.conn.commit()

    # ----- categories -----

    def categories(self):
        return self.conn.execute("""
            SELECT c.*, COUNT(t.id) AS uses
            FROM categories c LEFT JOIN transactions t ON t.category_id = c.id
            GROUP BY c.id ORDER BY c.name
        """).fetchall()

    def category_name_taken(self, name, ignore_id=None):
        row = self.conn.execute(
            "SELECT 1 FROM categories WHERE lower(name) = lower(?) AND id IS NOT ?", (name, ignore_id)
        ).fetchone()
        return row is not None

    def add_category(self, name, colour, limit):
        self.conn.execute("INSERT INTO categories (name, colour, monthly_limit) VALUES (?, ?, ?)", (name, colour, limit))
        self.conn.commit()

    def update_category(self, cat_id, name, colour, limit):
        self.conn.execute(
            "UPDATE categories SET name = ?, colour = ?, monthly_limit = ? WHERE id = ?", (name, colour, limit, cat_id)
        )
        self.conn.commit()

    def delete_category(self, cat_id):
        self.conn.execute("DELETE FROM categories WHERE id = ?", (cat_id,))  # its transactions become Uncategorised
        self.conn.commit()

    # ----- transactions -----

    def has_transactions(self):
        return self.conn.execute("SELECT 1 FROM transactions LIMIT 1").fetchone() is not None

    def transaction(self, tx_id):
        return self.conn.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,)).fetchone()

    def transactions(self, month, category="", search=""):
        sql = TRANSACTIONS_QUERY + " WHERE substr(t.date, 1, 7) = ?"
        params = [month]
        if category == "none":
            sql += " AND t.category_id IS NULL"
        elif category:
            sql += " AND t.category_id = ?"
            params.append(int(category))
        if search:
            sql += " AND t.description LIKE ?"
            params.append(f"%{search}%")
        return self.conn.execute(sql + " ORDER BY t.date DESC, t.id DESC", params).fetchall()

    def add_transaction(self, data):
        self.conn.execute(
            "INSERT INTO transactions (date, description, amount, kind, category_id) VALUES (?, ?, ?, ?, ?)",
            (data["date"], data["description"], data["amount"], data["kind"], data["category_id"]),
        )
        self.conn.commit()

    def update_transaction(self, tx_id, data):
        self.conn.execute(
            "UPDATE transactions SET date = ?, description = ?, amount = ?, kind = ?, category_id = ? WHERE id = ?",
            (data["date"], data["description"], data["amount"], data["kind"], data["category_id"], tx_id),
        )
        self.conn.commit()

    def delete_transaction(self, tx_id):
        self.conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
        self.conn.commit()

    # ----- reports, CSV and demo data -----

    def summary(self, month):
        return month_summary(self.conn, month, int(self.settings()["monthly_budget"]))

    def export_csv(self, path):
        rows = self.conn.execute(TRANSACTIONS_QUERY + " ORDER BY t.date, t.id").fetchall()
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(build_csv(rows))
        return len(rows)

    def import_csv(self, text):
        """Returns (number imported, errors). Nothing is saved if there are any errors."""
        rows, errors = parse_csv(text)
        if errors:
            return 0, errors
        known = {r["name"].lower(): r["id"] for r in self.conn.execute("SELECT id, name FROM categories")}
        for row in rows:
            name = row["category"]
            if name and name.lower() not in known:  # new category in the file? make it
                cursor = self.conn.execute("INSERT INTO categories (name) VALUES (?)", (name[:30],))
                known[name.lower()] = cursor.lastrowid
            self.conn.execute(
                "INSERT INTO transactions (date, description, amount, kind, category_id) VALUES (?, ?, ?, ?, ?)",
                (row["date"], row["description"], row["amount"], row["kind"], known.get(name.lower()) if name else None),
            )
        self.conn.commit()  # one commit at the end: all of the file goes in, or none of it does
        return len(rows), []

    def load_demo(self):
        if self.has_transactions():
            return 0
        return load_demo_data(self.conn)
