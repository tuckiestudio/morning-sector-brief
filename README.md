# Morning Sector Brief

Automated daily morning brief for equity research analysts. Runs before market open, collects overnight data, synthesizes a scannable ~400-word brief delivered to Discord/Telegram.

## Three-Layer Architecture

| Layer | What it does | How |
|-------|-------------|-----|
| **1. Static Push** | Tracks your coverage universe — tickers, comps, themes | 75+ Yahoo Finance quotes, 20+ sector queries |
| **2. Market Narrative Pull** | Catches whatever the market cared about today | Broad "what drove the session" + "after-hours earnings" searches |
| **3. Dynamic Discovery** | Surfaces emerging names you don't track | Yahoo Finance trending tickers API |

Layers 2+3 are the key innovation: they catch emergent catalysts (Micron earnings, a surprise regulatory ruling, a neocloud IPO) **without hardcoding every possible ticker**.

## Quick Start

1. Edit `scripts/collect_data.py` — replace the `COVERAGE` dict with your stocks + comps
2. Update `MARKET_SYMBOLS` to match your tickers
3. Edit the SearXNG queries in `main()` for your sector themes
4. Set up a cron job that runs the script, pipes output to an LLM with `templates/cron_prompt.md`
5. Deliver to your chat platform

See `SKILL.md` for the full setup guide and architecture details.

## Requirements

- Python 3 (stdlib only — no pip installs needed)
- SearXNG instance (optional — falls back to web_search)
- An LLM/agent to synthesize the raw data into a brief

## Files

```
├── SKILL.md                    # Architecture + setup guide
├── scripts/
│   └── collect_data.py         # Data collection engine (730 lines)
└── templates/
    └── cron_prompt.md          # LLM synthesis prompt template
```

MIT License — use it, adapt it, share it.
