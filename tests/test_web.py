"""Custom web API regression: search, profile persistence, and origin protection."""
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
import web_server as server

class WebTests(TestCase):
    def test_catalog_and_profile(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(server,"DB",Path(tmp)/"library.sqlite3"), patch.object(server,"cache",{}):
            client=TestClient(server.app)
            self.assertEqual(client.get("/").status_code,200)
            self.assertTrue(client.get("/api/status?source=demo").json()["ready"])
            r=client.get("/api/movies?source=demo&q=Arrival").json()
            mid=r["movies"][0]["movie_id"]
            path=f"/api/movies/{mid}?source=demo"
            self.assertEqual(client.post(path,json={"saved":True,"rating":5}).status_code,200)
            self.assertEqual(client.get("/api/library?source=demo").json()[0]["rating"],5)
            self.assertEqual(client.get("/api/movies?source=demo").json()["mode"],"personalized")
            self.assertEqual(client.post(path,json={"rating":9}).status_code,400)
            self.assertEqual(client.post(path,json={"saved":False},headers={"origin":"https://untrusted.example"}).status_code,403)
            self.assertEqual(client.get("/api/library.csv?source=demo").status_code,200)

    def test_discovery(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(server,"DB",Path(tmp)/"library.sqlite3"), patch.object(server,"cache",{}):
            c=TestClient(server.app)
            for q,g in [('sci-fi movies','Sci-Fi'),('science fiction','Sci-Fi'),('horror movies','Horror')]:
                for order,key in [('rating','mean_rating'),('count','rating_count')]:
                    rows=c.get('/api/movies',params=dict(source='demo',q=q,order=order)).json()['movies']
                    self.assertTrue(rows)
                    self.assertTrue(all(g in r['genres'] and r['imdb'] for r in rows))
                    values=[r[key] or 0 for r in rows]
                    self.assertEqual(values,sorted(values,reverse=True))

    def test_industry_catalogs(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(server,"DB",Path(tmp)/"db"), patch.object(server,"cache",{}):
            c=TestClient(server.app)
            for section in server.SECTIONS:
                rows=[]
                for offset in (0,48):
                    rows+=c.get('/api/movies',params=dict(source=section,limit=48,offset=offset)).json()['movies']
                self.assertTrue(rows)
                self.assertTrue(all(m['kind']==section and (section!='hollywood' or m['score']>7) for m in rows))
                self.assertEqual([m['score'] for m in rows],sorted([m['score'] for m in rows],reverse=True))

    def test_worldwide_search_and_persistence(self):
        payload = {"metas": [
            {"id": "tt123456789", "name": "Example World Film", "year": 2024},
            {"imdb_id": "tt123456789", "name": "Example World Film", "year": 2024},
            {"id": "bad", "name": "Invalid"}, None,
        ]}
        def sample_feed(path):
            if path.startswith("catalog/"):
                return payload
            return {"meta": {"imdbRating": "8.2", "genres": ["Horror"]}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(server,"DB",Path(tmp)/"db"), patch.object(server,"cache",{}), patch.object(server,"feed",side_effect=sample_feed) as upstream:
            c=TestClient(server.app)
            query = c.get("/api/movies",params={"source":"bollywood","q":"best horror movies"}).json()
            self.assertEqual(query["query_type"],"genre")
            self.assertEqual(c.get("/api/world",params={"source":"bollywood","q":"horror movies"}).json(),[])
            upstream.assert_not_called()
            rows=c.get("/api/world",params={"source":"bollywood","q":"Example World Film"}).json()
            self.assertEqual(len(rows),1)
            mid=rows[0]["movie_id"]
            path=f"/api/movies/{mid}?source=bollywood"
            item=c.get(path).json()["movie"]
            self.assertEqual(item["score"],8.2)
            self.assertEqual(item["genres"],["Horror"])
            self.assertEqual(c.post(path,json={"rating":5}).status_code,200)
            self.assertEqual(c.get("/api/status?source=bollywood").json()["library_count"],1)
            self.assertEqual(c.get("/api/library?source=bollywood").json()[0]["movie_id"],mid)
            self.assertEqual(c.get(path).json()["movie"]["rating"],5)
            upstream.side_effect=OSError("offline")
            self.assertEqual(c.get("/api/world?source=bollywood&q=another").status_code,503)

    def test_poster_media_type(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(server,"WEB",Path(tmp)):
            art=Path(tmp)/"art"
            art.mkdir()
            (art/"1234567.webp").write_bytes(b"\xff\xd8test")
            c=TestClient(server.app)
            r=c.get("/poster/1234567")
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.headers["content-type"],"image/jpeg")
