"""Hybrid recommender: content, implicit item-item similarity, and popularity."""
from __future__ import annotations
from dataclasses import dataclass
import math
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.preprocessing import normalize
from .engine import CatalogRecommender, split_genres


@dataclass(frozen=True)
class RankedMovie:
    movie_id: str
    title: str
    genres: tuple[str, ...]
    score: float
    content: float
    collaborative: float
    popularity: float
    rating_count: int
    mean_rating: float | None
    reason: str


class HybridRecommender:
    """Use the sparse movie × audience matrix; never build a dense item × item matrix."""
    def __init__(self, catalog: pd.DataFrame, ratings: pd.DataFrame | None = None):
        self.content = CatalogRecommender(catalog)
        self.catalog = self.content.catalog
        self.ids = self.catalog.movieId.tolist()
        self.index = {mid: i for i, mid in enumerate(self.ids)}
        n = len(self.ids)
        self.counts = np.zeros(n, dtype=int)
        self.means = np.zeros(n)
        self.popularity = np.zeros(n)
        self.audience = sparse.csr_matrix((n, 1))
        self.support = np.zeros(n)
        self.user_count = 0
        if ratings is not None and not ratings.empty:
            group = ratings.groupby("movieId").rating.agg(["mean","count"])
            self.counts = group["count"].reindex(self.ids, fill_value=0).to_numpy(dtype=int)
            self.means = group["mean"].reindex(self.ids, fill_value=0).to_numpy(dtype=float)
            global_mean = float(ratings.rating.mean())
            bayes = (self.counts * self.means + 15 * global_mean) / (self.counts + 15)
            self.popularity = (bayes / 5) * np.log1p(self.counts) / max(1., np.log1p(self.counts.max()))
            users = {uid: i for i, uid in enumerate(sorted(ratings.userId.unique()))}
            self.user_count = len(users)
            liked = ratings[ratings.rating >= 4]
            rows = liked.movieId.map(self.index).to_numpy(dtype=int)
            cols = liked.userId.map(users).to_numpy(dtype=int)
            # Downweight users who like a very large number of films.
            weights = 1 / np.sqrt(np.maximum(1, np.bincount(cols, minlength=len(users))))
            mat = sparse.csr_matrix((weights[cols], (rows, cols)), shape=(n, len(users)))
            self.support = np.asarray(mat.getnnz(axis=1)).ravel()
            self.audience = normalize(mat, norm="l2")

    def rank(self, favorites=(), *, exclude=(), genre=None, k=12, method="hybrid", diversify=True):
        if method not in {"hybrid", "content", "collaborative", "popularity"}:
            raise ValueError("Unknown ranking method")
        if not isinstance(k, int) or not 1 <= k <= 100:
            raise ValueError("k must be between 1 and 100")
        favorites = list(dict.fromkeys(map(str, favorites)))
        if any(mid not in self.index for mid in favorites):
            raise ValueError("Unknown favorite movie")
        if genre and genre not in self.content.genres:
            raise ValueError("Unknown genre")
        n = len(self.ids)
        content = np.zeros(n)
        collab = np.zeros(n)
        if favorites:
            indexes = [self.index[mid] for mid in favorites]
            for matrix, scores in ((self.content._features, content), (self.audience, collab)):
                profile = normalize(sparse.csr_matrix(matrix[indexes].mean(axis=0)))
                scores[:] = np.clip((matrix @ profile.T).toarray().ravel(), 0, 1)
            # Shrink sparse audience associations instead of treating one viewer as strong evidence.
            collab *= self.support / (self.support + 5)
        if not favorites:
            scores = self.popularity.copy()
        elif method == "hybrid":
            has_cf = bool(np.any(collab > 0))
            scores = (.45 * content + .45 * collab + .10 * self.popularity if has_cf
                      else .85 * content + .15 * self.popularity)
        elif method == "content":
            scores = content
        elif method == "collaborative":
            scores = collab
        else:
            scores = self.popularity.copy()
        excluded = set(favorites) | set(map(str, exclude))
        genres = self.content._genres
        available = [i for i in range(n) if self.ids[i] not in excluded and
                     (not genre or genre in genres[i]) and scores[i] > 0]
        available.sort(key=lambda i: (-scores[i], -self.counts[i], self.ids[i]))
        if diversify and method == "hybrid" and favorites:
            # Greedy MMR over an oversampled candidate pool; avoid repetitive suggestions.
            pool = available[:max(60, k*4)]
            chosen = []
            redundancy = np.zeros(n)
            while pool and len(chosen) < k:
                i = max(pool, key=lambda j: (.85*scores[j] - .15*redundancy[j], scores[j], -j))
                pool.remove(i)
                chosen.append(i)
                sim = (self.content._features @ self.content._features[i].T).toarray().ravel()
                redundancy = np.maximum(redundancy, sim)
            available = chosen
        result = []
        for i in available[:k]:
            reason = ("Similar audience + movie features" if collab[i] > .05 and content[i] > .05
                      else "Liked by similar audiences" if collab[i] > .05
                      else "Similar genres and tags" if content[i] > .05
                      else "Popular in catalog ratings")
            result.append(RankedMovie(self.ids[i], str(self.catalog.iloc[i].title), genres[i], float(scores[i]),
                          float(content[i]), float(collab[i]), float(self.popularity[i]), int(self.counts[i]),
                          float(self.means[i]) if self.counts[i] else None, reason))
        return result


def temporal_benchmark(catalog, ratings, k=10, train_fraction=.8):
    """A single global cutoff. Fit on past ratings only; all later unseen positives are relevant."""
    if not 0 < train_fraction < 1 or not 1 <= k <= 100:
        raise ValueError("Invalid train fraction or k")
    cutoff = int(np.quantile(ratings.timestamp, train_fraction))
    train = ratings[ratings.timestamp <= cutoff]
    test = ratings[ratings.timestamp > cutoff]
    if train.empty or test.empty:
        raise ValueError("Insufficient distinct timestamps for global split")
    # Genre-only features; tags may have been assigned after cutoff.
    catalog = catalog.copy()
    catalog["tags"] = ""
    model = HybridRecommender(catalog, train)
    cases = []
    for uid, past in train.groupby("userId"):
        favorites = past.loc[past.rating >= 4, "movieId"].tolist()
        seen = set(past.movieId)
        future = test[(test.userId == uid) & (test.rating >= 4) & ~test.movieId.isin(seen)]
        if favorites and not future.empty:
            targets = set(future.movieId)
            cases.append((favorites, seen, targets))
    if not cases:
        raise ValueError("No eligible returning users in this split")
    output = {}
    for method in ("popularity","content","collaborative","hybrid"):
        hits, precision, recall, rr, dcg, covered = 0, 0., 0., 0., 0., set()
        for favorites, seen, targets in cases:
            ids = [m.movie_id for m in model.rank(favorites, exclude=seen, k=k, method=method, diversify=False)]
            covered.update(ids)
            ranks = [i+1 for i, mid in enumerate(ids) if mid in targets]
            if ranks:
                hits += 1
                rr += 1/ranks[0]
            precision += len(ranks)/k
            recall += len(ranks)/len(targets)
            ideal = sum(1/math.log2(i+1) for i in range(1,min(k,len(targets))+1))
            dcg += sum(1/math.log2(rank+1) for rank in ranks)/ideal
        size = len(cases)
        output[method] = {"hit_rate": hits/size, "precision": precision/size, "recall": recall/size, "mrr": rr/size,
                          "ndcg": dcg/size, "coverage": len(covered)/len(model.ids)}
    return {"cutoff_timestamp":cutoff,"train_ratings":len(train),"test_ratings":len(test),
            "evaluated_users":len(cases),"eligible_positive_targets":sum(len(targets) for _,_,targets in cases),"k":k,"method":"Global chronological cutoff; all later unseen positive ratings per returning user; genres only; no diversification",
            "metrics":output}
