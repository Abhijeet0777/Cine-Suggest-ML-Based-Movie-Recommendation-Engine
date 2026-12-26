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
