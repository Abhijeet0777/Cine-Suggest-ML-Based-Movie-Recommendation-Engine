"""Command-line movie suggestions, no web server required."""
import argparse
from pathlib import Path
from .engine import load_catalog, CatalogRecommender

DEMO = Path(__file__).resolve().parents[1] / "data" / "demo"

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--movies", type=Path, default=DEMO / "movies.csv")
    parser.add_argument("--tags", type=Path)
    parser.add_argument("--search", help="Search catalog titles (literal match).")
    parser.add_argument("--favorite", action="append", help="Favorite movie ID; repeat to combine.")
    parser.add_argument("--genre")
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()
    tags = args.tags if args.tags is not None else DEMO / "tags.csv" if args.movies == DEMO / "movies.csv" else None
    recommender = CatalogRecommender(load_catalog(args.movies, tags))
    if args.search is not None:
        result = recommender.search(args.search, args.genre)
        if result.empty:
            print("No matching movie titles")
        else:
            print(result.head(50).to_string(index=False))
    elif args.favorite:
        result = recommender.recommend(args.favorite, k=args.k, genre=args.genre)
        for index, item in enumerate(result, 1):
            print(f"{index}. {item.title} | cosine={item.score:.3f} | {', '.join(item.genres)}")
        if not result:
            print("No related movies matched your filters.")
    else:
        parser.error("Use --search or one or more --favorite IDs")


if __name__ == "__main__":
    main()
