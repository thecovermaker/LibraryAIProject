
import os
import pandas as pd
import sqlite3
import numpy as np
from datetime import datetime, timedelta
from numpy.linalg import norm
import streamlit as st
import altair as alt

# -----------------------------
# Function: Setup Library Data
# -----------------------------
def setup_library_data():
    conn = sqlite3.connect('library_ai_new.db')
    c = conn.cursor()

    # Drop and recreate tables
    c.executescript('''
    DROP TABLE IF EXISTS Borrowing_History;
    DROP TABLE IF EXISTS Books;
    DROP TABLE IF EXISTS Users;

    CREATE TABLE Users (
        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE,
        preferences TEXT
    );

    CREATE TABLE Books (
        book_id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        author TEXT NOT NULL,
        genre TEXT,
        availability BOOLEAN DEFAULT 1
    );

    CREATE TABLE Borrowing_History (
        history_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        book_id INTEGER,
        borrow_date DATE,
        return_date DATE,
        FOREIGN KEY (user_id) REFERENCES Users(user_id),
        FOREIGN KEY (book_id) REFERENCES Books(book_id)
    );
    ''')

    # Insert sample data
    users = [
        ("Ada Okoro", "ada.okoro@example.com", "genre:Technology,Science"),
        ("Tunde Balogun", "tunde.b@example.com", "genre:Fiction,History"),
        ("Ebiye Pere", "ebiye.p@example.com", "genre:Education,Technology"),
        ("Ngozi Nwosu", "ngozi.n@example.com", "genre:Fiction,Romance"),
    ]

    books = [
        ("Introduction to Python", "Mark Lutz", "Technology", 1),
        ("Data Science Handbook", "Jake VanderPlas", "Science", 1),
        ("African History Overview", "Toyin Falola", "History", 1),
        ("Romance in the Delta", "Amaka Emeka", "Romance", 1),
        ("Bayelsa Stories", "Keme Braye", "Fiction", 1),
        ("Machine Learning Basics", "Andrew Ng", "Technology", 1),
        ("Educational Psychology", "Anita Woolfolk", "Education", 1),
        ("Nigerian Short Stories", "Chinua Achebe", "Fiction", 1),
        ("Quantum Physics Simplified", "Leonard Susskind", "Science", 1),
        ("History of the Niger Delta", "Ebimo Timi", "History", 1),
    ]

    c.executemany("INSERT INTO Users (name, email, preferences) VALUES (?, ?, ?);", users)
    c.executemany("INSERT INTO Books (title, author, genre, availability) VALUES (?, ?, ?, ?);", books)

    # Map IDs
    c.execute("SELECT user_id, name FROM Users")
    user_map = {name: uid for uid, name in c.fetchall()}

    c.execute("SELECT book_id, title FROM Books")
    book_map = {title: bid for bid, title in c.fetchall()}

    # Borrowing history
    now = datetime.now()
    borrows = [
        (user_map["Ada Okoro"], book_map["Introduction to Python"], (now - timedelta(days=30)).date(), (now - timedelta(days=20)).date()),
        (user_map["Ada Okoro"], book_map["Data Science Handbook"], (now - timedelta(days=18)).date(), (now - timedelta(days=10)).date()),
        (user_map["Ada Okoro"], book_map["Machine Learning Basics"], (now - timedelta(days=8)).date(), None),
        (user_map["Tunde Balogun"], book_map["African History Overview"], (now - timedelta(days=40)).date(), (now - timedelta(days=32)).date()),
        (user_map["Tunde Balogun"], book_map["Bayelsa Stories"], (now - timedelta(days=28)).date(), (now - timedelta(days=14)).date()),
        (user_map["Tunde Balogun"], book_map["Nigerian Short Stories"], (now - timedelta(days=12)).date(), None),
        (user_map["Ebiye Pere"], book_map["Educational Psychology"], (now - timedelta(days=50)).date(), (now - timedelta(days=42)).date()),
        (user_map["Ebiye Pere"], book_map["Introduction to Python"], (now - timedelta(days=22)).date(), (now - timedelta(days=12)).date()),
        (user_map["Ebiye Pere"], book_map["Machine Learning Basics"], (now - timedelta(days=9)).date(), None),
        (user_map["Ngozi Nwosu"], book_map["Romance in the Delta"], (now - timedelta(days=33)).date(), (now - timedelta(days=27)).date()),
        (user_map["Ngozi Nwosu"], book_map["Nigerian Short Stories"], (now - timedelta(days=21)).date(), (now - timedelta(days=7)).date()),
        (user_map["Ngozi Nwosu"], book_map["Bayelsa Stories"], (now - timedelta(days=6)).date(), None),
    ]

    c.executemany("INSERT INTO Borrowing_History (user_id, book_id, borrow_date, return_date) VALUES (?, ?, ?, ?);", borrows)
    conn.commit()

    # Load data
    users_df = pd.read_sql_query("SELECT * FROM Users", conn)
    books_df = pd.read_sql_query("SELECT * FROM Books", conn)
    history_df = pd.read_sql_query("SELECT * FROM Borrowing_History", conn)

    # Recommendation engine
    interaction = history_df.groupby(['user_id', 'book_id']).size().unstack(fill_value=0)
    interaction = (interaction > 0).astype(int)
    interaction_np = interaction.values.astype(float)
    norms = norm(interaction_np, axis=1)
    norms[norms == 0] = 1.0
    interaction_norm = interaction_np / norms[:, None]
    similarity = interaction_norm @ interaction_norm.T
    user_ids = interaction.index.tolist()
    item_ids = interaction.columns.tolist()

    def recommend_for_user(target_user_id, top_k=5):
        if target_user_id not in interaction.index:
            return []
        idx = interaction.index.get_loc(target_user_id)
        sim_vec = similarity[idx]
        sim_vec[idx] = 0
        scores = sim_vec @ interaction_np
        already = set(interaction.loc[target_user_id][interaction.loc[target_user_id] > 0].index)
        item_score_pairs = [(item_id, score) for item_id, score in zip(item_ids, scores) if item_id not in already]
        item_score_pairs.sort(key=lambda x: x[1], reverse=True)
        user_pref = users_df.loc[users_df['user_id'] == target_user_id, 'preferences'].values
        pref_genres = []
        if len(user_pref) and isinstance(user_pref[0], str):
            pref_genres = [p.split(':')[-1] for p in user_pref[0].split(',')]
        boosted = []
        for item_id, score in item_score_pairs:
            genre = books_df.loc[books_df['book_id'] == item_id, 'genre'].values[0]
            boost = 0.3 if genre in pref_genres else 0.0
            boosted.append((item_id, score + boost))
        boosted.sort(key=lambda x: x[1], reverse=True)
        top_items = boosted[:top_k]
        results = []
        for bid, s in top_items:
            row = books_df.loc[books_df['book_id'] == bid].iloc[0]
            results.append({'book_id': int(bid), 'title': row['title'], 'author': row['author'], 'genre': row['genre'], 'score': float(np.round(s, 3))})
        return results

    recs = {int(uid): recommend_for_user(int(uid), top_k=5) for uid in users_df['user_id']}

    popular_books = history_df.groupby('book_id').size().sort_values(ascending=False).head(5).reset_index().merge(books_df[['book_id', 'title']], on='book_id')
    active_users = history_df.groupby('user_id').size().sort_values(ascending=False).head(5).reset_index().merge(users_df[['user_id', 'name']], on='user_id')

    pd.DataFrame(sum([[{**r, 'user_id': uid} for r in recs[uid]] for uid in recs], [])).to_csv('recommendations_sample.csv', index=False)
    popular_books.to_csv('popular_books.csv', index=False)
    active_users.to_csv('active_users.csv', index=False)

    print("✅ Setup complete! Files generated.")

# -----------------------------
# Streamlit Dashboard with Charts
# -----------------------------
def main():
    st.set_page_config(page_title="Library AI Dashboard", layout="wide")
    st.title("📚 Library AI Dashboard")
    st.write("Welcome to the Library AI system. Explore recommendations, user stats, and more.")

    menu = st.sidebar.radio("Navigate", ["Home", "Recommendations", "Popular Books", "User Activity"])

    if not all(os.path.exists(f) for f in ["recommendations_sample.csv", "popular_books.csv", "active_users.csv"]):
        st.info("Setting up data... Please wait.")
        setup_library_data()

    try:
        recommendations = pd.read_csv("recommendations_sample.csv")
        popular_books = pd.read_csv("popular_books.csv")
        active_users = pd.read_csv("active_users.csv")
    except Exception as e:
        st.error(f"Error loading data: {e}")
        return

    if menu == "Home":
        st.subheader("Overview")
        st.write("Use the sidebar to navigate through the dashboard.")

    elif menu == "Recommendations":
        st.subheader("Book Recommendations")
        st.dataframe(recommendations)

    elif menu == "Popular Books":
        st.subheader("Popular Books")
        st.dataframe(popular_books)
        st.write("\n")
        st.subheader("Popular Books Chart")
        chart = alt.Chart(popular_books).mark_bar().encode(
            x=alt.X('title', sort='-y'),
            y='book_id',
            tooltip=['title', 'book_id']
        ).properties(width=600)
        st.altair_chart(chart, use_container_width=True)

    elif menu == "User Activity":
        st.subheader("Active Users")
        st.dataframe(active_users)
        st.write("\n")
        st.subheader("Active Users Chart")
        chart = alt.Chart(active_users).mark_bar().encode(
            x=alt.X('name', sort='-y'),
            y='user_id',
            tooltip=['name', 'user_id']
        ).properties(width=600)
        st.altair_chart(chart, use_container_width=True)

if __name__ == "__main__":
    main()
