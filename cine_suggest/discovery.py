import re
import unicodedata
import json
import time
from urllib.request import urlopen
from threading import Lock


def words(text):
    text = unicodedata.normalize('NFKD', text.casefold())
    text = ''.join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r'[^a-z0-9]+', ' ', text).strip()
    return re.sub(r'\b(?:science fiction|sci fi|scifi)\b', 'scifi', text)


# Keep intent recognition independent of the currently selected collection.
GENRES = ("Action", "Adventure", "Animation", "Children", "Comedy", "Crime",
          "Documentary", "Drama", "Fantasy", "Film-Noir", "Horror", "IMAX",
          "Musical", "Mystery", "Romance", "Sci-Fi", "Thriller", "War", "Western")

def genre_intent(query, genres=()):
    aliases = {words(g): g for g in (*GENRES, *genres)}
    aliases.update({"thrillers": "Thriller", "comedies": "Comedy",
                    "horrors": "Horror", "romantic": "Romance"})
    intent = re.sub(r'\b(?:show|me|please|best|top|rated|movies?|films?|recommend|suggest|some|most|popular)\b', '', words(query))
    return aliases.get(' '.join(intent.split()))


def search(model, query, genre, order):
    key = words(query)
    category = genre_intent(query, model.content.genres)
    if not hasattr(model, 'title_keys'):
        model.title_keys = [words(re.sub(r', (The|A|An) (?=\(\d{4}\))',r' ',t))
                            for t in model.content._titles]
    title = re.sub('^(the|a|an) ', '', key)
    ids = []
    for i, genres in enumerate(model.content._genres):
        if genre and genre not in genres:
            continue
        if category:
            if category not in genres:
                continue
        elif query.strip() and (not key or (key not in words(model.content._titles[i]) and
              (not title or title not in model.title_keys[i]))):
            continue
        ids.append(i)
    if order == 'count':
        ids.sort(key=lambda i:(-model.counts[i], -model.means[i], model.ids[i]))
    else:
        ids.sort(key=lambda i:(-model.means[i], -model.counts[i], model.ids[i]))
    return [model.ids[i] for i in ids]


feed_lock = Lock()
feed = []
expires = 0

def current():
    global feed, expires
    with feed_lock:
        if time.time() >= expires:
            try:
                with urlopen('https://v3-cinemeta.strem.io/catalog/movie/top.json',timeout=6) as r:
                    rows = json.loads(r.read(2500000))['metas']
                feed = [dict(imdb=m['imdb_id'][2:], title=str(m['name']), year=str(m.get('year','')),
                             genres=m.get('genre') or [], score=str(m.get('imdbRating') or ''))
                        for m in rows if re.fullmatch(r'tt[0-9]+',m.get('imdb_id',''))]
                expires = time.time()+3600
            except Exception:
                feed = []
                expires = time.time()+60
        return feed
