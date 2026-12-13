import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))

import faq_search
import library_data as data
from recommender import recommend


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "test.db"
    data.init_db(path)
    return path


def test_borrow_and_return(db):
    assert data.borrow_book(1, 9, db)
    assert not data.borrow_book(2, 9, db)          # already out
    assert not data.borrow_book(99, 10, db)        # unknown member
    loan = data.get_history(db).query("book_id == 9").history_id.iloc[0]
    assert data.return_book(loan, db)
    assert not data.return_book(loan, db)


def test_init_keeps_existing_data(db):
    data.borrow_book(1, 9, db)
    data.init_db(db)
    assert len(data.get_history(db)) == len(data.LOANS) + 1


def test_recommendations_are_unread_and_available(db):
    history = data.get_history(db)
    for user_id in (1, 2, 3, 4):
        books = data.get_books(db)
        titles = set(recommend(user_id, data.get_users(db), books, history, 10).title)
        assert titles
        assert not titles & set(history[history.user_id == user_id].title)
        assert titles <= set(books[books.available].title)


def test_never_borrowed_book_can_be_recommended(db):
    result = recommend(1, data.get_users(db), data.get_books(db), data.get_history(db), 10)
    assert "Quantum Physics Simplified" in set(result.title)


@pytest.mark.parametrize("query, topic", [
    ("What is BMU?", "BMU"),
    ("how can I apply for admission", "Admission"),
    ("when is the library open", "Library"),
    ("where do I get past questions", "Library"),
    ("how do I contact the librarian", "Library"),
    ("library email", "Library"),
    ("who is the VC", "Vice Chancellor"),
    ("who is the DVC", "Deputy Vice Chancellor"),
    ("name of the registrar", "Registrar"),
])
def test_faq_search(query, topic):
    assert faq_search.search(query, faq_search.load_faqs())["topic"] == topic


def test_faq_search_says_when_it_does_not_know():
    assert faq_search.search("how much is hostel accommodation", faq_search.load_faqs()) is None


def test_every_page_renders(tmp_path, monkeypatch):
    path = tmp_path / "app.db"
    for name in ("init_db", "connect"):
        monkeypatch.setattr(getattr(data, name), "__defaults__", (path,))
    for name in ("get_users", "get_books", "get_history"):
        monkeypatch.setattr(getattr(data, name), "__defaults__", (path,))
    app = AppTest.from_file(str(APP_DIR / "library_ai_dashboard.py"), default_timeout=30).run()
    for page in app.sidebar.radio[0].options:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, page
