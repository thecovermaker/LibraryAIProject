"""Streamlit dashboard. Run with: streamlit run library_ai_dashboard.py"""
import altair as alt
import streamlit as st

import faq_search
import library_data as data
from recommender import recommend


def bar_chart(history, column, label):
    counts = history[column].value_counts().head(5).rename_axis(column).reset_index(name="loans")
    st.altair_chart(
        alt.Chart(counts).mark_bar().encode(
            x=alt.X("loans:Q", title="Number of loans", axis=alt.Axis(tickMinStep=1)),
            y=alt.Y(f"{column}:N", sort="-x", title=label, axis=alt.Axis(labelLimit=300)),
            tooltip=[column, "loans"],
        ),
        width="stretch",
    )


def show(table):
    st.dataframe(table, hide_index=True, width="stretch")


def main():
    st.set_page_config(page_title="Library AI Dashboard", page_icon="📚", layout="wide")
    st.title("📚 Library AI Dashboard")

    data.init_db()
    users, books, history = data.get_users(), data.get_books(), data.get_history()
    names = dict(zip(users["user_id"], users["name"]))
    on_loan = history[history["return_date"].isna()]

    page = st.sidebar.radio(
        "Navigate",
        ["Home", "Ask the Library", "Catalogue", "Recommendations", "Borrow & Return", "Statistics"],
    )
    st.sidebar.caption("Demo with sample data. There is no login.")
    if "notice" in st.session_state:
        st.success(st.session_state.pop("notice"))

    if page == "Home":
        for column, (label, value) in zip(st.columns(3), [
            ("Books", len(books)), ("Members", len(users)), ("On loan now", len(on_loan)),
        ]):
            column.metric(label, value)

    elif page == "Ask the Library":
        faqs = faq_search.load_faqs()
        query = st.text_input("Your question", placeholder="What are the library opening hours?")
        if query:
            match = faq_search.search(query, faqs)
            if match:
                st.markdown(f"**{match['question']}**")
                st.write(match["answer"])
            else:
                st.info("I don't have an answer to that yet. Please ask at the circulation desk.")
        with st.expander("All questions"):
            for faq in faqs:
                st.markdown(f"**{faq['question']}**  \n{faq['answer']}")

    elif page == "Catalogue":
        term = st.text_input("Search by title, author or genre").strip()
        found = books
        if term:
            text = books["title"] + " " + books["author"] + " " + books["genre"]
            found = books[text.str.contains(term, case=False, regex=False)]
        show(found[["title", "author", "genre", "available"]])

    elif page == "Recommendations":
        user_id = st.selectbox("Member", list(names), format_func=names.get)
        show(recommend(user_id, users, books, history))

    elif page == "Borrow & Return":
        st.subheader("Borrow")
        free = books[books["available"]]
        titles = dict(zip(free["book_id"], free["title"]))
        user_id = st.selectbox("Member", list(names), format_func=names.get)
        book_id = st.selectbox("Book", list(titles), format_func=titles.get)
        if st.button("Borrow", disabled=not titles):
            ok = data.borrow_book(user_id, book_id)
            st.session_state.notice = "Loan recorded." if ok else "That book is already out."
            st.rerun()

        st.subheader("Return")
        loans = {row.history_id: f"{row.title} ({row.name}, since {row.borrow_date})"
                 for row in on_loan.itertuples()}
        history_id = st.selectbox("Loan", list(loans), format_func=loans.get)
        if st.button("Return", disabled=not loans):
            data.return_book(history_id)
            st.session_state.notice = "Book returned."
            st.rerun()

    elif page == "Statistics":
        st.subheader("Most borrowed books")
        bar_chart(history, "title", "Book")
        st.subheader("Most active members")
        bar_chart(history, "name", "Member")
        st.subheader("Loan history")
        show(history[["title", "name", "borrow_date", "return_date"]])


if __name__ == "__main__":
    main()
