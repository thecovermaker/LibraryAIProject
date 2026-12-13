"""Book recommendations: similar readers, favourite genres and popularity."""
import numpy as np
import pandas as pd

GENRE_WEIGHT = 0.5
POPULARITY_WEIGHT = 0.1


def recommend(user_id, users, books, history, top_k=5):
    """Rank available books the user has not borrowed yet, with a reason for each."""
    loans = pd.crosstab(history["user_id"], history["book_id"]).clip(upper=1)
    # Include every book and user, so never-borrowed titles can still be suggested.
    loans = loans.reindex(index=users["user_id"], columns=books["book_id"], fill_value=0)
    if user_id not in loans.index:
        return pd.DataFrame(columns=["title", "author", "genre", "score", "why"])

    matrix = loans.to_numpy(dtype=float)
    lengths = np.linalg.norm(matrix, axis=1, keepdims=True)
    unit = matrix / np.where(lengths == 0, 1, lengths)
    me = loans.index.get_loc(user_id)
    similarity = unit @ unit[me]           # cosine similarity to every user
    similarity[me] = 0

    total = similarity.sum()
    from_peers = similarity @ matrix / total if total else np.zeros(matrix.shape[1])
    popularity = matrix.sum(axis=0) / max(len(matrix), 1)

    preferences = users.loc[users["user_id"] == user_id, "preferences"].iloc[0] or ""
    liked = {genre.strip() for genre in preferences.split(",")}

    result = books.copy()                  # same order as the matrix columns
    in_genre = result["genre"].isin(liked).to_numpy()
    result["score"] = (
        from_peers + GENRE_WEIGHT * in_genre + POPULARITY_WEIGHT * popularity
    ).round(3)
    result["why"] = [
        ", ".join(
            reason
            for reason, applies in [
                ("similar readers borrowed it", peer > 0),
                (f"you like {genre}", fav),
            ]
            if applies
        )
        or ("popular in the library" if pop > 0 else "something new to try")
        for peer, fav, genre, pop in zip(from_peers, in_genre, result["genre"], popularity)
    ]

    unread = (matrix[me] == 0) & result["available"].to_numpy()
    top = result[unread].sort_values(["score", "title"], ascending=[False, True])
    return top.head(top_k)[["title", "author", "genre", "score", "why"]]
