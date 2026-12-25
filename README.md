# Python Library Management System

A beginner-friendly library inventory and book-lending web app built with **Python**, **Streamlit**, **SQLite**, and **Pandas**.

## Features

- Add books with title, author, ISBN, category, and copy count
- Search the catalogue by title, author, or ISBN
- Issue available books to borrowers with due dates
- Record returns and automatically update available stock
- View active loans and full loan history
- Dashboard metrics and an availability chart
- Persistent local SQLite database

## Run locally

1. Install Python 3.9 or newer.
2. Clone this repository and open its folder.
3. Create and activate a virtual environment (recommended).
4. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

5. Start the application:

   ```bash
   streamlit run app.py
   ```

The app creates `library.db` automatically on first run. The database is stored locally beside `app.py`.

## Project structure

```
Python-Library-Management/
├── app.py
├── requirements.txt
├── README.md
└── .gitignore
```

## Tech stack

- Python — application logic
- Streamlit — web interface
- SQLite — persistent storage
- Pandas — catalogue and loan tables

## Future improvements

- User authentication and librarian/member roles
- Fine calculation for overdue books
- Export reports to CSV/PDF
- Book cover images and barcode support

## License

This project is provided for educational and portfolio use.
