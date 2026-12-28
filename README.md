# CineSuggest
### NLP-powered movie discovery and hybrid recommendation engine

[![CI](https://github.com/Abhijeet0777/Cine-Suggest-ML-Based-Movie-Recommendation-Engine/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Abhijeet0777/Cine-Suggest-ML-Based-Movie-Recommendation-Engine/actions/workflows/ci.yml)
[![Python 3.11–3.12](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-local%20REST%20API-009688?logo=fastapi)](https://fastapi.tiangolo.com/)

**B.Tech Computer Science portfolio project · Abhijeet Kumar Jha**

CineSuggest helps users find films, explore similar titles and build a personal watchlist. It combines a cinematic web interface with an NLP-based content recommender, a persistent local profile, online metadata search and a reproducible MovieLens ranking experiment.

## Features

| Capability | Implementation |
| --- | --- |
| Film discovery | Curated Bollywood and Hollywood (IMDb above 7.0) collections |
| Genre search | Normalized text and genre-intent matching, sorted by descending IMDb score |
| Worldwide title search | Cinemeta lookup outside the curated collection, with cached IDs and metadata |
| Visual browsing | Poster thumbnails fetched by IMDb ID, text fallback when unavailable |
| Where to watch | India listing snapshots, JustWatch and streaming-service search links |
| Personal recommendations | TF-IDF content similarity from highly rated films; explainable related titles |
| Personal library | SQLite watchlist and ratings, CSV export |
| Model lab | Popularity, content, collaborative and hybrid ranking comparison on MovieLens |

## Quick start

Install Python 3.11 or 3.12 and Git. On macOS, if needed: `brew install python@3.12`.

```bash
git clone https://github.com/Abhijeet0777/Cine-Suggest-ML-Based-Movie-Recommendation-Engine.git
cd Cine-Suggest-ML-Based-Movie-Recommendation-Engine
bash Run-CineSuggest.command
```

Open **[http://127.0.0.1:8601](http://127.0.0.1:8601)**. The launcher creates a virtual environment and installs dependencies. The featured catalog works offline; worldwide search, uncached posters and provider links require internet access. No API key is required. Stop with Ctrl+C.

Manual setup on macOS/Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python web_server.py
```

### Try the application

1. Select Bollywood or Hollywood and search **horror movies**, **sci-fi** or **best thrillers**. Genre matches are ordered by IMDb rating.
2. Search **Kalki 2898 AD** or another title. The worldwide section queries Cinemeta, including titles outside the selected collection when available upstream.
3. Open **View film** to see related titles, posters and India streaming lookup links. Save a film or give it a rating.
4. Open **My library** to review or export the local profile. Open **Model lab** to see the measured experiment.

## System architecture

```mermaid
flowchart LR
    U["Film discovery UI"] --> A["FastAPI"]
    A --> Q["Query normalization and genre intent"]
    Q --> C["Curated film catalog"]
    Q --> W["Worldwide Cinemeta title search"]
    C --> R["IMDb rating order"]
    W --> D[("SQLite metadata cache")]
    A --> P[("SQLite user profile")]
    C --> M["TF-IDF / cosine similarity"]
    P --> M
    R --> U
    M --> U
    A --> I["Poster proxy / cache"]
    L["MovieLens ratings"] --> H["Hybrid ranking and temporal evaluation"]
    H --> B["Model lab"]
```

### How the recommendation works

- **Text normalization:** case folding, accent removal, token cleanup and genre aliases turn phrases such as “best sci-fi movies” into a Sci-Fi category.
- **Search ranking:** genre queries filter the catalog and sort by IMDb score. Title queries use normalized matching and an external title lookup for additional results. Search ranking is distinct from personalized recommendation.
- **Content-based NLP:** scikit-learn builds TF-IDF vectors from film genres and tags. Cosine similarity measures relatedness in this sparse feature space.
- **Collaborative filtering:** in the MovieLens experiment, sparse positive-feedback audience vectors capture shared tastes. Shrinkage reduces the influence of poorly supported similarities.
- **Hybrid recommendation:** where rating history is available, combine content (45%), collaborative (45%) and popularity (10%). Fall back to available signals and use maximum marginal relevance for diversity in normal recommendations.
- **Cold start:** users without ratings browse the highest-scoring curated films; the MovieLens model uses a Bayesian popularity prior. Curated collections have no collaborative audience matrix.

See [the engineering report](docs/PROJECT_REPORT.md) for fuller explanations, data flow, evaluation and interview topics.

## Measured model evaluation

MovieLens latest-small: 9,742 movies, 610 users and 100,836 ratings in the archived experiment. A global chronological split gives 80,669 training ratings and 20,167 test ratings. Evaluation includes 28 eligible returning users and 965 relevant unseen positive targets.

| Model | Hit rate @10 | Recall @10 | NDCG @10 | MRR @10 |
| --- | ---: | ---: | ---: | ---: |
| Popularity | 32.1% | 0.0384 | 0.0977 | 0.1763 |
| TF-IDF content | 17.9% | 0.0078 | 0.0216 | 0.0734 |
| Collaborative | 42.9% | **0.0403** | 0.0819 | 0.1353 |
| Hybrid | **42.9%** | 0.0348 | 0.0918 | **0.2224** |

The hybrid improves hit rate and MRR relative to popularity on this split. The sample is small, and popularity has the highest NDCG. These are ranking metrics, not prediction accuracy. The featured IMDb collections and worldwide lookup were not evaluated by this experiment.

[Full experiment record, hashes and package versions](docs/movielens-benchmark.json). To reproduce, obtain the official MovieLens latest-small archive under its terms and extract to `data/ml-latest-small`:

```bash
python -m cine_suggest.benchmark --data data/ml-latest-small --k 10 --output results/benchmark.json
```

## Repository map

| Path | Role |
| --- | --- |
| `web/` | Responsive HTML, CSS and JavaScript interface |
| `web_server.py` | REST API, catalog, worldwide search and poster cache |
| `cine_suggest/discovery.py` | Query normalization, genre intent and search |
| `cine_suggest/engine.py` | TF-IDF and cosine similarity |
| `cine_suggest/hybrid.py` | Ranking and chronological evaluation |
| `cine_suggest/library.py` | Persistent SQLite profile |
| `data/films.json` | Featured catalog and metadata snapshots |
| `docs/` | Engineering report and measured experiment |
| `tests/` | Unit and API regression tests |

### Development

Interactive API documentation is at [http://127.0.0.1:8601/docs](http://127.0.0.1:8601/docs) when running. Core routes include `GET /api/movies`, `GET /api/world`, `GET /api/movies/{id}`, `POST /api/movies/{id}`, and `GET /api/library.csv`.

```bash
python -m unittest discover -s tests -v
python -m compileall -q cine_suggest app.py web_server.py
node --check web/app.js
```

The tests use a small bundled synthetic ratings fixture and mock online dependencies. GitHub Actions runs automated tests. The original Streamlit interface (`python -m streamlit run app.py`) also remains available for MovieLens exploration.

## Data sources and limitations

- [GroupLens MovieLens](https://grouplens.org/datasets/movielens/) provides historical ratings. See its [usage terms](https://files.grouplens.org/datasets/movielens/ml-latest-small-README.html). Full MovieLens data are not committed.
- IMDb score snapshots are sourced via [Cinemeta](https://github.com/Stremio/stremio-cinemeta). The current Top feed is a popularity listing, not verified streaming viewership. Scores can change. Online title search depends on upstream coverage and availability.
- Poster thumbnails are loaded via MetaHub and cached locally. Movie artwork belongs to its respective rights holders; thumbnails and cache are excluded from the repository. The cinema hero photograph is from [Unsplash](https://unsplash.com/es/fotos/un-teatro-vacio-con-asientos-rojos-y-una-pantalla-de-proyeccion-kRyJPPsLgbU).
- Where-to-watch snapshots use [JustWatch India](https://www.justwatch.com/in); service search links help users check current offers, not confirm availability. Weekly highlights count only activity on the local browser.
- The app binds to localhost and stores a single-user profile. Production hosting requires authentication, per-user isolation, rate limiting and a review of third-party metadata terms.

**References:** Harper & Konstan, *The MovieLens Datasets: History and Context*, ACM TiiS (2015), [DOI](https://doi.org/10.1145/2827872).
