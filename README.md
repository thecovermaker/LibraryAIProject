# Library AI Project

A small library dashboard for Bayelsa Medical University (BMU), built with Streamlit and SQLite.

- **Ask the Library:** answers questions from `knowledge_base/faqs.md` (offline, no API key)
- **Catalogue:** search books and see which are available
- **Recommendations:** suggestions per member, with the reason for each
- **Borrow & Return:** record loans
- **Statistics:** most borrowed books, most active members, loan history

## Run it

```bash
cd LibraryAIproject
pip install -r requirements.txt
streamlit run library_ai_dashboard.py
```

The database is created with sample data on first run. Delete `library_ai.db` to reset it.

## Edit the FAQs

Add a `## Topic` heading, a `- Question` line and an `Answer:` line (one line) to the FAQ file.

## Test it

```bash
pip install pytest
pytest
```

## Before real use

This is a demo. It has sample data and **no login**, so anyone who opens it can record loans.
