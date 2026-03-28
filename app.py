
import requests
import streamlit as st

# =============================
# CONFIG
# =============================
API_BASE = "http://127.0.0.1:8000/"
TMDB_IMG = "https://image.tmdb.org/t/p/w500"

st.set_page_config(page_title="Movie Recommender", page_icon="🎬", layout="wide")

# =============================
# STYLES
# =============================
st.markdown(
"""
<style>
.block-container { padding-top: 1rem; padding-bottom: 2rem; max-width: 1400px; }
.small-muted { color:#6b7280; font-size: 0.92rem; }
.movie-title { font-size: 0.9rem; line-height: 1.15rem; height: 2.3rem; overflow: hidden; }
.card { border: 1px solid rgba(0,0,0,0.08); border-radius: 16px; padding: 14px; background: rgba(255,255,255,0.7); }
</style>
""",
unsafe_allow_html=True,
)

# =============================
# SESSION STATE
# =============================
if "view" not in st.session_state:
    st.session_state.view = "home"

if "selected_tmdb_id" not in st.session_state:
    st.session_state.selected_tmdb_id = None


def goto_home():
    st.session_state.view = "home"
    st.rerun()


def goto_details(tmdb_id):
    st.session_state.view = "details"
    st.session_state.selected_tmdb_id = tmdb_id
    st.rerun()


# =============================
# API
# =============================
@st.cache_data(ttl=30)
def api_get_json(path, params=None):
    try:
        r = requests.get(f"{API_BASE}{path}", params=params, timeout=20)

        if r.status_code >= 400:
            return None, f"HTTP {r.status_code}"

        return r.json(), None

    except Exception as e:
        return None, str(e)


# =============================
# POSTER GRID
# =============================
def poster_grid(cards, cols=6, key_prefix="grid"):

    if not cards:
        st.info("No movies found")
        return

    rows = (len(cards) + cols - 1) // cols
    idx = 0

    for r in range(rows):

        colset = st.columns(cols)

        for c in range(cols):

            if idx >= len(cards):
                break

            m = cards[idx]
            idx += 1

            tmdb_id = m.get("tmdb_id")
            title = m.get("title", "Untitled")
            poster = m.get("poster_url")

            with colset[c]:

                if poster:
                    st.image(poster, use_container_width=True)
                else:
                    st.write("🖼️ No poster")

                if st.button("Open", key=f"{key_prefix}_{r}_{c}_{idx}"):

                    if tmdb_id:
                        goto_details(tmdb_id)

                st.markdown(
                    f"<div class='movie-title'>{title}</div>",
                    unsafe_allow_html=True
                )


# =============================
# SIDEBAR
# =============================
with st.sidebar:

    st.markdown("## 🎬 Menu")

    if st.button("🏠 Home"):
        goto_home()

    st.markdown("---")

    home_category = st.selectbox(
        "Category",
        ["trending", "popular", "top_rated", "now_playing", "upcoming"],
        index=0,
    )

    grid_cols = st.slider("Grid columns", 4, 8, 6)


# =============================
# HEADER
# =============================
st.title("🎬 Movie Recommender")

st.markdown(
"<div class='small-muted'>Search movies and get recommendations</div>",
unsafe_allow_html=True,
)

st.divider()


# ==========================================================
# HOME
# ==========================================================
if st.session_state.view == "home":

    typed = st.text_input(
        "Search Movie",
        placeholder="Type movie name like: batman, avengers..."
    )

    st.divider()

    # =============================
    # SEARCH MODE
    # =============================
    if typed:

        data, err = api_get_json(
            "/tmdb/search",
            params={"query": typed}
        )

        if err or not data:

            st.error("Search failed")

        else:

            cards = []

            if isinstance(data, dict) and "results" in data:

                for m in data["results"][:24]:

                    poster = None
                    if m.get("poster_path"):
                        poster = TMDB_IMG + m["poster_path"]

                    cards.append(
                        {
                            "tmdb_id": m["id"],
                            "title": m["title"],
                            "poster_url": poster
                        }
                    )

            elif isinstance(data, list):

                cards = data[:24]

            st.markdown("### Results")

            poster_grid(cards, cols=grid_cols, key_prefix="search")

        st.stop()

    # =============================
    # HOME FEED
    # =============================
    st.markdown(f"### {home_category.title()} Movies")

    cards, err = api_get_json(
        "/home",
        params={
            "category": home_category,
            "limit": 24
        }
    )

    if err or not cards:

        st.error("Failed to load movies")

    else:

        poster_grid(cards, cols=grid_cols, key_prefix="home")


# ==========================================================
# DETAILS
# ==========================================================
elif st.session_state.view == "details":

    tmdb_id = st.session_state.selected_tmdb_id

    if not tmdb_id:

        st.warning("No movie selected")

        if st.button("Back"):
            goto_home()

        st.stop()

    a, b = st.columns([3, 1])

    with a:
        st.markdown("### Movie Details")

    with b:
        if st.button("← Back"):
            goto_home()

    data, err = api_get_json(f"/movie/id/{tmdb_id}")

    if err or not data:

        st.error("Failed to load details")

        st.stop()

    left, right = st.columns([1, 2])

    with left:

        if data.get("poster_url"):
            st.image(data["poster_url"], use_container_width=True)

    with right:

        st.markdown(f"## {data.get('title')}")

        st.markdown(
            f"**Release:** {data.get('release_date','-')}"
        )

        genres = ", ".join(
            [g["name"] for g in data.get("genres", [])]
        )

        st.markdown(
            f"**Genres:** {genres}"
        )

        st.markdown("---")

        st.write(data.get("overview"))

    if data.get("backdrop_url"):

        st.image(
            data["backdrop_url"],
            use_container_width=True
        )

    st.divider()

    st.markdown("### Recommendations")

    title = data.get("title")

    if title:

        bundle, err = api_get_json(
            "/movie/search",
            params={
                "query": title,
                "tfidf_top_n": 12,
                "genre_limit": 12
            }
        )

        if bundle:

            st.markdown("#### Similar Movies")

            tfidf_cards = []

            for x in bundle.get("tfidf_recommendations", []):

                tmdb = x.get("tmdb")

                if tmdb:

                    tfidf_cards.append(
                        {
                            "tmdb_id": tmdb["tmdb_id"],
                            "title": tmdb["title"],
                            "poster_url": tmdb["poster_url"]
                        }
                    )

            poster_grid(tfidf_cards, cols=grid_cols, key_prefix="tfidf")

            st.markdown("#### Genre Based")

            poster_grid(
                bundle.get("genre_recommendations", []),
                cols=grid_cols,
                key_prefix="genre"
            )

        else:

            st.info("No recommendations available")
