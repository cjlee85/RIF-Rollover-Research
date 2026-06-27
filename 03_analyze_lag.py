"""
Step 3: Combine WARN layoff data with search trend data, by state and week.
Tests whether layoff spikes predict a rise in rollover-related search
interest a few weeks later.

Install first:
    pip install pandas matplotlib

Run:
    python 03_analyze_lag.py
"""

import pandas as pd
import matplotlib.pyplot as plt

warn_df = pd.read_csv("warn_notices.csv")
trends_df = pd.read_csv("search_trends.csv")

print("WARN columns:", list(warn_df.columns))
print("Trends columns:", list(trends_df.columns))

# Different states' scrapers produce different column names (confirmed:
# TX uses NOTICE_DATE/TOTAL_LAYOFF_NUMBER, OH uses a completely different
# schema like "Date of WARN Notice "/"Number of Affected Workers "). Mixing
# states with different schemas in one CSV means some columns only exist
# for SOME rows. Rather than fight every state's format, we filter down to
# just the rows that actually have our target columns populated.
DATE_COL = "NOTICE_DATE"
WORKERS_COL = "TOTAL_LAYOFF_NUMBER"

if DATE_COL not in warn_df.columns:
    raise SystemExit(
        f"\n'{DATE_COL}' isn't in this data at all. Available columns:\n"
        f"{list(warn_df.columns)}\n\n"
        "This usually means warn_notices.csv currently only has states "
        "with a different schema (like OH). For now, re-run 01_get_warn_data.py "
        "with STATES limited to ones using the standard schema, e.g. just "
        "['TX', 'FL', 'NY'], and avoid mixing in OH/GA until we add a "
        "schema-mapping step for those."
    )

# Keep only rows where our target columns actually have data -
# this naturally drops any rows from a mismatched schema (like OH's)
warn_df = warn_df.dropna(subset=[DATE_COL, WORKERS_COL], how="any")
print(f"\nUsable WARN rows after filtering to consistent schema: {len(warn_df)}")

# DEBUG: check what's actually in the workers column before we trust it
print(f"\nDEBUG - {WORKERS_COL} dtype: {warn_df[WORKERS_COL].dtype}")
print(f"DEBUG - sample values: {warn_df[WORKERS_COL].head(10).tolist()}")

# Force this column to be numeric. It's likely being read as text (object
# dtype) because of stray characters, commas-as-thousands-separators, or
# blank strings mixed in - which would make .sum() silently produce 0 or
# behave unpredictably instead of actually adding up worker counts.
warn_df[WORKERS_COL] = (
    warn_df[WORKERS_COL]
    .astype(str)
    .str.replace(",", "", regex=False)   # strip thousands separators like "1,200"
    .str.extract(r"(\d+)")[0]             # pull out the first number found in the string
)
warn_df[WORKERS_COL] = pd.to_numeric(warn_df[WORKERS_COL], errors="coerce")
warn_df = warn_df.dropna(subset=[WORKERS_COL])
print(f"DEBUG - after numeric conversion, sample values: {warn_df[WORKERS_COL].head(10).tolist()}")
print(f"DEBUG - total workers laid off across dataset: {warn_df[WORKERS_COL].sum()}")

warn_df[DATE_COL] = pd.to_datetime(warn_df[DATE_COL], errors="coerce")
warn_df = warn_df.dropna(subset=[DATE_COL])

print(f"\nDEBUG - WARN date range: {warn_df[DATE_COL].min()} to {warn_df[DATE_COL].max()}")
print(f"DEBUG - rows with workers > 0: {(warn_df[WORKERS_COL] > 0).sum()} out of {len(warn_df)}")

# Aggregate WARN notices to weekly totals per state
warn_df["week"] = warn_df[DATE_COL].dt.to_period("W").dt.start_time
weekly_layoffs = (
    warn_df.groupby(["state", "week"])[WORKERS_COL]
    .sum()
    .reset_index()
    .rename(columns={WORKERS_COL: "workers_laid_off"})
)

trends_df["date"] = pd.to_datetime(trends_df["date"], errors="coerce")
print(f"DEBUG - Trends date range: {trends_df['date'].min()} to {trends_df['date'].max()}")
trends_df["week"] = trends_df["date"].dt.to_period("W").dt.start_time

# Average the rollover-related keywords into one combined interest score
keyword_cols = [c for c in trends_df.columns if "401k" in c.lower() or "rollover" in c.lower() or "ira" in c.lower()]
trends_df["rollover_interest"] = trends_df[keyword_cols].mean(axis=1)

weekly_trends = trends_df.groupby(["state", "week"])["rollover_interest"].mean().reset_index()

# ---- Merge and test different lag windows ----
# IMPORTANT: use "inner" merge logic on STATE first - we only want states
# where we actually pulled real WARN data. An outer merge would silently
# fill in 0 layoffs for states we never collected (like CA, NY, etc if
# only TX succeeded), which would corrupt the correlation with fake zeros.
states_with_warn_data = set(weekly_layoffs["state"].unique())
print(f"\nStates with real WARN data: {sorted(states_with_warn_data)}")

weekly_trends_filtered = weekly_trends[weekly_trends["state"].isin(states_with_warn_data)]

merged = pd.merge(weekly_layoffs, weekly_trends_filtered, on=["state", "week"], how="outer")
merged = merged.sort_values(["state", "week"])

# Now it's safe to fill NaN with 0 - these are weeks within a state we DO
# have WARN data for, just weeks with no notices filed, which genuinely is 0.
merged["workers_laid_off"] = merged["workers_laid_off"].fillna(0)
merged = merged.dropna(subset=["rollover_interest"])

print(f"\nMerged dataset: {len(merged)} state-week rows")
weeks_with_layoffs = merged[merged["workers_laid_off"] > 0]
print(f"Of those, {len(weeks_with_layoffs)} weeks had real layoff activity (>0 workers)")
print("\nThe weeks that actually matter for this analysis:")
print(weeks_with_layoffs.to_string())

merged.to_csv("merged_layoffs_trends.csv", index=False)

# Test correlation at different lags (0, 1, 2, 3, 4 weeks)
print("\n--- Testing lag relationship: layoffs predicting LATER rollover search interest ---")
print("(using ALL weeks, including zero-layoff weeks - this can be misleading,")
print(" see the second test below for the more honest version)")
for lag in range(0, 5):
    merged_lagged = merged.copy()
    merged_lagged["rollover_interest_future"] = (
        merged_lagged.groupby("state")["rollover_interest"].shift(-lag)
    )
    valid = merged_lagged.dropna(subset=["rollover_interest_future"])
    if len(valid) > 5:
        corr = valid["workers_laid_off"].corr(valid["rollover_interest_future"])
        print(f"  Lag {lag} week(s): correlation = {corr:.3f}  (n={len(valid)})")
    else:
        print(f"  Lag {lag} week(s): not enough overlapping data yet")

# ---- The more honest version: only weeks with REAL layoff activity ----
# Including 33 zero-layoff weeks alongside 20 real ones can produce a
# correlation that looks meaningful just from the zero/nonzero contrast,
# even if the actual NUMBERS don't move together when layoffs happen.
print("\n--- Same test, but ONLY using weeks with real layoff activity (>0) ---")
print("(this is the more honest test of the actual hypothesis)")
nonzero_only = merged[merged["workers_laid_off"] > 0].copy()
for lag in range(0, 3):
    lagged = nonzero_only.copy()
    lagged["rollover_interest_future"] = (
        lagged.groupby("state")["rollover_interest"].shift(-lag)
    )
    valid = lagged.dropna(subset=["rollover_interest_future"])
    if len(valid) > 5:
        corr = valid["workers_laid_off"].corr(valid["rollover_interest_future"])
        print(f"  Lag {lag} week(s): correlation = {corr:.3f}  (n={len(valid)})")
    else:
        print(f"  Lag {lag} week(s): not enough real-layoff weeks yet (n={len(valid)})")

# ---- Plot one state as an example ----
example_state = merged["state"].iloc[0] if len(merged) > 0 else None
if example_state:
    state_data = merged[merged["state"] == example_state].sort_values("week")

    fig, ax1 = plt.subplots(figsize=(10, 5))
    ax1.bar(state_data["week"], state_data["workers_laid_off"], alpha=0.4, color="tab:red", label="Workers Laid Off")
    ax1.set_ylabel("Workers Laid Off (WARN notices)", color="tab:red")

    ax2 = ax1.twinx()
    ax2.plot(state_data["week"], state_data["rollover_interest"], color="tab:blue", marker="o", label="Rollover Search Interest")
    ax2.set_ylabel("Rollover Search Interest (Google Trends)", color="tab:blue")

    plt.title(f"{example_state}: Layoffs vs Rollover Search Interest Over Time")
    fig.tight_layout()
    plt.savefig("layoffs_vs_search_example.png")
    print(f"\nSaved example chart for {example_state} to layoffs_vs_search_example.png")
