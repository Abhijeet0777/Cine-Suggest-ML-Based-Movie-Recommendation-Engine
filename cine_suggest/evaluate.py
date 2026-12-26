"""Transparent offline top-k evaluation using chronological per-user holdout."""
from __future__ import annotations
from pathlib import Path
import argparse
import hashlib
import json
import math
import numpy as np
import pandas as pd
from .engine import CatalogRecommender, load_catalog, _ids, _read_csv


def load_ratings(source, catalog_ids: set[str]) -> pd.DataFrame:
    ratings = _read_csv(source, {"userId", "movieId", "rating", "timestamp"}).copy()
    if ratings.empty:
        raise ValueError("Ratings CSV is empty")
    ratings["userId"] = _ids(ratings["userId"], "Ratings user")
    ratings["movieId"] = _ids(ratings["movieId"], "Ratings movie")
    for col in ("rating", "timestamp"):
        ratings[col] = pd.to_numeric(ratings[col], errors="coerce")
        if not np.isfinite(ratings[col]).all():
            raise ValueError(f"Ratings contains non-finite {col}")
    if not ratings["rating"].between(0.5, 5.0).all() or (ratings["timestamp"] < 0).any():
        raise ValueError("Ratings must be 0.5–5 and timestamps non-negative")
    if not set(ratings["movieId"]).issubset(catalog_ids):
        raise ValueError("Ratings contains movieId values absent from the catalog")
    # Stable chronological sorting; keep latest preference for any repeated user/movie.
    return ratings.sort_values(["timestamp", "movieId"], kind="stable").drop_duplicates(
        ["userId", "movieId"], keep="last").reset_index(drop=True)


def evaluate(recommender: CatalogRecommender, ratings: pd.DataFrame, k: int = 10,
             min_positive: float = 4.0) -> dict:
    if not isinstance(k, int) or isinstance(k, bool) or not 1 <= k <= 100:
        raise ValueError("k must be between 1 and 100")
    if not 0.5 <= min_positive <= 5:
        raise ValueError("min_positive must be between 0.5 and 5")
    cases = []
    train_indices = []
    for _, group in ratings.groupby("userId", sort=True):
        ordered = group.sort_values(["timestamp", "movieId"], kind="stable")
        positives = ordered[ordered["rating"] >= min_positive]
        if len(positives) < 2:
            train_indices.extend(ordered.index)
            continue
        target = positives.iloc[-1]
        # Strictly earlier timestamp prevents same-time events from being training labels.
        prior = ordered[ordered["timestamp"] < target["timestamp"]]
        favorites = prior.loc[prior["rating"] >= min_positive, "movieId"].tolist()
        if not favorites:
            continue
        train_indices.extend(prior.index)
        cases.append((favorites, set(prior["movieId"]), target["movieId"]))
    if not cases:
        raise ValueError("Not enough users with two positive ratings at distinct timestamps")
    training = ratings.loc[train_indices]
    positive_counts = training[training["rating"] >= min_positive]["movieId"].value_counts()
    all_ids = recommender.catalog["movieId"].tolist()
    popularity = sorted(all_ids, key=lambda mid: (-int(positive_counts.get(mid, 0)), mid))

    def summarize(predictions):
        hits = 0
        rr = dcg = 0.0
        covered = set()
        for predicted, target in predictions:
            covered.update(predicted)
            if target in predicted:
                rank = predicted.index(target) + 1
                hits += 1
                rr += 1 / rank
                dcg += 1 / math.log2(rank + 1)
        n = len(cases)
        return {"hit_rate_at_k": hits / n, "precision_at_k": hits / (n * k),
                "mrr_at_k": rr / n, "ndcg_at_k": dcg / n,
                "catalog_coverage": len(covered) / len(all_ids)}

    content = []
    baseline = []
    for favorites, seen, target in cases:
        predicted = [item.movie_id for item in recommender.recommend(favorites, k=k, exclude=seen)]
        content.append((predicted, target))
        baseline.append(([mid for mid in popularity if mid not in seen][:k], target))
    return {"users_evaluated": len(cases), "users_total": int(ratings["userId"].nunique()),
            "k": k, "positive_rating_threshold": min_positive,
            "method": "last positive item per user; strictly earlier events form user profile",
            "content_based": summarize(content), "popularity_baseline": summarize(baseline)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--movies", type=Path, required=True)
    parser.add_argument("--ratings", type=Path, required=True)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    # Use genres only when evaluating: user tags may be dated after the holdout.
    catalog = load_catalog(args.movies)
    model = CatalogRecommender(catalog)
    ratings = load_ratings(args.ratings, set(catalog["movieId"]))
    result = evaluate(model, ratings, args.k)
    result["feature_set"] = "genres only (no potentially post-holdout tags)"
    result["data_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in (args.movies, args.ratings)}
    output = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
