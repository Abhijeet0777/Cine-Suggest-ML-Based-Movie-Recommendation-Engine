import io
import unittest
from pathlib import Path
from cine_suggest.engine import load_catalog, CatalogRecommender
from cine_suggest.evaluate import load_ratings, evaluate

DEMO = Path(__file__).resolve().parents[1] / "data" / "demo"

class MovieTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = CatalogRecommender(load_catalog(DEMO / "movies.csv", DEMO / "tags.csv"))

    def test_related_movie_ranked(self):
        results = self.model.recommend(["1"], k=8)
        self.assertIn("2", [r.movie_id for r in results])
        self.assertNotIn("1", [r.movie_id for r in results])
        self.assertTrue(all(0 < r.score <= 1 for r in results))
        self.assertEqual([r.score for r in results], sorted([r.score for r in results], reverse=True))

    def test_multifavorite_filter_excludes_seen(self):
        results = self.model.recommend(["1", "2", "1"], k=10, genre="Sci-Fi", exclude=["3"])
        self.assertTrue(results)
        self.assertTrue(all(r.movie_id not in {"1","2","3"} and "Sci-Fi" in r.genres for r in results))

    def test_literal_title_search(self):
        self.assertEqual(len(self.model.search("arrival (2016)")), 1)
        self.assertEqual(len(self.model.search(".*")), 0)

    def test_reject_duplicate_bad_header(self):
        for raw in ["title,genres\na,Drama", "movieId,title,genres\n1,A,Drama\n1,B,Comedy", "movieId,title,genres\n1,,Drama"]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                load_catalog(io.StringIO(raw))

    def test_unknown_and_empty_favorites(self):
        for ids in ([], ["missing"]):
            with self.assertRaises(ValueError):
                self.model.recommend(ids)
        with self.assertRaises(ValueError):
            self.model.recommend(["1"], k=0)
        with self.assertRaises(ValueError):
            self.model.recommend(["1"], genre="unknown")

    def test_missing_metadata_no_fake_similarity(self):
        model = CatalogRecommender(load_catalog(io.StringIO(
            "movieId,title,genres\n1,A,(no genres listed)\n2,B,Drama\n")))
        self.assertEqual(model.recommend(["1"]), [])
        empty = CatalogRecommender(load_catalog(io.StringIO("movieId,title,genres\n1,A,\n2,B,\n")))
        self.assertEqual(empty.recommend(["1"]), [])

    def test_duplicate_titles_have_distinct_ids(self):
        model = CatalogRecommender(load_catalog(io.StringIO(
            "movieId,title,genres\na,Same,Drama\nb,Same,Drama\nc,C,Comedy\n")))
        self.assertEqual(model.recommend(["a"])[0].movie_id, "b")

    def test_evaluation_and_baseline(self):
        ratings = load_ratings(DEMO / "ratings.csv", set(self.model.catalog["movieId"]))
        result = evaluate(self.model, ratings, 5)
        self.assertEqual(result["users_evaluated"], 10)
        for method in ("content_based", "popularity_baseline"):
            self.assertTrue(all(0 <= value <= 1 for value in result[method].values()))
        self.assertEqual(result, evaluate(self.model, ratings, 5))

    def test_bad_rating(self):
        raw = "userId,movieId,rating,timestamp\n1,1,NaN,10"
        with self.assertRaises(ValueError):
            load_ratings(io.StringIO(raw), {"1"})

if __name__ == "__main__":
    unittest.main()
