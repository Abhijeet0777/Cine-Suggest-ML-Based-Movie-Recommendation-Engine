# CineSuggest | Engineering report

## Problem and design
Large catalogs make film discovery difficult. CineSuggest separates finding a known title, filtering by genre and personalizing a recommendation. The FastAPI web product uses curated films, worldwide title search and a local library. A separate MovieLens experiment measures ranking quality using real historical interactions.

## Example: “best horror movies”
1. The browser requests `GET /api/movies?source=bollywood&q=best+horror+movies`.
2. `words()` in `discovery.py` case-folds and normalizes punctuation and accents.
3. `genre_intent()` removes common request words and resolves “horror” to the Horror genre.
4. `search()` filters genre memberships. The featured catalog route sorts results by stored IMDb score, highest first, and returns a paginated response. No worldwide title request is needed for a recognized genre query.
5. JavaScript renders the cards and the poster route loads images by IMDb ID. Missing artwork degrades to text. The scores are metadata, not scores predicted by the NLP model.
6. Opening a film triggers the detail route. A curated title is a seed for content similarity; an external title with genre metadata gets shared-genre suggestions. 

## Example: personal recommendations
The catalog recommender builds a sparse TF-IDF representation of genre and tag text. Common terms carry less weight than distinctive terms. Normalized vectors are compared using cosine similarity. A rated favorite can become a seed; previously rated titles can be excluded. With the historical MovieLens dataset, high-rated user–film pairs create a sparse audience matrix used for item-item collaborative ranking. A Bayesian popularity prior supports cold start. The weighted hybrid model normalizes the signals and applies diversification for ordinary recommendation lists.

## Persistence and metadata
SQLite saves watchlist and rating changes per collection and caches worldwide title IDs. The client records local weekly detail opens and rating submissions in browser storage. Cinemeta is only used for metadata discovery, with errors surfaced to the user. Online film details are enriched lazily; provider search links are not playback availability checks.

## Experimental protocol
The benchmark uses one chronological cutoff rather than a random evaluation split. Only earlier ratings train the audience model; eligible users must have earlier positive interests and later unseen positives. Future tags are omitted, and diversification is disabled for baseline comparison. Hit rate @10 is the fraction of evaluated users with any relevant recommendation; recall measures recovered relevant items; MRR rewards the rank of the first hit; NDCG rewards early relevant results. See [the recorded metrics](movielens-benchmark.json). This experiment is not a measure of worldwide or IMDb search accuracy.

## Viva / interview topics
- TF-IDF, sparse vectors, cosine similarity and genre intent.
- Content filtering vs collaborative filtering, hybrid weighting, cold start.
- Why IMDb ordering and ML similarity ranking serve different tasks.
- Chronological splitting, leakage, hit rate, recall, NDCG and MRR.
- REST routes, SQLite persistence, caching, asynchronous browser requests, and handling network failures.

## Future work
Evaluate on a larger fixed dataset and several temporal splits, expand multilingual query handling, calibrate ranking weights, add authenticated profiles and integrate licensed, region-aware streaming metadata. No deep language model, custom neural training or live streaming viewership is claimed.
