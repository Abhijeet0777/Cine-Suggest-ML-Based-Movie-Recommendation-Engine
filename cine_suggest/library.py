"""Local single-user movie library, kept separate by dataset fingerprint."""
import sqlite3
from pathlib import Path

class MovieLibrary:
    def __init__(self, path, catalog_key):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.key = catalog_key
        with self.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS library(
                catalog TEXT NOT NULL, movie TEXT NOT NULL, rating INTEGER,
                saved INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(catalog,movie),
                CHECK(rating IS NULL OR rating BETWEEN 1 AND 5))""")

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def records(self):
        with self.connect() as db:
            return {m: {"rating":r, "saved":bool(s)} for m,r,s in db.execute(
                "SELECT movie,rating,saved FROM library WHERE catalog=?", (self.key,))}

    def set_rating(self, movie, rating):
        if rating is not None and (not isinstance(rating,int) or not 1<=rating<=5):
            raise ValueError("Rating must be 1–5 or None")
        with self.connect() as db:
            db.execute("""INSERT INTO library(catalog,movie,rating) VALUES(?,?,?)
                          ON CONFLICT(catalog,movie) DO UPDATE SET rating=excluded.rating""",
                       (self.key,str(movie),rating))

    def set_saved(self, movie, saved):
        with self.connect() as db:
            db.execute("""INSERT INTO library(catalog,movie,saved) VALUES(?,?,?)
                          ON CONFLICT(catalog,movie) DO UPDATE SET saved=excluded.saved""",
                       (self.key,str(movie),int(bool(saved))))
