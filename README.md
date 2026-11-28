# Movie Recommendation System

Recommend movies based on user preferences and ratings. A built-in
catalog of 24 movies (title, year, genres, director, cast, rating)
powers content-based recommendations: genre overlap, same director,
shared cast and nearby release years, blended with the catalog
rating. Rate movies 1–5 stars — 4–5 star ratings automatically count
as "liked" for future recommendations. Standard library only.

## Web app

```bash
cd movie-recommendation-system
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 in your browser. The web app covers
everything the CLI does: search and filter the catalog, rate movies,
get recommendations and remove ratings. Set the `PORT` environment
variable to run on a different port.

## Setup

```bash
cd movie-recommendation-system
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Requirements

- Python 3.12+
- Flask (for the web app only; see `requirements.txt`)

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests in `tests/` cover the service layer in `movies.py`:
catalog loading, search, genre filtering, recommendations by liked
movie / genre / top-rated, rating create/update/delete, validation
errors and corrupted data files.

## Architecture

- `movies.py` — the service layer: catalog access, content
  similarity, recommendations and rating storage (typed functions,
  `MovieError` on bad input). The `cmd_*` functions at the bottom
  are thin command-line wrappers around it.
- `app.py` — the Flask web UI: thin routes that validate HTTP input
  and call the service. No recommendation rules live in the routes.
- `templates/` + `static/` — the web pages and the shared design
  system (same layout, colors and components as the other projects).
- `data/movies.json` — the built-in catalog (24 movies).
- `ratings.json` — the data file (created on first use).

## Command line

```bash
cd movie-recommendation-system
python3 movies.py --help
```

## Commands

### Browse the catalog

```bash
python3 movies.py list
python3 movies.py list --query Nolan
python3 movies.py list --genre Animation
```

### Get recommendations

```bash
python3 movies.py recommend --liked 3
python3 movies.py recommend --genre Animation --genre Comedy
python3 movies.py recommend --liked 2,3 --min-rating 8.0 --top 5
```

### Rate movies

```bash
python3 movies.py rate 3 5
python3 movies.py ratings
python3 movies.py unrate 3
```

## Data

User ratings are saved in `ratings.json` in this folder. The movie
catalog is `data/movies.json` — edit it to add your own movies
(each needs `id`, `title`, `year`, `genres`, `director`, `cast`
and `rating`).
