"""Sparse TF-IDF movie profiles and cosine-ranking over a user's selected films."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Iterable, IO

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize


Source = str | Path | IO[bytes] | IO[str]
GENRE_WEIGHT = 0.7


def _read_csv(source: Source, required: set[str]) -> pd.DataFrame:
    try:
        frame = pd.read_csv(source, encoding="utf-8-sig", dtype={"movieId": "string", "userId": "string"})
    except (OSError, UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise ValueError(f"Cannot read CSV: {exc}") from exc
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"CSV missing columns: {', '.join(sorted(missing))}")
    return frame


def _ids(series: pd.Series, label: str) -> pd.Series:
    if series.isna().any():
        raise ValueError(f"{label} contains a missing ID")
    values = series.astype(str).str.strip()
    if (values == "").any():
        raise ValueError(f"{label} contains a blank ID")
    return values


def split_genres(value: str) -> tuple[str, ...]:
    return tuple(sorted({part.strip() for part in str(value).split("|")
                         if part.strip() and part.strip().casefold() != "(no genres listed)"},
                        key=str.casefold))


def load_catalog(movies: Source, tags: Source | None = None) -> pd.DataFrame:
    """Load MovieLens-compatible CSV files. IDs are strings, not row positions."""
    frame = _read_csv(movies, {"movieId", "title", "genres"}).copy()
    if frame.empty:
        raise ValueError("Movie catalog is empty")
    frame["movieId"] = _ids(frame["movieId"], "Movie catalog")
    if frame["movieId"].duplicated().any():
        raise ValueError("Movie catalog contains duplicate movieId values")
    frame["title"] = frame["title"].fillna("").astype(str).str.strip()
    if (frame["title"] == "").any():
        raise ValueError("Every movie must have a title")
    frame["genres"] = frame["genres"].fillna("").astype(str)
    frame["tags"] = ""
    if tags is not None:
        tag_frame = _read_csv(tags, {"movieId", "tag"}).copy()
        tag_frame["movieId"] = _ids(tag_frame["movieId"], "Tags")
        tag_frame["tag"] = tag_frame["tag"].fillna("").astype(str).str.strip().str.casefold()
        # Remove duplicate/blank tags so repeated tags do not artificially inflate similarity.
        grouped = tag_frame[tag_frame["tag"] != ""].drop_duplicates(["movieId", "tag"])
        grouped = grouped.groupby("movieId")["tag"].apply(lambda items: " ".join(sorted(items)))
        frame["tags"] = frame["movieId"].map(grouped).fillna("")
    return frame[["movieId", "title", "genres", "tags"]].reset_index(drop=True)


def _tfidf(documents: list[str], *, ngrams: tuple[int, int], token_pattern: str):
    if not any(re.search(token_pattern, doc) for doc in documents):
        return sparse.csr_matrix((len(documents), 1), dtype=np.float64)
    vectorizer = TfidfVectorizer(
        lowercase=True, token_pattern=token_pattern, ngram_range=ngrams, sublinear_tf=True,
    )
    return vectorizer.fit_transform(documents)


@dataclass(frozen=True)
class Recommendation:
    movie_id: str
    title: str
    genres: tuple[str, ...]
    score: float
    shared_genres: tuple[str, ...]
    shared_terms: tuple[str, ...]


class CatalogRecommender:
    """Fit separate genre and tag representations; rank by profile cosine similarity.

    Sparse matrices avoid constructing an N×N pairwise similarity table.
    The weighted average of selected movie vectors represents a session preference.
    """
    def __init__(self, catalog: pd.DataFrame):
        if catalog.empty or not {"movieId", "title", "genres", "tags"}.issubset(catalog.columns):
            raise ValueError("Pass a non-empty validated catalog from load_catalog")
        self.catalog = catalog.copy().reset_index(drop=True)
        if self.catalog["movieId"].duplicated().any():
            raise ValueError("Duplicate movie IDs")
        self._movie_ids = self.catalog["movieId"].astype(str).tolist()
        self._titles = self.catalog["title"].tolist()
        self._index = {mid: ix for ix, mid in enumerate(self._movie_ids)}
        self._genres = [split_genres(value) for value in self.catalog["genres"]]
        genre_docs = [
            " ".join("genre_" + re.sub(r"[^\w]+", "_", genre.casefold()).strip("_") for genre in genres)
            for genres in self._genres
        ]
        self._tags = [set(re.findall(r"\b[\w-]{2,}\b", value.casefold()))
                      for value in self.catalog["tags"]]
        genre_matrix = _tfidf(genre_docs, ngrams=(1, 1), token_pattern=r"(?u)\b\w+\b")
        tag_matrix = _tfidf(self.catalog["tags"].tolist(), ngrams=(1, 2),
                            token_pattern=r"(?u)\b[\w-]{2,}\b")
        features = sparse.hstack([
            genre_matrix * np.sqrt(GENRE_WEIGHT),
            tag_matrix * np.sqrt(1.0 - GENRE_WEIGHT),
        ], format="csr")
        self._features = normalize(features, norm="l2", copy=False)
        self.genres = tuple(sorted({genre for values in self._genres for genre in values}, key=str.casefold))

    def search(self, query: str = "", genre: str | None = None) -> pd.DataFrame:
        mask = pd.Series(True, index=self.catalog.index)
        if query.strip():
            mask &= self.catalog["title"].str.contains(query.strip(), case=False, regex=False, na=False)
        if genre:
            mask &= pd.Series([genre in genres for genres in self._genres], index=self.catalog.index)
        return self.catalog.loc[mask, ["movieId", "title", "genres"]].copy()

    def make_label(self, movie_id: str) -> str:
        ix = self._index[str(movie_id)]
        return f"{self.catalog.iloc[ix]['title']} · ID {movie_id}"

    def recommend(self, favorites: Iterable[str], *, k: int = 10,
                  genre: str | None = None, exclude: Iterable[str] = ()) -> list[Recommendation]:
        if not isinstance(k, int) or isinstance(k, bool) or not 1 <= k <= 100:
            raise ValueError("k must be an integer between 1 and 100")
        if genre and genre not in self.genres:
            raise ValueError(f"Unknown genre: {genre}")
        favorites = list(dict.fromkeys(map(str, favorites)))
        if not favorites:
            raise ValueError("Choose at least one favorite movie")
        unknown = [mid for mid in favorites if mid not in self._index]
        if unknown:
            raise ValueError(f"Unknown movie ID: {unknown[0]}")
        indices = [self._index[mid] for mid in favorites]
        excluded = set(favorites).union(map(str, exclude))
        profile = sparse.csr_matrix(self._features[indices].mean(axis=0))
        if profile.nnz == 0:
            return []
        profile = normalize(profile, norm="l2")
        scores = (self._features @ profile.T).toarray().ravel()
        # Floating point round-off can create tiny values outside [0, 1].
        scores = np.clip(scores, 0.0, 1.0)
        shared_genres = set().union(*(self._genres[ix] for ix in indices))
        shared_tags = set().union(*(self._tags[ix] for ix in indices))
        candidates = [
            ix for ix, score in enumerate(scores)
            if score > 1e-12 and self._movie_ids[ix] not in excluded
            and (not genre or genre in self._genres[ix])
        ]
        candidates.sort(key=lambda ix: (-float(scores[ix]),
                        self._titles[ix].casefold(),
                        self._movie_ids[ix]))
        results: list[Recommendation] = []
        for ix in candidates[:k]:
            row = self.catalog.iloc[ix]
            results.append(Recommendation(
                str(row["movieId"]), str(row["title"]), self._genres[ix], float(scores[ix]),
                tuple(sorted(shared_genres.intersection(self._genres[ix]), key=str.casefold)),
                tuple(sorted(shared_tags.intersection(self._tags[ix])))[:8],
            ))
        return results
