"""Library Management System built with Streamlit and SQLite."""
from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

DB_PATH = Path(__file__).with_name("library.db")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_db() -> None:
    with connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                isbn TEXT UNIQUE,
                category TEXT NOT NULL DEFAULT 'General',
                total_copies INTEGER NOT NULL DEFAULT 1 CHECK(total_copies >= 0),
                available_copies INTEGER NOT NULL DEFAULT 1 CHECK(
                    available_copies >= 0 AND available_copies <= total_copies
                )
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS loans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id INTEGER NOT NULL REFERENCES books(id),
                borrower TEXT NOT NULL,
                borrowed_on TEXT NOT NULL,
                due_on TEXT NOT NULL,
                returned_on TEXT
            )
        """)
        conn.commit()


def add_book(title: str, author: str, isbn: str, category: str, copies: int) -> None:
    with connect() as conn:
        conn.execute(
            """INSERT INTO books(title, author, isbn, category, total_copies, available_copies)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (title.strip(), author.strip(), isbn.strip() or None, category.strip(), copies, copies),
        )


def get_books(search: str = "") -> pd.DataFrame:
    with connect() as conn:
        return pd.read_sql_query(
            """SELECT id, title, author, COALESCE(isbn, '') AS isbn, category,
                      total_copies, available_copies
               FROM books
               WHERE title LIKE ? OR author LIKE ? OR COALESCE(isbn, '') LIKE ?
               ORDER BY title""",
            conn,
            params=(f"%{search}%", f"%{search}%", f"%{search}%"),
        )


def borrow_book(book_id: int, borrower: str, due_on: date) -> None:
    with connect() as conn:
        book = conn.execute(
            "SELECT available_copies FROM books WHERE id = ?", (book_id,)
        ).fetchone()
        if book is None or book["available_copies"] < 1:
            raise ValueError("This book is not currently available.")
        conn.execute(
            "INSERT INTO loans(book_id, borrower, borrowed_on, due_on) VALUES (?, ?, ?, ?)",
            (book_id, borrower.strip(), date.today().isoformat(), due_on.isoformat()),
        )
        conn.execute(
            "UPDATE books SET available_copies = available_copies - 1 WHERE id = ?",
            (book_id,),
        )


def return_book(loan_id: int) -> None:
    with connect() as conn:
        loan = conn.execute(
            "SELECT book_id, returned_on FROM loans WHERE id = ?", (loan_id,)
        ).fetchone()
        if loan is None or loan["returned_on"] is not None:
            raise ValueError("This loan is already returned or does not exist.")
        conn.execute(
            "UPDATE loans SET returned_on = ? WHERE id = ?",
            (date.today().isoformat(), loan_id),
        )
        conn.execute(
            "UPDATE books SET available_copies = available_copies + 1 WHERE id = ?",
            (loan["book_id"],),
        )


def get_loans(active_only: bool = False) -> pd.DataFrame:
    query = """
        SELECT loans.id, books.title, loans.borrower, loans.borrowed_on,
               loans.due_on, loans.returned_on
        FROM loans JOIN books ON books.id = loans.book_id
    """
    if active_only:
        query += " WHERE loans.returned_on IS NULL"
    query += " ORDER BY loans.borrowed_on DESC"
    with connect() as conn:
        return pd.read_sql_query(query, conn)


def main() -> None:
    st.set_page_config(page_title="Library Management", page_icon="📚", layout="wide")
    initialize_db()
    st.title("📚 Library Management System")
    st.caption("A simple book inventory and lending tracker powered by Python, Streamlit and SQLite.")

    books = get_books()
    loans = get_loans(active_only=True)
    total_titles = len(books)
    total_copies = int(books["total_copies"].sum()) if not books.empty else 0
    available = int(books["available_copies"].sum()) if not books.empty else 0

    c1, c2, c3 = st.columns(3)
    c1.metric("Book titles", total_titles)
    c2.metric("Total copies", total_copies)
    c3.metric("Books currently loaned", len(loans))

    pages = ["Dashboard", "Books", "Add a book", "Issue a book", "Returns", "Loan history"]
    page = st.sidebar.radio("Navigation", pages)

    if page == "Dashboard":
        st.subheader("Inventory overview")
        if books.empty:
            st.info("No books yet. Add your first book from the sidebar.")
        else:
            st.dataframe(books, use_container_width=True, hide_index=True)
            st.bar_chart(books.set_index("title")["available_copies"])
        st.subheader("Active loans")
        st.dataframe(loans, use_container_width=True, hide_index=True)

    elif page == "Books":
        st.subheader("Search the catalogue")
        term = st.text_input("Search by title, author or ISBN")
        results = get_books(term)
        st.dataframe(results, use_container_width=True, hide_index=True)
        st.caption(f"{len(results)} matching title(s)")

    elif page == "Add a book":
        st.subheader("Register a new book")
        with st.form("add_book_form", clear_on_submit=True):
            title = st.text_input("Book title")
            author = st.text_input("Author")
            isbn = st.text_input("ISBN (optional)")
            category = st.text_input("Category", value="General")
            copies = st.number_input("Number of copies", min_value=1, max_value=10000, value=1)
            submitted = st.form_submit_button("Add book")
        if submitted:
            if not title.strip() or not author.strip():
                st.error("Title and author are required.")
            else:
                try:
                    add_book(title, author, isbn, category or "General", int(copies))
                    st.success("Book added successfully.")
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error("That ISBN already exists. Check the catalogue.")

    elif page == "Issue a book":
        st.subheader("Issue a book to a borrower")
        available_books = books[books["available_copies"] > 0] if not books.empty else books
        if available_books.empty:
            st.info("There are no available books to issue.")
        else:
            options = {
                f'{row.title} — {row.author} (ID {row.id})': int(row.id)
                for row in available_books.itertuples()
            }
            with st.form("issue_book_form"):
                selected = st.selectbox("Book", list(options))
                borrower = st.text_input("Borrower name")
                due_on = st.date_input("Due date", value=date.today())
                submitted = st.form_submit_button("Issue book")
            if submitted:
                if not borrower.strip():
                    st.error("Enter the borrower's name.")
                elif due_on < date.today():
                    st.error("The due date cannot be in the past.")
                else:
                    try:
                        borrow_book(options[selected], borrower, due_on)
                        st.success("Book issued successfully.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))

    elif page == "Returns":
        st.subheader("Process a book return")
        active = get_loans(active_only=True)
        if active.empty:
            st.info("There are no active loans.")
        else:
            active["display"] = active.apply(
                lambda r: f'Loan #{r["id"]}: {r["title"]} — {r["borrower"]} (due {r["due_on"]})',
                axis=1,
            )
            selected = st.selectbox("Select loan", active["display"].tolist())
            loan_id = int(active.loc[active["display"] == selected, "id"].iloc[0])
            if st.button("Mark as returned", type="primary"):
                return_book(loan_id)
                st.success("Return recorded.")
                st.rerun()

    elif page == "Loan history":
        st.subheader("All borrowing records")
        history = get_loans()
        if not history.empty:
            history["status"] = history["returned_on"].fillna("On loan")
            st.dataframe(history, use_container_width=True, hide_index=True)
        else:
            st.info("No loan records yet.")


if __name__ == "__main__":
    main()
