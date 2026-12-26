# Cine-Suggest — ML-Based Movie Recommendation Engine

Cine-Suggest is a reproducible, content-based movie discovery project rebuilt as a fresh implementation. Select one or more movies and get ranked recommendations based on genres and optional tags. The application has a Streamlit UI, command-line interface, and an offline evaluation tool.

## Features

- MovieLens-compatible CSV ingestion, title search, genre filtering and multi-movie preferences.
- Sparse TF-IDF vectors for genres and tags, with separate weights and L2 normalization. Cosine similarity ranks candidate movies using the average favorite-film profile.
- Matching genres and overlapping tags explain why recommendations appear. Selected and previously seen movies are excluded.
- Input validation, missing-feature handling, stable movie ID lookup, reproducible evaluation, unit tests and a GitHub Actions workflow.

## Quick start on macOS, Linux or Windows

Use Python 3.11 or 3.12. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the localhost URL printed by Streamlit (normally port 8501). The default catalog works offline with 48 manually curated films, so an API key or dataset download is not needed for demonstration.

## Use real MovieLens data

1. Download and extract [MovieLens latest-small](https://grouplens.org/datasets/movielens/latest/) into `data/ml-latest-small/`. Read its [README and usage terms](https://files.grouplens.org/datasets/movielens/ml-latest-small-README.html). The full dataset is not included.
2. In the UI, choose **Upload MovieLens CSVs** and upload `movies.csv` and optionally `tags.csv`. The required columns are `movieId,title,genres` and `movieId,tag`, respectively.
3. Select favorite titles and optionally filter the resulting recommendations by genre. The similarity score is not an accuracy percentage or predicted rating.

Command-line examples:

```bash
python -m cine_suggest --search Arrival
python -m cine_suggest --favorite 1 --favorite 2 --genre Sci-Fi --k 5
python -m cine_suggest --movies data/ml-latest-small/movies.csv --tags data/ml-latest-small/tags.csv --search Matrix
```

The first two commands use the demo catalog's local IDs. Use the search command to find IDs in any uploaded catalog; IDs differ between datasets.

## Offline evaluation

```bash
python -m cine_suggest.evaluate \
  --movies data/ml-latest-small/movies.csv \
  --ratings data/ml-latest-small/ratings.csv \
  --k 10 --output results/movielens.json
```

For each eligible user, the last positive rating is held out, and strictly earlier events form the preference profile. Earlier seen movies are excluded. Evaluation compares content ranking with a popularity baseline based on training-side positive ratings. The report includes hit rate, precision, MRR, NDCG, coverage, evaluated-user count and data-file hashes. Tags are omitted from evaluation to reduce future-tag leakage. This is per-user temporal holdout, **not** a global time split or a standardized benchmark.

Run a tiny synthetic-data smoke check instead:

```bash
python -m cine_suggest.evaluate --movies data/demo/movies.csv --ratings data/demo/ratings.csv --k 5
python -m unittest discover -s tests -v
```

The synthetic data is only for checking the evaluation code; it does not establish real-world recommendation quality.

## Structure

```
cine_suggest/        catalog, recommendation engine, CLI and evaluation
data/demo/           illustrative film metadata and synthetic rating sequences
tests/              regression tests and optional Streamlit smoke test
app.py              interactive Streamlit experience
.github/workflows/   automated test workflow
```

## Model explanation and limitations

Let a film vector x combine its TF-IDF genre vector and tag vector. Each block has a fixed relative weight (70% genres, 30% tags); the combined row is normalized. The user's vector is the normalized mean of favorite-film rows. The score of a candidate film is the cosine of that profile and the candidate row. Only movies with positive similarity are returned. Rows without either feature yield no unsupported recommendations.

The sparse design avoids an N × N similarity matrix. The system is content-based, not a deep-learning or collaborative-filtering model; it does not infer genuine user preferences beyond selections, and may over-recommend similar genres. It does not fetch movie posters or collect browsing history.

## Attribution

The MovieLens import format is supported for educational experimentation. See GroupLens's official data terms and cite F. Maxwell Harper and Joseph A. Konstan, *The MovieLens Datasets: History and Context*, ACM TiiS 5(4), 2015, DOI: 10.1145/2827872, when using its data. See `data/demo/README.md` for demo provenance.

## Interview walkthrough

Be prepared to explain the difference between content-based and collaborative filtering, how TF-IDF downweights frequently occurring tokens, why cosine similarity needs normalized vectors, why recommendations exclude favorites/seen items, how chronological holdout differs from a random split, and why synthetic evaluation cannot be quoted as real-world accuracy.
