"""CineSuggest | a local movie discovery, personalization and evaluation product."""
from pathlib import Path
import hashlib
import json
import os
import pandas as pd
import streamlit as st
from cine_suggest.engine import load_catalog
from cine_suggest.evaluate import load_ratings
from cine_suggest.hybrid import HybridRecommender, temporal_benchmark
from cine_suggest.dataset import ready, download
from cine_suggest.library import MovieLibrary

ROOT = Path(__file__).resolve().parent
REAL = Path(os.getenv("CINE_DATA_DIR", ROOT/"data"/"ml-latest-small"))
DEMO = ROOT/"data"/"demo"
st.set_page_config(page_title="CineSuggest • Film discovery", page_icon="🎬", layout="wide")
st.markdown("""<style>
.block-container {max-width: 1260px; padding-top: 2.5rem;}
[data-testid="stMetric"] {background: #1b2030; border:1px solid #333b52; border-radius:12px; padding: 16px;}
[data-testid="stVerticalBlockBorderWrapper"] {border-color:#344057;}
h1 {letter-spacing:-0.045em;} h2,h3 {letter-spacing:-0.025em;}
</style>""", unsafe_allow_html=True)

@st.cache_resource(show_spinner="Indexing titles and fitting audience similarity…")
def index(directory, fingerprint):
    path = Path(directory)
    catalog = load_catalog(path/"movies.csv", path/"tags.csv")
    ratings = load_ratings(path/"ratings.csv", set(catalog.movieId))
    return HybridRecommender(catalog, ratings), ratings

with st.sidebar:
    st.title("CineSuggest")
    st.caption("Your personal film discovery companion")
    page = st.radio("Workspace", ["Discover", "My library", "Model lab"], label_visibility="collapsed")
    st.divider()
    source = st.radio("Data source", ["MovieLens · full catalog", "Offline test catalog"])
    real = source.startswith("MovieLens")
    if real and not ready(REAL):
        st.markdown("[MovieLens dataset & terms](https://grouplens.org/datasets/movielens/latest/)")
        consent = st.checkbox("I accept the MovieLens data terms")
        if st.button("Download MovieLens", disabled=not consent, type="primary"):
            try:
                with st.spinner("Downloading the official dataset…"):
                    download(REAL)
                st.rerun()
            except Exception as exc:
                st.error(f"Download failed: {exc}. Extract the official archive into data/ml-latest-small.")
    st.caption("Your ratings and watchlist are stored only on this computer in SQLite.")

st.title({"Discover":"Find your next great film","My library":"Your film library","Model lab":"Recommendation model lab"}[page])
if real and not ready(REAL):
    st.write("Discover films based on real audience ratings and your own taste.")
    st.info("Start with the real MovieLens catalog using the Download MovieLens button in the sidebar. Choose the offline test catalog only to test the interface.")
    st.stop()
path = REAL if real else DEMO
fingerprint = hashlib.sha256(b"".join((path/name).read_bytes() for name in ("movies.csv","ratings.csv","tags.csv"))).hexdigest()
try:
    model, ratings = index(str(path), fingerprint)
    library = MovieLibrary(os.getenv("CINE_LIBRARY", ROOT/"data"/"local"/"library.sqlite3"),fingerprint)
    records = library.records()
except (ValueError,OSError,RuntimeError) as exc:
    st.error(f"Unable to load data: {exc}")
    st.stop()
if not real:
    st.warning("Offline test catalog: ratings are synthetic and do not indicate real audience opinion.")
cols = st.columns(4)
cols[0].metric("Films", f"{len(model.ids):,}")
cols[1].metric("Audience ratings", f"{len(ratings):,}")
cols[2].metric("Viewers", f"{model.user_count:,}")
cols[3].metric("Your watchlist", sum(r["saved"] for r in records.values()))
favorites = [mid for mid,r in records.items() if (r["rating"] or 0)>=4 and mid in model.index]
seen = [mid for mid,r in records.items() if r["rating"] is not None]

def render_movies(movies):
    if not movies:
        st.info("No matches. Try a different search or genre.")
        return
    for start in range(0,len(movies),3):
        for col,item in zip(st.columns(3),movies[start:start+3]):
            with col, st.container(border=True):
                st.subheader(item.title)
                st.caption(" · ".join(item.genres) or "Genre unavailable")
                st.write(f"**{item.mean_rating:.1f}/5** · {item.rating_count:,} audience ratings" if item.mean_rating is not None else "No audience ratings")
                st.caption(item.reason)
                with st.expander("Ranking explanation"):
                    st.write(f"Content {item.content:.3f} · Similar audience {item.collaborative:.3f} · Popularity {item.popularity:.3f}")
                    st.caption("Ranking components are not probability or accuracy.")
                saved = records.get(item.movie_id,{}).get("saved", False)
                if st.button("Remove from watchlist" if saved else "Save to watchlist",key="save_"+item.movie_id,use_container_width=True):
                    library.set_saved(item.movie_id,not saved)
                    st.rerun()

if page == "Discover":
    st.write("Search and rate films to build a taste profile, then discover titles from similar viewers and movie features.")
    left,right=st.columns([2,1])
    query=left.text_input("Search catalog",placeholder="Try Interstellar, Arrival, or The Matrix")
    genre=right.selectbox("Genre",["All genres",*model.content.genres])
    if query.strip():
        matches=model.content.search(query,None if genre=="All genres" else genre)
        st.caption(f"{len(matches):,} matches")
        if not matches.empty:
            movie=st.selectbox("Select film",matches.movieId.head(100).tolist(),format_func=model.content.make_label)
            ix=model.index[movie]
            a,b,c=st.columns([2,1,1])
            a.write(model.catalog.iloc[ix].genres.replace("|"," · "))
            rating=b.selectbox("Your rating",[1,2,3,4,5],index=(records.get(movie,{}).get("rating") or 4)-1,key="rating_"+movie)
            if c.button("Save rating",key="rate_"+movie,type="primary"):
                library.set_rating(movie,int(rating))
                st.rerun()
            if st.button("Save selected film to watchlist",key="search_save"):
                library.set_saved(movie,True)
                st.rerun()
            st.subheader("More like this")
            render_movies(model.rank([movie],exclude=seen,k=6))
        else:
            st.info("No film matched your search.")
    else:
        st.subheader("Recommended for you" if favorites else "Popular discoveries")
        st.caption("Rate films 4 or 5 stars to enable personalization. Rated films are excluded." if not favorites else f"Personalized from {len(favorites)} highly rated films.")
        algorithm=st.selectbox("Ranking method",["hybrid","collaborative","content","popularity"],format_func=str.title)
        suggestions=model.rank(favorites,exclude=seen,genre=None if genre=="All genres" else genre,k=12,method=algorithm)
        render_movies(suggestions)
elif page == "My library":
    st.subheader("Watchlist and ratings")
    known=[(mid,r) for mid,r in records.items() if mid in model.index and (r["saved"] or r["rating"] is not None)]
    if not known:
        st.info("Search for a movie in Discover and save it or rate it.")
    for mid,r in known:
        with st.container(border=True):
            a,b,c,d=st.columns([3,1,1,1])
            a.write(f"**{model.catalog.iloc[model.index[mid]].title}**")
            b.write(f"{r['rating']}/5" if r["rating"] else "Unrated")
            if r["saved"] and c.button("Unsave",key="unsave_"+mid):
                library.set_saved(mid,False); st.rerun()
            if r["rating"] and d.button("Clear rating",key="clear_"+mid):
                library.set_rating(mid,None); st.rerun()
    if known:
        rows=[{"movieId":mid,"title":model.catalog.iloc[model.index[mid]].title,"rating":r["rating"],"watchlist":r["saved"]} for mid,r in known]
        for row in rows:
            for key in ("movieId","title"):
                if str(row[key]).lstrip().startswith(("=","+","-","@")): row[key]="'"+str(row[key])
        st.download_button("Export my library",pd.DataFrame(rows).to_csv(index=False),"my_movies.csv","text/csv")
else:
    st.write("Compare popularity, TF-IDF content, audience similarity and the hybrid model on a chronological holdout.")
    st.caption("No future ratings or tags are used for model fitting. All later unseen positive films per eligible returning user.")
    k=st.slider("Recommendation list size (K)",5,20,10)
    key=(fingerprint,k)
    if st.button("Run evaluation",type="primary"):
        try:
            with st.spinner("Training on earlier ratings and scoring held-out films…"):
                st.session_state["benchmark"]=(key,temporal_benchmark(model.catalog,ratings,k))
        except ValueError as exc:
            st.error(str(exc))
    if st.session_state.get("benchmark",(None,))[0]==key:
        result=st.session_state["benchmark"][1]
        st.caption(f"{result['evaluated_users']} evaluated users · {result['train_ratings']:,} train ratings · {result['test_ratings']:,} later ratings")
        frame=pd.DataFrame(result["metrics"]).T
        st.bar_chart(frame[["hit_rate","recall","ndcg","mrr"]])
        st.dataframe(frame.style.format("{:.3f}"),use_container_width=True)
        st.download_button("Download evaluation JSON",json.dumps(result,indent=2),"benchmark.json","application/json")
    st.markdown("**Methodology:** global 80% timestamp cutoff · genre-only content · implicit item-to-audience cosine similarity with support shrinkage · fixed hybrid weights. The result is an educational offline experiment, not a production A/B test.")
