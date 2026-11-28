"""Unit tests for the Movie Recommendation service (movies.py).

Run from the project folder with:

    pip install -r requirements-dev.txt
    pytest
"""

from __future__ import annotations

import pytest

import movies


@pytest.fixture(autouse=True)
def isolated_data_file(tmp_path, monkeypatch):
    """Point the ratings store at a fresh temporary file per test."""
    monkeypatch.setattr(movies, "DATA_FILE",
                        str(tmp_path / "ratings.json"))


def test_catalog_loads():
    """The built-in catalog has 24 movies with the expected fields."""
    catalog = movies.load_catalog()
    assert len(catalog) == 24
    for m in catalog:
        assert m["title"] and m["genres"] and m["director"]
        assert 0 < m["rating"] <= 10


def test_search_by_title():
    """Searching by title text finds matching movies."""
    results = movies.search_movies(query="dark knight")
    assert len(results) == 1
    assert results[0]["title"] == "The Dark Knight"


def test_search_by_genre():
    """Genre filtering returns only movies in that genre."""
    results = movies.search_movies(genre="Animation")
    assert results
    assert all("Animation" in m["genres"] for m in results)


def test_search_rejects_bad_genre():
    """An unknown genre is refused."""
    with pytest.raises(movies.MovieError, match="Invalid genre"):
        movies.search_movies(genre="Western")


def test_recommend_by_liked_movie():
    """Liking Inception recommends similar Nolan sci-fi movies."""
    recs = movies.recommend(movie_ids=[3], top_n=5)
    titles = [r["movie"]["title"] for r in recs]
    assert "Inception" not in titles
    assert "Interstellar" in titles or "The Dark Knight" in titles
    assert all(r["score"] > 0 for r in recs)


def test_recommend_by_genre():
    """Genre-only recommendations stay inside that genre."""
    recs = movies.recommend(genres=["Animation"], top_n=5)
    assert recs
    assert all("Animation" in r["movie"]["genres"] for r in recs)


def test_recommend_no_preferences_returns_top_rated():
    """With no preferences, the top-rated movies come first."""
    recs = movies.recommend(top_n=3)
    assert recs[0]["movie"]["title"] == "The Shawshank Redemption"


def test_recommend_rejects_bad_movie_id():
    """An unknown liked movie id is refused."""
    with pytest.raises(movies.MovieError, match="No movie with id 99"):
        movies.recommend(movie_ids=[99])


def test_recommend_rejects_bad_top_n():
    """Zero recommendations is refused."""
    with pytest.raises(movies.MovieError, match="at least 1"):
        movies.recommend(top_n=0)


def test_rate_and_update():
    """Rating stores stars and re-rating updates them."""
    rating = movies.rate_movie(1, 5)
    assert rating["stars"] == 5
    updated = movies.rate_movie(1, 4)
    assert updated["stars"] == 4
    assert len(movies.list_ratings()) == 1


def test_rate_rejects_bad_stars():
    """Stars outside 1–5 are refused."""
    with pytest.raises(movies.MovieError, match="1–5 stars"):
        movies.rate_movie(1, 6)


def test_rate_rejects_unknown_movie():
    """Rating an unknown movie is refused."""
    with pytest.raises(movies.MovieError, match="No movie with id 99"):
        movies.rate_movie(99, 5)


def test_high_ratings_feed_recommendations():
    """A 5-star rating makes similar movies appear in recommendations."""
    movies.rate_movie(3, 5)  # Inception
    recs = movies.recommend(ratings=movies.load_ratings(), top_n=5)
    titles = [r["movie"]["title"] for r in recs]
    assert "Inception" not in titles
    assert "Interstellar" in titles or "The Dark Knight" in titles


def test_delete_rating():
    """Deleting removes the rating."""
    movies.rate_movie(1, 5)
    deleted = movies.delete_rating(1)
    assert deleted["title"] == "The Shawshank Redemption"
    assert movies.list_ratings() == []


def test_delete_missing_rating():
    """Deleting a rating that does not exist is refused."""
    with pytest.raises(movies.MovieError, match="No rating for movie id 1"):
        movies.delete_rating(1)


def test_catalog_stats():
    """Stats count movies, genres and ratings."""
    movies.rate_movie(1, 5)
    stats = movies.catalog_stats()
    assert stats["movies"] == 24
    assert stats["rated"] == 1
    assert stats["avg_user_rating"] == 5.0


def test_corrupt_ratings_file_falls_back_empty():
    """A corrupted ratings.json loads as an empty list."""
    with open(movies.DATA_FILE, "w", encoding="utf-8") as f:
        f.write("broken")
    assert movies.load_ratings() == []
