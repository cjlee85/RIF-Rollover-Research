"""
Step 2: Pull Google Trends data for "401k rollover" and related searches,
by state, over time.

Install first:
    pip install pytrends pandas

Run:
    python 02_get_search_trends.py
"""

import pandas as pd
from pytrends.request import TrendReq
import time

# ---- CONFIG ----
KEYWORDS = ["401k rollover", "what to do with old 401k", "ira rollover"]
STATES = ["CA", "TX", "FL", "NY", "WA", "OH", "PA", "IL", "GA", "CO"]
TIMEFRAME = "today 12-m"   # last 12 months
OUTPUT_FILE = "search_trends.csv"
# -----------------

# Map 2-letter state codes to Google Trends region codes (US-XX format)
STATE_TO_GEO = {s: f"US-{s}" for s in STATES}

pytrends = TrendReq(hl="en-US", tz=360)
all_rows = []

for state, geo in STATE_TO_GEO.items():
    print(f"\nPulling search trends for {state}...")
    try:
        pytrends.build_payload(KEYWORDS, timeframe=TIMEFRAME, geo=geo)
        df = pytrends.interest_over_time()

        if df.empty:
            print(f"  No data returned for {state} (may have too little search volume)")
            continue

        df = df.reset_index()
        df["state"] = state
        all_rows.append(df)
        print(f"  Got {len(df)} weeks of data")

        # Google Trends rate-limits aggressively - pace requests
        time.sleep(2)

    except Exception as e:
        print(f"  Error for {state}: {e}")
        print("  Waiting 10s before continuing (likely rate limit)...")
        time.sleep(10)

if all_rows:
    combined = pd.concat(all_rows, ignore_index=True)
    combined.to_csv(OUTPUT_FILE, index=False)
    print(f"\nSaved search trend data to {OUTPUT_FILE}")
    print(combined.head())
else:
    print("\nNo data pulled - Google Trends may be rate limiting. Try fewer "
          "states or wait a few minutes and re-run.")
