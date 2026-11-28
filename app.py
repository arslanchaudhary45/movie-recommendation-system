#!/usr/bin/env python3
"""Movie Recommendation System — web UI (Flask).

Thin routes only: each handler parses and validates its HTTP input,
calls one service function from :mod:`movies`, then renders a page or
redirects. All rules (search, similarity, ratings) live in
``movies.py``; nothing about movies is decided here.

Run it with:

    pip install -r requirements.txt
    python app.py

Then open http://127.0.0.1:5000 in your browser.
The command-line app still works: python3 movies.py --help
"""

from __future__ import annotations

import os
import sys

from flask import Flask, flash, redirect, render_template, request, url_for

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import movies

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-key")

APP_NAME = "Movie Recommendation System"
APP_TAGLINE = "Recommendations based on your preferences and ratings"


@app.context_processor
def inject_globals() -> dict:
    """Make the app name and tagline available to every template."""
    return {"app_name": APP_NAME, "app_tagline": APP_TAGLINE}


@app.route("/")
def index() -> str:
    """Dashboard: stats, recommendation form, catalog, ratings."""
    try:
        catalog = movies.search_movies(
            request.args.get("query", ""),
            request.args.get("genre", ""))
        stats = movies.catalog_stats()
    except movies.MovieError as exc:
        flash(str(exc), "error")
        catalog, stats = [], {"movies": 0, "genres": 0, "rated": 0,
                              "avg_user_rating": 0.0}
    ratings = movies.list_ratings()
    rated_ids = {r["movie_id"] for r in ratings}
    return render_template("index.html", catalog=catalog, stats=stats,
                           ratings=ratings, rated_ids=rated_ids,
                           recs=None, genres=movies.GENRES,
                           query=request.args.get("query", ""),
                           genre=request.args.get("genre", ""))


@app.route("/recommend", methods=["POST"])
def recommend() -> str:
    """Generate recommendations from liked movies / genres."""
    try:
        liked = [int(x) for x in request.form.getlist("liked")]
        genres = request.form.getlist("genre")
        min_rating = float(request.form.get("min_rating", "0") or 0)
        recs = movies.recommend(liked, genres, min_rating, 5,
                                movies.load_ratings())
    except (movies.MovieError, ValueError) as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    catalog = movies.search_movies()
    stats = movies.catalog_stats()
    ratings = movies.list_ratings()
    rated_ids = {r["movie_id"] for r in ratings}
    return render_template("index.html", catalog=catalog, stats=stats,
                           ratings=ratings, rated_ids=rated_ids,
                           recs=recs, genres=movies.GENRES,
                           query="", genre="")


@app.route("/rate/<int:movie_id>", methods=["POST"])
def rate(movie_id: int) -> str:
    """Rate a movie 1–5 stars, then go back."""
    try:
        stars = int(request.form.get("stars", ""))
        rating = movies.rate_movie(movie_id, stars)
    except (movies.MovieError, ValueError) as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    flash(f"Rated {rating['title']!r}: {rating['stars']}/5 stars.",
          "success")
    return redirect(url_for("index"))


@app.route("/unrate/<int:movie_id>", methods=["POST"])
def unrate(movie_id: int) -> str:
    """Delete a rating, then go back."""
    try:
        rating = movies.delete_rating(movie_id)
    except movies.MovieError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    flash(f"Removed rating for {rating['title']!r}.", "success")
    return redirect(url_for("index"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port)
