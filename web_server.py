"""Local CineSuggest studio. FastAPI + a responsive, framework-free web UI."""
from pathlib import Path
from dataclasses import asdict
from threading import RLock
import hashlib
import json
import os
import re
import csv
import io
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel
from cine_suggest.engine import load_catalog, split_genres
from cine_suggest.evaluate import load_ratings
from cine_suggest.hybrid import HybridRecommender, temporal_benchmark
from cine_suggest.dataset import ready, download
from cine_suggest.library import MovieLibrary
from cine_suggest.discovery import search, current

ROOT=Path(__file__).resolve().parent
WEB=ROOT/"web"
DEMO=ROOT/"data"/"demo"
REAL=Path(os.getenv("CINE_DATA_DIR",ROOT/"data"/"ml-latest-small"))
DB=Path(os.getenv("CINE_LIBRARY",ROOT/"data"/"local"/"library.sqlite3"))
app=FastAPI(title="CineSuggest API")
app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost","127.0.0.1","testserver","[::1]"])
lock=RLock()
cache={}
@app.middleware("http")
async def protect_local(request:Request,call_next):
    if request.method not in ("GET","HEAD","OPTIONS") and request.headers.get("origin") not in (None,f"http://{request.headers.get('host')}",f"https://{request.headers.get('host')}"):
        return JSONResponse({"detail":"Local application: cross-origin request blocked"},403)
    return await call_next(request)

def context(source):
    if source not in ("real","demo"): raise HTTPException(400,"Unknown catalog")
    path=REAL if source=="real" else DEMO
    if not ready(path): raise HTTPException(409,"Download MovieLens to use the full catalog.")
    key=hashlib.sha256(b"".join((path/n).read_bytes() for n in ("movies.csv","ratings.csv","tags.csv"))).hexdigest()
    with lock:
        if key not in cache:
            cat=load_catalog(path/"movies.csv",path/"tags.csv")
            ratings=load_ratings(path/"ratings.csv",set(cat.movieId))
            cache.clear()
            links={}
            if (path/"links.csv").is_file():
                with (path/"links.csv").open() as f:
                    for row in csv.DictReader(f):
                        if row.get("imdbId","").isdigit(): links[str(row["movieId"])]=row["imdbId"].zfill(7)
            cache[key]=(HybridRecommender(cat,ratings),ratings,MovieLibrary(DB,key),links)
        return cache[key]

def details(model,records,links,mid):
    if mid not in model.index: raise HTTPException(404,"Film not found")
    i=model.index[mid]; row=model.catalog.iloc[i]
    r=records.get(mid,{})
    return {"movie_id":mid,"title":str(row.title),"genres":list(split_genres(row.genres)),
            "rating_count":int(model.counts[i]),"mean_rating":float(model.means[i]) if model.counts[i] else None,
            "saved":r.get("saved",False),"rating":r.get("rating"),"imdb":links.get(mid)}

@app.get("/")
def home(): return FileResponse(WEB/"index.html")
app.mount("/assets",StaticFiles(directory=WEB),name="assets")

@app.get("/api/status")
def status(source:str="real"):
    available=ready(REAL)
    if source=="real" and not available: return {"ready":False,"real_ready":False}
    model,ratings,library,links=context(source)
    records=library.records()
    return {"ready":True,"real_ready":available,"movies":len(model.ids),"viewers":model.user_count,
            "ratings":len(ratings),"saved":sum(r["saved"] for r in records.values()),
            "personal_ratings":sum(r["rating"] is not None for r in records.values()),"genres":model.content.genres}

class Consent(BaseModel): accepted:bool
@app.post("/api/setup")
def setup(body:Consent):
    if not body.accepted: raise HTTPException(400,"Accept the dataset terms first")
    with lock:
        try:
            if not ready(REAL): download(REAL)
        except Exception as e: raise HTTPException(502,f"Download failed: {e}") from e
    return status()

@app.get("/api/movies")
def movies(source:str="real",q:str="",genre:str="",method:str="hybrid",order:str="rating",minimum:int=Query(0,ge=0),offset:int=Query(0,ge=0),limit:int=Query(24,ge=1,le=48)):
    model,ratings,library,links=context(source);records=library.records()
    if genre and genre not in model.content.genres: raise HTTPException(400,"Unknown genre")
    if q.strip() or genre:
        ids=[m for m in search(model,q,genre,order) if model.counts[model.index[m]]>=minimum]
        return {"mode":"search","total":len(ids),"movies":[details(model,records,links,mid) for mid in ids[offset:offset+limit]]}
    favorites=[mid for mid,r in records.items() if (r["rating"] or 0)>=4 and mid in model.index]
    seen=[mid for mid,r in records.items() if r["rating"] is not None]
    try: results=model.rank(favorites,exclude=seen,genre=genre or None,k=limit,method=method)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc
    return {"mode":"personalized" if favorites else "popular","total":len(results),"movies":[{**asdict(m),**details(model,records,links,m.movie_id)} for m in results]}

@app.get("/api/highlights")
def highlights(source:str="real",kind:str="top"):
    model,_,library,links=context(source)
    records=library.records()
    if kind=="count":
        ids=search(model,"","","count")
    else:
        ids=search(model,"","Thriller" if kind=="thriller" else "","rating")
    minimum=20 if source=="real" and kind!="count" else 1
    return [details(model,records,links,m) for m in ids if model.counts[model.index[m]]>=minimum][:12]

@app.get("/api/current")
def live():
    return current()

@app.get("/api/movies/{mid}")
def movie(mid:str,source:str="real"):
    model,ratings,library,links=context(source);records=library.records()
    item=details(model,records,links,mid)
    related=model.rank([mid],exclude=[m for m,r in records.items() if r["rating"] is not None],k=6)
    return {"movie":item,"related":[{**asdict(m),**details(model,records,links,m.movie_id)} for m in related]}

class Preference(BaseModel):
    rating:int|None=None
    saved:bool|None=None
    clear_rating:bool=False

@app.post("/api/movies/{mid}")
def preference(mid:str,body:Preference,source:str="real"):
    model,ratings,library,links=context(source)
    details(model,{},links,mid)
    if body.rating is not None and not 1<=body.rating<=5: raise HTTPException(400,"Rating must be 1–5")
    if body.saved is not None: library.set_saved(mid,body.saved)
    if body.rating is not None or body.clear_rating: library.set_rating(mid,None if body.clear_rating else body.rating)
    return details(model,library.records(),links,mid)

@app.get("/api/library")
def library_items(source:str="real"):
    model,ratings,library,links=context(source);records=library.records()
    return [details(model,records,links,mid) for mid,r in records.items() if mid in model.index and (r["saved"] or r["rating"] is not None)]

@app.get("/api/reference")
def reference(): return json.loads((ROOT/"docs"/"movielens-benchmark.json").read_text())

@app.post("/api/benchmark")
def evaluate(source:str="real",k:int=Query(10,ge=5,le=20)):
    model,ratings,library,links=context(source)
    try: return temporal_benchmark(model.catalog,ratings,k)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc

@app.get("/api/library.csv")
def export(source:str="real"):
    rows=library_items(source);buf=io.StringIO();w=csv.writer(buf);w.writerow(["movieId","title","rating","watchlist"])
    def safe(s): return "'"+str(s) if str(s).lstrip().startswith(("=","+","-","@")) else s
    for r in rows: w.writerow([safe(r["movie_id"]),safe(r["title"]),r["rating"],r["saved"]])
    return Response(buf.getvalue(),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=cinesuggest-library.csv"})

if __name__=="__main__":
    import uvicorn
    uvicorn.run(app,host="127.0.0.1",port=int(os.getenv("PORT","8601")))
