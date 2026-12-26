## India edition · December 2026
Run bash Run-CineSuggest.command and open http://127.0.0.1:8601. The default web discovery screen now uses two curated collections, Bollywood and Hollywood above 7.0 IMDb. Scores are snapshots via Cinemeta. The ZIP contains local MetaHub poster thumbnails. GitHub installs cache them on first request. Where to watch shows saved JustWatch India listings where available and links for current checks. Service searches are not confirmations. Each collection has separate ratings, watchlists and content recommendations. Model lab shows the historical MovieLens reference. The older MovieLens instructions below apply to the separate original workflow.

# CineSuggest — Personalized Film Discovery

CineSuggest is a working local movie recommendation product for a final-year computer science project. It addresses choice overload: users discover films from a real movie catalog, save a watchlist, rate watched movies, and get explainable recommendations based on both movie content and audience behavior.

## Run on macOS
Use Python 3.11 or 3.12. From the directory containing app.py:
```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python web_server.py
```
Open localhost:8601. In the custom discovery interface, review and accept [GroupLens's dataset terms](https://grouplens.org/datasets/movielens/latest/), and select **Download MovieLens**. This fetches the official latest-small ZIP directly from GroupLens and saves only expected CSVs locally. Alternatively, extract the official archive to data/ml-latest-small. No account, API key, or cloud service is required. Only the small offline test catalog is bundled; it uses synthetic ratings and is not the primary experience.

1. Search for films, choose a title, and save a 1–5 star rating or add it to the watchlist.
2. Clear search to view personalized discoveries. Rate films 4 or 5 stars to train your taste profile.
3. Use My library to manage and export your collection. Ratings/watchlist persist in a local SQLite database, separate by catalog fingerprint.
4. Open Model lab to compare actual machine learning methods and download a reproducible evaluation.

## Architecture and implementation
```
MovieLens CSVs → validated metadata / ratings → sparse model indexes
                                                  ↓
User ratings → SQLite → positive preference → hybrid scorer → MMR diversification
                                                  ↓
                               recommendation cards and ranking explanations
```

- TF-IDF on genres and tags gives a sparse movie representation. A normalized mean profile scores movies via cosine similarity.
- Item-item collaborative filtering represents movies in audience space using positive ratings (>=4). Highly active users are downweighted; support shrinkage penalizes weakly supported movies.
- A Bayesian-adjusted rating and log interaction count establish a popularity prior for cold starts.
- Hybrid ranking uses 45% content, 45% collaborative, 10% popularity when audience signals exist; falls back to content and popularity otherwise. Greedy maximum marginal relevance reduces repetitive recommendations. No dense item-by-item matrix is allocated.
- Already-rated films and favorites are excluded. Search and genre filtering do not rely on an external API. Component scores are ranking signals, not probabilities.
- SQLite is local and single-user. Do not deploy this local profile database to a public server without authentication and profile isolation.

## Actual MovieLens experiment
The official latest-small archive available during development contains 9,742 movies, 610 users, and 100,836 ratings. The checked-in [experiment output](docs/movielens-benchmark.json) records exact dataset hashes, model settings and package versions.

| Method | Hit rate @10 | NDCG @10 | MRR @10 | Recall @10 |
|---|---:|---:|---:|---:|
| Popularity | 32.1% | .0977 | .1763 | .0384 |
| TF-IDF content | 17.9% | .0216 | .0734 | .0078 |
| Collaborative | 42.9% | .0819 | .1353 | .0403 |
| Hybrid | 42.9% | .0918 | .2224 | .0348 |

This is a single global timestamp cutoff (80,669 earlier ratings, 20,167 later ratings). Only 28 users have both prior positive preferences and later unseen positives; together they have 965 relevant targets. Evaluate all their later positive films using only training ratings and genre metadata. Future tags are omitted; diversification is disabled during model comparison. The hybrid has better hit rate and MRR than popularity on this particular split, but not better NDCG or recall than every baseline. This is not a research benchmark or accuracy claim. A larger, stable dataset and multiple independent chronological splits are appropriate next steps.

Reproduce:
```bash
python -m cine_suggest.benchmark --data data/ml-latest-small --k 10 --output results/benchmark.json
python -m unittest discover -s tests -v
```

## Repository structure
- app.py — discovery, watchlist, model lab interface
- cine_suggest/hybrid.py — ranking, collaborative model and global temporal evaluation
- cine_suggest/engine.py — content features and baseline
- cine_suggest/library.py — SQLite persistence
- cine_suggest/dataset.py — safe direct data download
- cine_suggest/benchmark.py — reproducible evaluation CLI
- docs/ — measured results and design report
- tests/ — data validation, ranking, persistence, metrics and Streamlit tests

## Attribution and constraints
MovieLens data are provided by GroupLens Research; see [dataset README and usage terms](https://files.grouplens.org/datasets/movielens/ml-latest-small-README.html). The full MovieLens dataset is downloaded from its provider, not redistributed here. Cite Harper and Konstan, *The MovieLens Datasets: History and Context*, ACM TiiS 5(4), 2015, DOI: 10.1145/2827872. MovieLens latest-small is recommended for development and education, not research results. No scraping of movie posters, proprietary APIs or fictitious ratings is used for the full catalog.

## Custom product interface (recommended)
Launch the responsive FastAPI web application instead of the legacy Streamlit interface:
```bash
python -m pip install -r requirements.txt
python web_server.py
```
Open **http://127.0.0.1:8601**. The web client includes a cinematic discovery view, movie detail and rating dialog, persistent library, genre/search filters and ranking evaluation. Real MovieLens data are acquired via the first-run setup button. API schema is available at /docs. The local server binds only to loopback; it is not a multi-user hosted service. The older Streamlit entrypoint is retained for compatibility.

Cinema hero photograph: [free image on Unsplash](https://unsplash.com/es/fotos/un-teatro-vacio-con-asientos-rojos-y-una-pantalla-de-proyeccion-kRyJPPsLgbU), used under the [Unsplash License](https://unsplash.com/license). Film cards are catalog artwork, not original movie posters.

### Film discovery update
Search by title, sci-fi, science fiction, horror movies or thrillers. Results sort by mean stars then vote count, with unrated entries last. Select Most ratings first to prioritize volume. MovieLens highlights use historical data with a 20-vote minimum for highest rated and thriller picks. The default local catalog ends in 2018. Online search for missing titles is opt-in and opens IMDb outside the library.

Cinemeta Top supplies the hourly cached discovery list. MetaHub serves posters by IMDb ID. These external services require connectivity and can be unavailable. Film details fall back to text. Weekly views count film detail opens in this browser, and weekly ratings count rating submissions here. These local events are stored in browser localStorage. They do not measure streaming plays or worldwide activity.
