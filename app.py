"""Step 1: Florida county map of HIV viral suppression."""
import json
from urllib.request import urlopen

import pandas as pd
import plotly.express as px
import streamlit as st

GEOJSON_URL = "https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json"


@st.cache_data
def load_data():
    # FIPS codes are identifiers, so read them as text.
    return pd.read_csv("data/florida_hiv_continuum.csv", dtype={"fips": str})


@st.cache_data
def load_florida_geojson():
    with urlopen(GEOJSON_URL) as response:
        counties = json.load(response)
    counties["features"] = [f for f in counties["features"] if f["id"].startswith("12")]
    return counties


st.title("Florida HIV Viral Suppression Explorer")
data = load_data()
year = st.selectbox("Year", sorted(data["year"].unique(), reverse=True))
selected = data[data["year"] == year]

fig = px.choropleth(
    selected, geojson=load_florida_geojson(), locations="fips",
    color="pct_suppressed", hover_name="county",
    hover_data={"fips": False, "pwh": ":,", "suppressed": ":,"},
    color_continuous_scale="Blues",
    labels={"pct_suppressed": "% suppressed", "pwh": "People with HIV", "suppressed": "Suppressed"},
)
fig.update_geos(fitbounds="locations", visible=False)
st.plotly_chart(fig)

if year in (2020, 2021):
    st.warning("The source advises caution with 2020-2021 data because of COVID-19.")
st.caption("Counties with few people with HIV have unstable percentages. "
           "Source: Florida Department of Health, Integrated Epidemiological Profile, data as of 6/30/2025.")
