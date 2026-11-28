#!/usr/bin/env python3
"""Movie Recommendation System — recommend movies based on user
preferences and ratings.

Architecture
------------
This module is the **service layer**: pure functions that own the
data and the rules (content-based recommendations over a built-in
catalog: genre overlap, shared directors/actors, year proximity
and community ratings). They raise :class:`MovieError` on bad input
instead of printing or exiting, so the command-line app and the
Flask web app (``app.py``) can both use them.

The ``cmd_*`` functions at the bottom are thin command-line wrappers.
``app.py`` does the same for HTTP requests.

The catalog lives in ``data/movies.json``; user ratings are stored
in ``ratings.json`` next to this file. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CATALOG_FILE = os.path.join(BASE_DIR, "data", "movies.json")
DATA_FILE = os.path.join(BASE_DIR, "ratings.json")

GENRES = ("Action", "Adventure", "Animation", "Comedy", "Crime", "Drama",
          "Fantasy", "Horror", "Romance", "Sci-Fi", "Thriller")


class MovieError(ValueError):
    """Raised when a movie operation is invalid (bad input, missing id)."""


# ---------------------------------------------------------------------------
# Catalog
# ---------------------------------------------------------------------------

def load_catalog() -> list[dict]:
    """Load the built-in movie catalog from ``data/movies.json``.

    Raises :class:`MovieError` when the catalog file is missing or
    corrupted — the app cannot work without it.
    """
    try:
        with open(CATALOG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        raise MovieError(f"Movie catalog is unavailable: {exc}")
    if not isinstance(data, list) or not data:
        raise MovieError("Movie catalog is empty.")
    return data


def find_movie(catalog: list[dict], movie_id: int) -> dict | None:
    """Return the movie with ``movie_id``, or ``None``."""
    for movie in catalog:
        if movie["id"] == movie_id:
            return movie
    return None


def search_movies(query: str = "", genre: str = "") -> list[dict]:
    """Search the catalog by title text and/or genre.

    Raises :class:`MovieError` on an unknown genre.
    """
    if genre and genre not in GENRES:
        raise MovieError(f"Invalid genre {genre!r}: expected one of "
                         f"{', '.join(GENRES)}.")
    query = (query or "").strip().lower()
    results = load_catalog()
    if genre:
        results = [m for m in results if genre in m["genres"]]
    if query:
        results = [m for m in results
                   if query in m["title"].lower()
                   or query in m["director"].lower()
                   or any(query in a.lower() for a in m["cast"])]
    return sorted(results, key=lambda m: m["rating"], reverse=True)


# ---------------------------------------------------------------------------
# Persistence (user ratings)
# ---------------------------------------------------------------------------

def load_ratings() -> list[dict]:
    """Load user ratings; empty list when missing or corrupted."""
    if not os.path.exists(DATA_FILE):
        return []
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        print(f"Warning: {DATA_FILE} is corrupted; starting with an "
              "empty list.", file=sys.stderr)
        return []
    return data if isinstance(data, list) else []


def save_ratings(items: list[dict]) -> None:
    """Persist ``items`` to :data:`DATA_FILE` as indented JSON."""
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2, ensure_ascii=False)


def rate_movie(movie_id: int, stars: int) -> dict:
    """Rate a movie 1–5 stars (updates an existing rating).

    Returns the stored rating. Raises :class:`MovieError` on an
    unknown movie or stars outside 1–5.
    """
    if stars < 1 or stars > 5:
        raise MovieError(f"Rating must be 1–5 stars, got {stars}.")
    catalog = load_catalog()
    movie = find_movie(catalog, movie_id)
    if movie is None:
        raise MovieError(f"No movie with id {movie_id}.")
    ratings = load_ratings()
    for rating in ratings:
        if rating["movie_id"] == movie_id:
            rating["stars"] = stars
            rating["created"] = date.today().isoformat()
            save_ratings(ratings)
            return rating
    rating = {"movie_id": movie_id, "title": movie["title"],
              "stars": stars, "created": date.today().isoformat()}
    ratings.append(rating)
    save_ratings(ratings)
    return rating


def list_ratings() -> list[dict]:
    """Return all user ratings, newest first."""
    return sorted(load_ratings(), key=lambda r: r["created"],
                  reverse=True)


def delete_rating(movie_id: int) -> dict:
    """Delete a rating and return it; raises when missing."""
    ratings = load_ratings()
    for rating in ratings:
        if rating["movie_id"] == movie_id:
            ratings.remove(rating)
            save_ratings(ratings)
            return rating
    raise MovieError(f"No rating for movie id {movie_id}.")


# ---------------------------------------------------------------------------
# Pure recommendations (no I/O)
# ---------------------------------------------------------------------------

def _similarity(a: dict, b: dict) -> float:
    """Content similarity between two movies (0–1).

    Genre overlap counts most, then shared director, shared cast
    members and a small bonus for nearby release years.
    """
    shared_genres = len(set(a["genres"]) & set(b["genres"]))
    genre_score = shared_genres / max(len(a["genres"]), len(b["genres"]), 1)
    score = 0.6 * genre_score
    if a["director"] == b["director"]:
        score += 0.2
    shared_cast = len(set(a["cast"]) & set(b["cast"]))
    score += 0.1 * min(shared_cast, 2)
    if abs(a["year"] - b["year"]) <= 5:
        score += 0.1
    return round(min(1.0, score), 3)


def recommend(movie_ids: list[int] | None = None,
              genres: list[str] | None = None,
              min_rating: float = 0.0, top_n: int = 5,
              ratings: list[dict] | None = None) -> list[dict]:
    """Recommend movies and return ``[{"movie", "score", "reasons"}]``.

    Recommendations are driven by (in order): movies the user liked
    (``movie_ids`` or 4–5 star ratings), preferred ``genres``, and
    the catalog's own ratings. Already-liked/rated movies are never
    recommended. Raises :class:`MovieError` on unknown ids, unknown
    genres, a bad ``min_rating`` or a bad ``top_n``.
    """
    if top_n < 1:
        raise MovieError("Number of recommendations must be at least 1.")
    if min_rating < 0 or min_rating > 10:
        raise MovieError("Minimum rating must be between 0 and 10.")
    for genre in genres or []:
        if genre not in GENRES:
            raise MovieError(f"Invalid genre {genre!r}.")
    catalog = load_catalog()
    liked_ids = set(movie_ids or [])
    if ratings:
        liked_ids |= {r["movie_id"] for r in ratings if r["stars"] >= 4}
    liked = [m for m in catalog if m["id"] in liked_ids]
    for movie_id in liked_ids:
        if find_movie(catalog, movie_id) is None:
            raise MovieError(f"No movie with id {movie_id}.")
    rated_ids = {r["movie_id"] for r in (ratings or [])}
    candidates = [m for m in catalog
                  if m["id"] not in liked_ids and m["id"] not in rated_ids
                  and m["rating"] >= min_rating]
    scored: list[dict] = []
    for movie in candidates:
        reasons: list[str] = []
        score = 0.0
        if liked:
            sims = sorted((_similarity(movie, liked_movie)
                           for liked_movie in liked), reverse=True)
            score += 0.7 * sims[0]
            best = max(liked, key=lambda lm: _similarity(movie, lm))
            reasons.append(f"Similar to {best['title']}")
        if genres:
            overlap = set(movie["genres"]) & set(genres)
            if overlap:
                score += 0.3 * (len(overlap) / len(genres))
                reasons.append("Matches genre: " + ", ".join(sorted(overlap)))
            else:
                continue  # genre filter applies when genres are chosen
        elif not liked:
            score = movie["rating"] / 10.0
            reasons.append("Highly rated")
        score += 0.1 * (movie["rating"] / 10.0)
        if not reasons:
            reasons.append("Highly rated")
        scored.append({"movie": movie, "score": round(min(1.0, score), 3),
                       "reasons": reasons})
    scored.sort(key=lambda item: (item["score"], item["movie"]["rating"]),
                reverse=True)
    return scored[:top_n]


def catalog_stats(ratings: list[dict] | None = None) -> dict[str, int | float]:
    """Return ``{"movies", "genres", "rated", "avg_user_rating"}``."""
    catalog = load_catalog()
    ratings = ratings if ratings is not None else load_ratings()
    stats: dict[str, int | float] = {
        "movies": len(catalog),
        "genres": len({g for m in catalog for g in m["genres"]}),
        "rated": len(ratings),
        "avg_user_rating": 0.0,
    }
    if ratings:
        stats["avg_user_rating"] = round(
            sum(r["stars"] for r in ratings) / len(ratings), 1)
    return stats


# ---------------------------------------------------------------------------
# Command-line wrappers
# ---------------------------------------------------------------------------

def cmd_list(args: argparse.Namespace) -> int:
    """List/search the catalog from the CLI."""
    try:
        movies = search_movies(args.query, args.genre)
    except MovieError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if not movies:
        print("No movies match.")
        return 0
    for m in movies:
        print(f"[{m['id']}] {m['title']} ({m['year']}) — "
              f"{', '.join(m['genres'])} — ★ {m['rating']}")
    return 0


def cmd_recommend(args: argparse.Namespace) -> int:
    """Recommend movies from the CLI."""
    try:
        liked = [int(x) for x in args.liked.split(",")] if args.liked else []
        genres = args.genre or []
        recs = recommend(liked, genres, args.min_rating, args.top,
                         load_ratings())
    except (MovieError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if not recs:
        print("No recommendations found — try different preferences.")
        return 0
    for i, rec in enumerate(recs, 1):
        m = rec["movie"]
        print(f"{i}. {m['title']} ({m['year']}) — ★ {m['rating']} "
              f"(score {rec['score']})")
        print(f"   {', '.join(m['genres'])} — {'; '.join(rec['reasons'])}")
    return 0


def cmd_rate(args: argparse.Namespace) -> int:
    """Rate a movie from the CLI."""
    try:
        rating = rate_movie(args.id, args.stars)
    except MovieError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Rated {rating['title']!r}: {rating['stars']}/5 stars.")
    return 0


def cmd_ratings(args: argparse.Namespace) -> int:
    """List user ratings from the CLI."""
    ratings = list_ratings()
    if not ratings:
        print("No ratings yet.")
        return 0
    for r in ratings:
        print(f"{r['title']}: {r['stars']}/5 ({r['created']})")
    return 0


def cmd_unrate(args: argparse.Namespace) -> int:
    """Delete a rating from the CLI."""
    try:
        rating = delete_rating(args.id)
    except MovieError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Removed rating for {rating['title']!r}.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="movies.py",
        description="Movie Recommendation System — content-based "
                    "recommendations over a built-in catalog.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List/search the catalog.")
    p_list.add_argument("--query", default="",
                        help="Search titles, directors and cast.")
    p_list.add_argument("--genre", default="", help="Filter by genre.")
    p_list.set_defaults(func=cmd_list)

    p_rec = sub.add_parser("recommend", help="Get recommendations.")
    p_rec.add_argument("--liked", default="",
                       help="Comma-separated movie ids you liked.")
    p_rec.add_argument("--genre", action="append", default=[],
                       help="Preferred genre (repeatable).")
    p_rec.add_argument("--min-rating", type=float, default=0.0,
                       help="Minimum catalog rating (default: 0).")
    p_rec.add_argument("--top", type=int, default=5,
                       help="Recommendations to show (default: 5).")
    p_rec.set_defaults(func=cmd_recommend)

    p_rate = sub.add_parser("rate", help="Rate a movie 1–5 stars.")
    p_rate.add_argument("id", type=int, help="Movie id.")
    p_rate.add_argument("stars", type=int, help="Stars, 1–5.")
    p_rate.set_defaults(func=cmd_rate)

    p_ratings = sub.add_parser("ratings", help="List your ratings.")
    p_ratings.set_defaults(func=cmd_ratings)

    p_unrate = sub.add_parser("unrate", help="Delete a rating.")
    p_unrate.add_argument("id", type=int, help="Movie id.")
    p_unrate.set_defaults(func=cmd_unrate)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point for the command-line app."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
