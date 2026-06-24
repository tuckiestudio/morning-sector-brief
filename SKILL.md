---
name: morning-sector-brief
description: "Build an automated daily morning brief for any equity research coverage universe. Yahoo Finance prices + trending tickers + news searches → LLM synthesis → Discord/Telegram delivery. Self-contained, adaptable to any sector or market."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [finance, equity-research, morning-brief, cron, scheduled, market-data]
    related_skills: []
---

# Morning Sector Brief

## Overview

A **daily automated morning brief** system for sell-side equity research analysts. Runs before market open, collects overnight data, and synthesizes a scannable ~400-word brief delivered to Discord/Telegram.

**Three-layer architecture** that prevents blind spots:

```
Layer 1: STATIC PUSH (what you know to care about)
  └─ 75+ tracked tickers, 20+ sector-specific news queries, comp mapping

Layer 2: MARKET NARRATIVE PULL (what the market cared about today)
  └─ Broad "what drove the session" + "after-hours earnings" + "biggest movers" searches

Layer 3: DYNAMIC DISCOVERY (emerging interest you don't track yet)
  └─ Yahoo Finance trending tickers API — auto-fetched, filtered, priced
```

Layer 2+3 are the key innovation: they catch emergent catalysts (Micron earnings, a surprise regulatory ruling, a neocloud IPO) **without requiring you to hardcode every possible ticker**. The brief surfaces them with read-throughs to your coverage.

## When to Use

- You're a sell-side analyst who needs a pre-market scan of overnight moves
- You want comp-based read-throughs (US → AU, US → EU, etc.) every morning
- You want dynamic discovery of market-moving names outside your coverage
- You have an agent (Hermes or other) that can run cron jobs + synthesize data

**Don't use for:** Deep fundamental analysis, model building, or published notes — this is a *scan*, not a *note*. It tells you what to pay attention to, not what to think.

## How It Works

```
┌──────────────────────────────────────────────────┐
│  CRON JOB (schedule: weekday mornings)           │
│                                                  │
│  Step 1: Script runs (scripts/collect_data.py)   │
│  ┌────────────────────────────────────────────┐  │
│  │ • Yahoo Finance: 75+ quotes (parallel)     │  │
│  │ • Yahoo Trending: 15 dynamic tickers       │  │
│  │ • SearXNG: 20+ news/theme queries         │  │
│  │ • Output: ~15k chars raw markdown → stdout │  │
│  └────────────────────────────────────────────┘  │
│                    ↓                             │
│  Step 2: Script output injected into LLM prompt  │
│  ┌────────────────────────────────────────────┐  │
│  │ Agent synthesizes raw data → ~400 word     │  │
│  │ structured brief with sections:            │  │
│  │ 📊 Overnight close                         │  │
│  │ 🔥 Market Focus (emergent catalysts)       │  │
│  │ 🔍 Coverage Watch (per-stock comp linkage) │  │
│  │ 🏗️ Theme Tracker                           │  │
│  │ 📰 Headlines / 🗓️ Events / ⚡ Actions      │  │
│  └────────────────────────────────────────────┘  │
│                    ↓                             │
│  Step 3: Brief delivered to Discord/Telegram     │
└──────────────────────────────────────────────────┘
```

## Setup Guide

### 1. Customize the Coverage Universe

Edit `scripts/collect_data.py` — the `COVERAGE` dict at the top is the only thing you MUST change:

```python
COVERAGE = {
    "Your Sector": {
        "YOUR_TICKER.AX": {
            "name": "Company Name",
            "comps": [
                ("COMP_TICKER", "Comp Name", "why this comp matters"),
            ],
            "themes": ["theme 1", "theme 2", "theme 3"],
        },
    },
}
```

Then update `MARKET_SYMBOLS` to match (group comps by sector for display).

### 2. Update MARKET_SYMBOLS

The `MARKET_SYMBOLS` dict controls what prices get fetched. Categories become table headers. Add/remove symbols as needed — each entry is `(yahoo_symbol, display_ticker, display_name)`.

### 3. Update SearXNG Queries

In `main()`, edit the `queries` list. The pattern:
- **Market narrative queries** (broad, dynamic — keep these!)
- **Theme tracker queries** (your sector's structural themes)
- **Per-stock news queries** (your coverage names)
- **Calendar/events queries** (earnings, macro, broker actions)

### 4. SearXNG Setup (Optional but Recommended)

The script uses SearXNG for news searches. If you don't have SearXNG:

```bash
# Docker one-liner
docker run -d --name searxng -p 8080:8080 searxng/searxng
```

Or set `SEARXNG_URL` in the script to your instance. If SearXNG is down, the script still outputs price data — the agent falls back to `web_search`.

### 5. Configure the Cron Job

In Hermes:
```bash
hermes cron create \
  --name "Morning Sector Brief" \
  --schedule "0 21 * * 0-4" \
  --script "morning_brief/collect_data.py" \
  --deliver discord \
  --prompt-file templates/cron_prompt.md
```

The schedule `0 21 * * 0-4` = 9pm UTC = 7am AEST = before AU market open, Mon-Fri.

**For non-Hermes agents:** Run the script via cron, pipe stdout into your LLM with the prompt from `templates/cron_prompt.md`, send the output to your messaging platform.

### 6. Update the Synthesis Prompt

Edit `templates/cron_prompt.md` — replace the coverage universe, analyst name, and section structure. The prompt is the LLM's job description: it turns raw data into the brief.

## Key Design Decisions

### Why Yahoo Finance (not a paid API)?
- Free, no key needed
- v8 chart API returns actual closing prices + % changes
- Trending tickers endpoint gives dynamic discovery
- Parallel fetch of 75+ symbols in ~3 seconds
- Limitation: no intraday, no options, no fundamentals — this is a price/scan tool

### Why Three Layers?
The Micron problem: if you hardcode every ticker you care about, you miss catalysts. MU earnings (a key AI bellwether) was invisible because it wasn't in the pipeline. Layer 2 (market narrative searches) and Layer 3 (trending tickers API) catch whatever the market pivoted to overnight — without playing whack-a-mole with hardcoded names.

### Why SearXNG (not Google/Bing API)?
- Self-hosted, no API keys, no rate limits
- Aggregates multiple search engines
- JSON output is easy to parse
- Fallback: if SearXNG is down, the agent uses `web_search`

### Why Script + LLM (not pure LLM)?
The script handles **deterministic data collection** (75+ price quotes, 20+ searches) in parallel. An LLM alone would need 50+ tool calls to gather this data, burning tokens and time. The script produces ~15k chars of structured raw data; the LLM only does what it's good at: **synthesis and judgment**.

## File Structure

```
morning-sector-brief/
├── SKILL.md                          ← This file (architecture + setup guide)
├── scripts/
│   └── collect_data.py               ← Data collection script (the engine)
└── templates/
    └── cron_prompt.md                ← LLM synthesis prompt template
```

## Adapting to Other Sectors

This was built for AU TMT research. To adapt:

1. **Healthcare:** Replace COVERAGE with biotech/pharma names. Comps = FDA calendar, trial readouts, PDUFA dates. Theme tracker = drug pipeline, M&A.
2. **Energy:** Replace with oil/gas/utility names. Comps = WTI/Brent, rig counts, OPEC. Theme tracker = energy transition, grid load.
3. **US Tech:** Remove the AU/US overlay. Add US small/mid-cap names. Trending tickers becomes even more valuable.
4. **EU Financials:** Replace FX with EUR/GBP/CHF. Add ECB calendar. Comps = EU bank stress tests, regulatory capital.

The **three-layer architecture stays the same** — only the coverage universe and queries change.

## Common Pitfalls

1. **Forgetting to update the prompt when you change coverage.** The script generates the data, but the synthesis prompt tells the LLM what to do with it. If you add stocks to the script but not the prompt, they'll be ignored.

2. **SearXNG returning junk results.** SearXNG aggregates engines — quality varies. The script truncates to 200 chars per result. If results are consistently bad, check your SearXNG instance's engine config.

3. **Yahoo Finance rate limiting.** The script uses 12 parallel workers with 2 retries each. If you add 100+ tickers, you may get throttled. Solution: reduce `max_workers` or split into two runs.

4. **Trending tickers dominated by crypto/meme stocks.** The API returns what's trending — sometimes that's BTC and GME. The synthesis prompt tells the LLM to flag only relevant names. If noise is high, add a filter in `fetch_trending_quotes()` to exclude specific tickers.

5. **Timezone bugs.** The script runs in AEST but reports US market closes. The `get_us_trading_day()` function handles the offset. If you're in a different timezone, update `get_aest_date()` and the cron schedule.

## Verification Checklist

- [ ] `COVERAGE` dict updated with your stock universe + comps
- [ ] `MARKET_SYMBOLS` matches your coverage + comps + indices
- [ ] SearXNG queries updated for your sector themes
- [ ] Cron prompt updated with your analyst name + coverage list
- [ ] Cron schedule set for pre-market (your timezone)
- [ ] SearXNG running (or fallback confirmed)
- [ ] Test run: `python3 scripts/collect_data.py` produces valid output
- [ ] Brief delivered to Discord/Telegram successfully
