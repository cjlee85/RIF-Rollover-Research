"""
Step 1: Pull WARN Act layoff notices (public record).

WARN notices are filed when companies plan layoffs of 50+ employees.
This is the trigger event we're testing: does a wave of layoffs in a
state predict a rise in "401k rollover" search interest a few weeks later?

Install first:
    pip install warn-scraper pandas

warn-scraper is a COMMAND LINE tool, not a Python import library - it
doesn't expose scrape()/transform() as functions you import. This script
calls it as a subprocess instead, then reads the CSVs it produces.

Built/maintained by Stanford's Big Local News program:
https://github.com/biglocalnews/warn-scraper

Run:
    python 01_get_warn_data.py
"""

import subprocess
import pandas as pd
import os
import sys
from pathlib import Path

# ---- Diagnostic check before doing anything else ----
def find_warn_scraper_command():
    """Find the warn-scraper executable, even if it's not on PATH."""
    # First try: maybe it IS on PATH after all
    import shutil
    found = shutil.which("warn-scraper")
    if found:
        return [found]

    # Second try: it's installed in the same Python's Scripts folder,
    # just not on PATH. This is the most common Windows situation.
    scripts_dir = Path(sys.executable).parent / "Scripts"
    candidate = scripts_dir / "warn-scraper.exe"
    if candidate.exists():
        return [str(candidate)]

    # Third try: run it as a module through the interpreter directly,
    # using the actual entry point name some versions expose
    return [sys.executable, "-m", "warn.cli"]


WARN_CMD = find_warn_scraper_command()
print(f"Using command: {' '.join(WARN_CMD)}\n")

print("Checking warn-scraper installation...")
check = subprocess.run(WARN_CMD + ["--help"], capture_output=True, text=True)
if check.returncode != 0:
    print("\n!!! warn-scraper still couldn't run !!!")
    print(check.stderr[-800:])
    print(
        "\nLet's find it manually. Run this command yourself and paste the output:\n\n"
        f"  {sys.executable} -m pip show -f warn-scraper\n\n"
        "Look for a line ending in '...Scripts\\warn-scraper.exe' or similar -\n"
        "that full path is what we need to call directly."
    )
    sys.exit(1)
else:
    print("warn-scraper is working. Proceeding...\n")
# ---------------------------------------------------

# ---- CONFIG ----
STATES = ["TX", "FL", "NY", "OH", "GA"]   # TX confirmed working - adding a few more high-population states
OUTPUT_FILE = "warn_notices.csv"
DATA_DIR = Path("./warn_data")
CACHE_DIR = Path("./warn_cache")
# -----------------

DATA_DIR.mkdir(exist_ok=True)
CACHE_DIR.mkdir(exist_ok=True)

all_notices = []

for state in STATES:
    print(f"\nPulling WARN notices for {state}...")
    try:
        # Calls warn-scraper as a command line tool, same as typing
        # `python -m warn CA --data-dir ./warn_data --cache-dir ./warn_cache`
        result = subprocess.run(
            WARN_CMD + [state,
             "--data-dir", str(DATA_DIR),
             "--cache-dir", str(CACHE_DIR)],
            capture_output=True, text=True, timeout=120
        )

        if result.returncode != 0:
            print(f"  Scraper reported an issue for {state}:")
            print(f"  {result.stderr[-500:]}")  # last 500 chars of error, full trace is usually long
            continue

        # The scraper writes a CSV named after the lowercase state code
        expected_csv = DATA_DIR / f"{state.lower()}.csv"
        if expected_csv.exists():
            try:
                df = pd.read_csv(expected_csv)
            except pd.errors.ParserError as e:
                print(f"  CSV has malformed rows ({e}), retrying with tolerant parser...")
                # on_bad_lines="skip" drops broken rows instead of crashing entirely.
                # We lose a few rows but keep the rest - acceptable for this analysis.
                df = pd.read_csv(expected_csv, on_bad_lines="skip", engine="python")
                print(f"  Recovered {len(df)} usable rows after skipping bad lines")

            df["state"] = state
            all_notices.append(df)
            print(f"  Got {len(df)} notices for {state}")
        else:
            print(f"  No output file found for {state} at {expected_csv}")

    except subprocess.TimeoutExpired:
        print(f"  Timed out pulling {state} - some state sites are slow, try again separately")
    except Exception as e:
        print(f"  Could not pull {state}: {e}")

if all_notices:
    combined = pd.concat(all_notices, ignore_index=True)
    combined.to_csv(OUTPUT_FILE, index=False)
    print(f"\nSaved {len(combined)} total WARN notices to {OUTPUT_FILE}")
    print("\nColumns available:", list(combined.columns))
    print("\nSample rows:")
    print(combined.head())
else:
    print("\nNo data pulled - see errors above. Some states use PDFs or require "
          "a browser driver (Selenium) and may fail on first try. Try running "
          "a single reliable state first, e.g. change STATES to just ['CO'].")

