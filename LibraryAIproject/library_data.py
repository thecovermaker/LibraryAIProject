"""Database setup, queries and the borrow/return actions."""
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).with_name("library_ai.db")

SCHEMA = """
CREATE TABLE Users (
    user_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT UNIQUE,
    preferences TEXT            -- comma-separated genres
);
CREATE TABLE Books (
    book_id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    genre TEXT
);
CREATE TABLE Borrowing_History (
    history_id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES Users(user_id),
    book_id INTEGER NOT NULL REFERENCES Books(book_id),
    borrow_date TEXT NOT NULL,
    return_date TEXT            -- NULL while the book is on loan
);
-- The database itself refuses to lend a book that is already out.
CREATE UNIQUE INDEX one_open_loan_per_book
    ON Borrowing_History(book_id) WHERE return_date IS NULL;
"""

# Sample data only: replace with real catalogue and member records.
USERS = [
    (1, "Ada Okoro", "ada.okoro@example.com", "Technology,Science"),
    (2, "Tunde Balogun", "tunde.b@example.com", "Fiction,History"),
    (3, "Ebiye Pere", "ebiye.p@example.com", "Education,Technology"),
    (4, "Ngozi Nwosu", "ngozi.n@example.com", "Fiction,Romance"),
]
BOOKS = [
    (1, "Introduction to Python", "Mark Lutz", "Technology"),
    (2, "Data Science Handbook", "Jake VanderPlas", "Science"),
    (3, "African History Overview", "Toyin Falola", "History"),
    (4, "Romance in the Delta", "Amaka Emeka", "Romance"),
    (5, "Bayelsa Stories", "Keme Braye", "Fiction"),
    (6, "Machine Learning Basics", "Andrew Ng", "Technology"),
    (7, "Educational Psychology", "Anita Woolfolk", "Education"),
    (8, "Nigerian Short Stories", "Chinua Achebe", "Fiction"),
    (9, "Quantum Physics Simplified", "Leonard Susskind", "Science"),
    (10, "History of the Niger Delta", "Ebimo Timi", "History"),
]
# (user_id, book_id, borrowed N days ago, returned N days ago or None)
LOANS = [
    (1, 1, 30, 23), (1, 2, 18, 10), (1, 6, 40, 31),
    (2, 3, 40, 32), (2, 5, 28, 14), (2, 8, 30, 22),
    (3, 7, 50, 42), (3, 1, 22, 12), (3, 6, 9, None),
    (4, 4, 33, 27), (4, 8, 21, 7), (4, 5, 6, None),
]


def connect(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return closing(conn)


def init_db(db_path=DB_PATH):
    """Create and seed the database once. Existing data is never overwritten."""
    with connect(db_path) as conn:
        if conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'Books'").fetchone():
            return
        today = date.today()
        ago = lambda days: None if days is None else str(today - timedelta(days=days))
        conn.executescript(SCHEMA)
        with conn:
            conn.executemany("INSERT INTO Users VALUES (?, ?, ?, ?)", USERS)
            conn.executemany("INSERT INTO Books VALUES (?, ?, ?, ?)", BOOKS)
            conn.executemany(
                "INSERT INTO Borrowing_History (user_id, book_id, borrow_date, return_date)"
                " VALUES (?, ?, ?, ?)",
                [(u, b, ago(out), ago(back)) for u, b, out, back in LOANS],
            )


def _query(sql, db_path):
    with connect(db_path) as conn:
        return pd.read_sql_query(sql, conn)


def get_users(db_path=DB_PATH):
    return _query("SELECT * FROM Users ORDER BY name", db_path)


def get_books(db_path=DB_PATH):
    books = _query(
        """SELECT b.*, NOT EXISTS (SELECT 1 FROM Borrowing_History h
                  WHERE h.book_id = b.book_id AND h.return_date IS NULL) AS available
           FROM Books b ORDER BY b.title""",
        db_path,
    )
    books["available"] = books["available"].astype(bool)
    return books


def get_history(db_path=DB_PATH):
    return _query(
        """SELECT h.*, u.name, b.title FROM Borrowing_History h
           JOIN Users u USING (user_id) JOIN Books b USING (book_id)
           ORDER BY h.borrow_date DESC""",
        db_path,
    )


def borrow_book(user_id, book_id, db_path=DB_PATH):
    """Return True if the loan was recorded, False if it was refused."""
    with connect(db_path) as conn:
        try:
            with conn:
                conn.execute(
                    "INSERT INTO Borrowing_History (user_id, book_id, borrow_date)"
                    " VALUES (?, ?, ?)",
                    (int(user_id), int(book_id), str(date.today())),
                )
        except sqlite3.IntegrityError:
            return False
    return True


def return_book(history_id, db_path=DB_PATH):
    with connect(db_path) as conn, conn:
        cur = conn.execute(
            "UPDATE Borrowing_History SET return_date = ?"
            " WHERE history_id = ? AND return_date IS NULL",
            (str(date.today()), int(history_id)),
        )
        return cur.rowcount == 1
