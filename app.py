"""Florida HIV viral suppression explorer: ask a question, or browse the map."""
import json
import os
from pathlib import Path
from urllib.request import urlopen

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv
from openai import OpenAIError

from assistant import answer

load_dotenv(Path(__file__).with_name(".env"))  # puts OPENAI_API_KEY from .env into the environment

GEOJSON_URL = "https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json"
EXAMPLE = "Is viral suppression in Miami-Dade lower than in the rest of Florida?"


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


def make_map(data, year, highlight=()):
    selected = data[data["year"] == year]
    geojson = load_florida_geojson()
    fig = px.choropleth(
        selected, geojson=geojson, locations="fips",
        color="pct_suppressed", hover_name="county",
        hover_data={"fips": False, "pwh": ":,", "suppressed": ":,"},
        color_continuous_scale="Blues",
        labels={"pct_suppressed": "% suppressed", "pwh": "People with HIV", "suppressed": "Suppressed"},
    )
    outlined = selected[selected["county"].isin(highlight)]
    if len(outlined):
        # Transparent layer with a thick border on the counties the answer is about.
        fig.add_trace(go.Choropleth(
            geojson=geojson, locations=outlined["fips"], z=[0] * len(outlined),
            colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]], showscale=False,
            marker_line_color="#d62728", marker_line_width=3, hoverinfo="skip",
        ))
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(title=f"Viral suppression by county, {year}", margin={"l": 0, "r": 0, "t": 40, "b": 0})
    return fig


def summarize_call(call):
    """One readable line per tool call: what was called, and the key numbers back."""
    args = ", ".join(f"{k}={v}" for k, v in call["args"].items())
    line = f"`{call['tool']}({args})`"
    r = call["result"]
    if "error" in r:
        return f"{line}  \n→ error: {r['error']}"
    if "difference" in r:
        lo, hi = r["ci_95"]
        return (f"{line}  \n→ {100 * r['group_a']['rate']:.1f}% vs {100 * r['group_b']['rate']:.1f}%, "
                f"difference {100 * r['difference']:.1f} pp (95% CI {100 * lo:.1f} to {100 * hi:.1f}), "
                f"z = {r['z']:.1f}, p = {r['p_value']:.1g}")
    return f"{line}  \n→ map shown"


def show_turn(turn, n):
    # n numbers the turn, so the same map can appear in several answers.
    with st.chat_message(turn["role"]):
        st.markdown(turn["content"])
        if turn["role"] == "user":
            return
        left, right = st.columns([3, 2])
        with left:
            for i, m in enumerate(turn.get("maps", [])):
                st.plotly_chart(make_map(data, m["year"], m["highlight"]), key=f"map-{n}-{i}")
        with right:
            if turn.get("log"):
                st.markdown("**Tool calls behind this answer**")
                for call in turn["log"]:
                    st.markdown(summarize_call(call))
                with st.expander("Raw tool results (JSON)"):
                    st.json(turn["log"])


st.set_page_config(page_title="Florida HIV Explorer", layout="wide")
st.title("Florida HIV Viral Suppression Explorer")
data = load_data()

tab_ask, tab_map = st.tabs(["Ask a question", "Browse the map"])

with tab_ask:
    st.caption(f'Try: "{EXAMPLE}"')
    if "turns" not in st.session_state:
        st.session_state.turns = []
    for n, turn in enumerate(st.session_state.turns):
        show_turn(turn, n)

    question = st.chat_input("Ask about viral suppression in Florida counties")
    if question and not os.getenv("OPENAI_API_KEY"):
        st.error("Add OPENAI_API_KEY to a .env file to ask questions.")
    elif question:
        user_turn = {"role": "user", "content": question}
        n = len(st.session_state.turns)
        show_turn(user_turn, n)
        # Earlier questions and answers, so follow-ups like "and in 2020?" work.
        history = [{"role": t["role"], "content": t["content"]} for t in st.session_state.turns]
        try:
            with st.spinner("Thinking..."):
                text, maps, log = answer(question, data, history)
        except OpenAIError as e:
            st.error(f"The OpenAI request failed: {e}")
        else:
            assistant_turn = {"role": "assistant", "content": text, "maps": maps, "log": log}
            show_turn(assistant_turn, n + 1)
            st.session_state.turns += [user_turn, assistant_turn]

with tab_map:
    year = st.selectbox("Year", sorted(data["year"].unique(), reverse=True))
    st.plotly_chart(make_map(data, year), key="browse-map")
    if year in (2020, 2021):
        st.warning("The source advises caution with 2020-2021 data because of COVID-19.")

st.caption("Counties with few people with HIV have unstable percentages. "
           "Source: Florida Department of Health, Integrated Epidemiological Profile, data as of 6/30/2025.")
