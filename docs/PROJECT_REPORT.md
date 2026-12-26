# Final-year project engineering report: CineSuggest

## Problem
A large movie catalog makes it difficult to discover relevant films without relying on generic popularity. The application provides personalized ranking and an actionable watchlist.

## Requirements and acceptance criteria
- Search and browse a real MovieLens catalog, not just hard-coded titles.
- Accept user ratings; persist the profile and watchlist across restarts.
- Provide content-based, item collaborative, popularity, and hybrid ranking.
- Exclude watched films; expose the relative scoring signals.
- Compare model performance on past/future-separated ratings and export the experiment.
- Validate malformed data and handle empty histories.

## Research questions
Does a hybrid model reduce content-only weaknesses? How does popularity compare to personalized ranking on an honest temporal split? How should diversity, cold start, and coverage be traded off?

## Implementation
Python, pandas, NumPy, SciPy sparse matrices, scikit-learn TF-IDF/normalization, SQLite and Streamlit. Fit on audience interactions and catalog metadata; personalize when the user rates films. The popularity prior and shrinkage avoid treating rare interactions as strong evidence. Use MMR to discourage repetitive recommendations.

## Evidence
See movielens-benchmark.json and the README results table. This is a real educational experiment, not an accuracy claim. Only 28 returning users are eligible for the global cutoff, and the hybrid does not dominate every baseline. Further validation should use a fixed larger MovieLens release and repeated timestamp cuts.

## Limitations
No individual-item out-of-sample rating prediction, no learned weight tuning, no live movie availability, no authentication for multi-user deployments. Real ratings are historic; no streaming-platform availability is implied.

## Viva topics
Cosine similarity; sparse item-to-audience matrix; implicit feedback; cold start; leakage; ranking metrics; SQLite persistence; MMR; why comparing multiple baselines matters.
