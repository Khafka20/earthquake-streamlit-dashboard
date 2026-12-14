import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# --- Page Config ---
st.set_page_config(
    page_title="Earthquake Monitoring",
    page_icon="🌍",
    layout="wide",
)

st.title("🌍 Global Earthquake Monitoring Dashboard")
st.caption("Pipeline: USGS API → PySpark (Google Colab) → Supabase PostgreSQL → Streamlit Cloud")


# --- Database Connection & Data Loading ---
@st.cache_resource
def get_engine():
    cfg = st.secrets["database"]
    url = URL.create(
        drivername="postgresql+psycopg2",
        username=cfg["user"],
        password=cfg["password"],
        host=cfg["host"],
        port=int(cfg["port"]),
        database=cfg["dbname"],
        query={"sslmode": "require"},
    )
    return create_engine(url, pool_pre_ping=True)


@st.cache_data(ttl=60)
def load_data():
    engine = get_engine()
    with engine.connect() as conn:
        df_clean = pd.read_sql(
            text("SELECT * FROM public.earthquakes_clean ORDER BY event_time DESC"),
            conn,
        )
        df_summary = pd.read_sql(
            text("SELECT * FROM public.earthquakes_summary ORDER BY total_events DESC"),
            conn,
        )
    return df_clean, df_summary


# --- Sidebar Controls ---
with st.sidebar:
    st.header("Filter Data")
    min_mag = st.slider("Minimum Magnitude", 0.0, 8.0, 2.0, 0.5)
    search_place = st.text_input("Search Location (e.g., Alaska, Japan)")
    st.divider()
    if st.button("🔄 Refresh Data from Supabase", use_container_width=True):
        st.cache_data.clear()

df_clean, df_summary = load_data()

# --- Apply Filters ---
filtered = df_clean[df_clean["magnitude"] >= min_mag].copy()
if search_place:
    filtered = filtered[
        filtered["place"].str.contains(search_place, case=False, na=False)
    ]

# --- KPI Metrics ---
has_data = len(filtered) > 0
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Events", len(filtered))
c2.metric("Average Magnitude", f"{filtered['magnitude'].mean():.2f}" if has_data else "0.00")
c3.metric("Max Magnitude", f"{filtered['magnitude'].max():.2f}" if has_data else "0.00")
c4.metric("Tsunami Alerts", int(filtered["tsunami"].fillna(0).sum()) if has_data else 0)

st.divider()

# --- Charts & Map ---
col_left, col_right = st.columns([1, 1.3])

with col_left:
    st.subheader("Events by Magnitude Category")
    fig_bar = px.bar(
        df_summary,
        x="magnitude_category",
        y="total_events",
        color="magnitude_category",
        text="total_events",
        labels={
            "magnitude_category": "Category",
            "total_events": "Total Events",
        },
    )
    fig_bar.update_layout(showlegend=False)
    st.plotly_chart(fig_bar, use_container_width=True)

with col_right:
    st.subheader("Earthquake Epicenter Map")
    if has_data:
        map_data = filtered.rename(columns={"latitude": "lat", "longitude": "lon"})
        st.map(map_data)
    else:
        st.info("No earthquake data matches the current filter.")

st.divider()

# --- Data Table ---
st.subheader("Cleaned Earthquake Records")
st.dataframe(filtered, use_container_width=True)
