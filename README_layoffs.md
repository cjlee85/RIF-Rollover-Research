# Do Mass Layoffs Predict Rollover Search Interest?

**Live demo:** _add your Streamlit Cloud link here once deployed_

A small research project testing whether state-level mass layoffs (WARN Act filings) predict a rise in "401k rollover" search interest in the following weeks.

## The hypothesis

The 401k rollover lead-generation market is underserved compared to life insurance leads, despite job loss being a clear, time-sensitive trigger event for rollover decisions. I wanted to test, using only public data, whether a real, detectable signal exists between mass layoffs and rollover-related search behavior — before any product or business idea gets built on top of that assumption.

## What it does

```
WARN Act notices (public record) ──┐
                                     ├──► merge by state + week ──► lag correlation test
Google Trends "401k rollover" ──────┘
```

- Pulls WARN Act layoff notices via [warn-scraper](https://github.com/biglocalnews/warn-scraper) (Stanford Big Local News)
- Pulls "401k rollover" search interest by state via Google Trends
- Aggregates both to weekly totals per state
- Tests correlation between layoff volume and search interest at 0–4 week lags

## What I found

**No meaningful relationship**, at least at the state level, with the data available so far.

```
All weeks (including zero-layoff weeks):   correlation 0.26–0.42
Real layoff weeks only:                     correlation -0.08 to 0.15
```

The first result looked promising — until I noticed it was being driven by the contrast between zero-layoff and non-zero weeks, not by the actual relationship between layoff *size* and search interest. Once I isolated only the weeks with real layoff activity, the apparent signal disappeared (n=18-20 weeks, single state).

## Why this might be a real null result, not just a small sample

- State-level layoff totals may be the wrong unit of analysis — an individual's decision to search for rollover help tracks *their own* job loss, not their state's aggregate layoff volume that week
- One state, one year of overlapping data is a small sample for a noisy behavioral signal
- WARN notices cover layoffs of 50+ employees — many job losses relevant to rollovers (smaller layoffs, individual terminations) aren't captured by this data source at all

## What I'd test next

- County-level aggregation instead of state-level (the WARN data includes county; may be a tighter match to local search behavior)
- More states and a longer time window to increase sample size
- A different public proxy entirely — e.g., unemployment insurance claims, which are individual-level rather than employer-filed

## Tech stack

Python (pandas, requests), warn-scraper, pytrends (Google Trends API), matplotlib, Streamlit

## Running it locally

```bash
pip install warn-scraper pytrends pandas matplotlib streamlit

python 01_get_warn_data.py
python 02_get_search_trends.py
python 03_analyze_lag.py
streamlit run app.py
```
