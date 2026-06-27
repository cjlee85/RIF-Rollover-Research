"""
Streamlit display - Layoffs vs Rollover Search Interest

Install first:
    pip install streamlit pandas matplotlib

Run:
    streamlit run app.py

Requires merged_layoffs_trends.csv, created by running:
    01_get_warn_data.py
    02_get_search_trends.py
    03_analyze_lag.py
in that order first.
"""

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt

st.set_page_config(page_title="Layoffs vs Rollover Search", layout="wide")

st.title("📉 Do Mass Layoffs Predict Rollover Search Interest?")
st.caption(
    "Testing whether state-level WARN Act layoffs predict a rise in "
    "'401k rollover' Google search interest in the following weeks."
)

try:
    merged = pd.read_csv("merged_layoffs_trends.csv")
    merged["week"] = pd.to_datetime(merged["week"])
except FileNotFoundError:
    st.error(
        "merged_layoffs_trends.csv not found. Run 01_get_warn_data.py, "
        "02_get_search_trends.py, then 03_analyze_lag.py first."
    )
    st.stop()

states = sorted(merged["state"].unique())
selected_state = st.selectbox("State", states)
state_data = merged[merged["state"] == selected_state].sort_values("week")

nonzero = state_data[state_data["workers_laid_off"] > 0]

col1, col2, col3 = st.columns(3)
col1.metric("Total weeks of data", len(state_data))
col2.metric("Weeks with real layoffs", len(nonzero))

if len(nonzero) >= 5:
    corr_real = nonzero["workers_laid_off"].corr(nonzero["rollover_interest"])
    col3.metric("Correlation (real layoff weeks only)", f"{corr_real:.3f}")
else:
    col3.metric("Correlation (real layoff weeks only)", "Not enough data")

st.divider()

st.subheader(f"{selected_state}: Layoffs vs Search Interest Over Time")

fig, ax1 = plt.subplots(figsize=(10, 5))
color1 = "tab:red"
ax1.bar(state_data["week"], state_data["workers_laid_off"], alpha=0.4, color=color1, label="Workers Laid Off")
ax1.set_ylabel("Workers Laid Off (WARN notices)", color=color1)
ax1.tick_params(axis="y", labelcolor=color1)

ax2 = ax1.twinx()
color2 = "tab:blue"
ax2.plot(state_data["week"], state_data["rollover_interest"], color=color2, marker="o", label="Rollover Search Interest")
ax2.set_ylabel("Rollover Search Interest (Google Trends)", color=color2)
ax2.tick_params(axis="y", labelcolor=color2)

fig.tight_layout()
st.pyplot(fig)

st.divider()

st.subheader("Honest Findings")
st.markdown(
    """
**The short version: no meaningful relationship was found, at least at the state level.**

An early version of this analysis showed a correlation of 0.26–0.42 between layoffs and
search interest — but that number was misleading. It was driven by the contrast between
weeks with zero layoffs and weeks with real layoffs, not by an actual relationship between
*how many* people were laid off and search interest that week. Once the analysis was
restricted to only weeks with real layoff activity, the correlation dropped to near zero
(-0.08 to 0.15).

**Why this might be a real null result, not just a small sample:**
- State-level layoff totals may be the wrong unit — an individual's decision to search
  for rollover help likely tracks their *own* job loss, not their state's weekly total
- WARN notices only cover layoffs of 50+ employees at one employer; many job losses
  relevant to rollovers (smaller layoffs, individual terminations) aren't captured here
- One state and a relatively small number of overlapping weeks is a limited sample
  for a noisy, individual-level behavior

**What I'd test next:** county-level aggregation instead of state-level, more states,
or a different proxy entirely (e.g. unemployment insurance claims, which are
individual-level rather than employer-filed).
"""
)

st.caption("Data sources: WARN Act notices (via warn-scraper), Google Trends · Built with Python, pandas, Streamlit")
