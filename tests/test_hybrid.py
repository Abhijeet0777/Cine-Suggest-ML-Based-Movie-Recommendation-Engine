from pathlib import Path
import tempfile
import unittest
from cine_suggest.engine import load_catalog
from cine_suggest.evaluate import load_ratings
from cine_suggest.hybrid import HybridRecommender, temporal_benchmark
from cine_suggest.library import MovieLibrary

DEMO=Path(__file__).resolve().parents[1]/"data"/"demo"
class HybridTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=load_catalog(DEMO/"movies.csv",DEMO/"tags.csv")
        cls.ratings=load_ratings(DEMO/"ratings.csv",set(cls.catalog.movieId))
        cls.model=HybridRecommender(cls.catalog,cls.ratings)
    def test_personalization(self):
        results=self.model.rank(["1"],exclude=["2"],k=10)
        self.assertTrue(results)
        self.assertNotIn("1",[r.movie_id for r in results])
        self.assertNotIn("2",[r.movie_id for r in results])
        self.assertTrue(all(0<=r.score<=1 for r in results))
        self.assertTrue(any(r.collaborative>0 for r in results))
    def test_cold_start(self):
        self.assertTrue(self.model.rank([]))
    def test_benchmark(self):
        result=temporal_benchmark(self.catalog,self.ratings,5,.5)
        self.assertGreater(result["evaluated_users"],0)
        self.assertEqual(set(result["metrics"]),{"popularity","content","collaborative","hybrid"})
        self.assertEqual(result["train_ratings"]+result["test_ratings"],len(self.ratings))
    def test_persistence_and_catalog_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"db.sqlite"
            lib=MovieLibrary(path,"a")
            lib.set_saved("1",True);lib.set_rating("1",4)
            self.assertEqual(MovieLibrary(path,"a").records()["1"],{"rating":4,"saved":True})
            self.assertEqual(MovieLibrary(path,"b").records(),{})
            lib.set_rating("1",None)
            self.assertIsNone(lib.records()["1"]["rating"])
