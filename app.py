"""Interactive Streamlit movie recommendation demo."""
from pathlib import Path
import io
import hashlib
import streamlit as st
from cine_suggest import CatalogRecommender, load_catalog

ROOT = Path(__file__).resolve().parent
DEMO = ROOT / "data" / "demo"

st.set_page_config(page_title="Cine-Suggest", page_icon="🎞️", layout="wide")
def build_catalog(movies_bytes: bytes, tags_bytes: bytes | None):
    # Keep one index in this browser session; do not globally cache uploaded files.
    key = (hashlib.sha256(movies_bytes).hexdigest(),
           hashlib.sha256(tags_bytes).hexdigest() if tags_bytes is not None else None)
    if st.session_state.get("catalog_key") != key:
        tags = io.BytesIO(tags_bytes) if tags_bytes is not None else None
        with st.spinner("Building the sparse movie index…"):
            st.session_state["catalog_model"] = CatalogRecommender(load_catalog(io.BytesIO(movies_bytes), tags))
        st.session_state["catalog_key"] = key
        st.session_state["favorite_ids"] = []
    return st.session_state["catalog_model"]

with st.sidebar:
    st.title("Cine-Suggest")
    st.caption("A content-based movie discovery tool")
    source = st.radio("Catalog", ["Demo catalog", "Upload MovieLens CSVs"])
    movie_file = tag_file = None
    if source == "Upload MovieLens CSVs":
        movie_file = st.file_uploader("movies.csv", type="csv")
        tag_file = st.file_uploader("tags.csv (optional)", type="csv")
        st.caption("Files stay in this running app session. Use datasets you are authorized to use.")

st.title("Find your next film")
st.write("Select movies you like. Explore related titles ranked by genre and optional tag similarity.")
if source == "Upload MovieLens CSVs" and movie_file is None:
    st.info("Upload a movie catalog to get started. Required columns: movieId, title, genres.")
    st.stop()
try:
    movies_bytes = (DEMO / "movies.csv").read_bytes() if movie_file is None else movie_file.getvalue()
    tags_bytes = (DEMO / "tags.csv").read_bytes() if source == "Demo catalog" else tag_file.getvalue() if tag_file else None
    rec = build_catalog(movies_bytes, tags_bytes)
except (ValueError, OSError, TypeError) as exc:
    st.error(f"Unable to load catalog: {exc}")
    st.stop()

st.caption(f"{len(rec.catalog):,} films · {len(rec.genres)} genres · local content similarity")
if source == "Demo catalog":
    st.info("Small curated film catalog for demonstration. It is not the full MovieLens dataset.")

with st.sidebar:
    st.subheader("Your preferences")
    query = st.text_input("Find movies by title", placeholder="For example, Arrival")
    candidates = rec.search(query)
    # Preserve selected IDs while narrowing the picker search results.
    known = set(rec.catalog["movieId"])
    chosen = [mid for mid in st.session_state.get("favorite_ids", []) if mid in known]
    if chosen != st.session_state.get("favorite_ids", []):
        st.session_state["favorite_ids"] = chosen
    options = list(dict.fromkeys(chosen + candidates["movieId"].head(300).tolist()))
    if len(candidates) > 300:
        st.caption("Showing the first 300 matches in the picker; narrow the title search.")
    favorites = st.multiselect("Favorite films", options, key="favorite_ids", format_func=rec.make_label,
                              placeholder="Select one or more films")
    genre = st.selectbox("Recommendation genre", ["All genres", *rec.genres])
    limit = st.slider("Number of suggestions", min_value=3, max_value=20, value=6)

if not favorites:
    st.subheader("Choose your favorites")
    # A compact browsable catalog is useful before the user makes selections.
    st.dataframe(candidates[["title", "genres"]].head(30), hide_index=True, use_container_width=True)
    st.caption("Search and select titles using the sidebar. No account or rating history is needed.")
else:
    suggestions = rec.recommend(favorites, k=limit, genre=None if genre == "All genres" else genre)
    st.subheader("Recommended for you")
    st.caption("The score measures similarity to your selected films, not predicted star ratings or accuracy.")
    if not suggestions:
        st.warning("No related movies match the selected filter. Try another genre or add more favorites.")
    for start in range(0, len(suggestions), 2):
        cols = st.columns(2, gap="medium")
        for col, item in zip(cols, suggestions[start:start+2]):
            with col:
                with st.container(border=True):
                    st.subheader(item.title)
                    st.caption(" · ".join(item.genres) or "Genre not provided")
                    st.progress(item.score, text=f"Cosine similarity: {item.score:.3f}")
                    reasons = []
                    if item.shared_genres:
                        reasons.append("Shared genres: " + ", ".join(item.shared_genres))
                    if item.shared_terms:
                        reasons.append("Related tags: " + ", ".join(item.shared_terms))
                    st.write("  •  ".join(reasons) or "Related catalog features.")
    if suggestions:
        import pandas as pd
        def spreadsheet_safe(value):
            text = str(value)
            return "\u0027" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text
        export = pd.DataFrame([{"movieId": spreadsheet_safe(item.movie_id), "title": spreadsheet_safe(item.title),
                                "genres": spreadsheet_safe("|".join(item.genres)), "similarity": item.score}
                               for item in suggestions]).to_csv(index=False)
        st.download_button("Download suggestions (CSV)", export, "cine_suggest_recommendations.csv", "text/csv")
