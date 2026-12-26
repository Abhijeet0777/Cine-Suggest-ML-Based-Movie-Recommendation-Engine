# Demo data

This 48-title catalog uses selected real film names, release years and manually curated, illustrative genre/tag descriptors. IDs are local demo IDs, not the official MovieLens identifiers. The tags are short original feature descriptors, not copied review or plot text. They are intentionally not a comprehensive or official metadata source.

`ratings.csv` contains **synthetic** preference sequences for ten fictional user IDs. Its only purpose is to exercise the offline evaluation logic. No real MovieLens user's ratings are included, and metrics calculated from this file must not be presented as real-world recommender quality.

For real usage, obtain the CSVs from [GroupLens MovieLens](https://grouplens.org/datasets/movielens/latest/) and use their provided IDs consistently. Review the [dataset terms and citation](https://files.grouplens.org/datasets/movielens/ml-latest-small-README.html). Third-party data is not redistributed in this repository.
