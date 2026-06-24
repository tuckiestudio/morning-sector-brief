#!/usr/bin/env python3
"""
Morning Sector Brief — Data Collection Script
Collects overnight market data and headlines for any equity research coverage universe.

Output: Formatted markdown to stdout (injected into agent prompt for synthesis)
Fallback: If SearXNG is down, agent falls back to web_search

Usage:
    python3 collect_data.py

═══════════════════════════════════════════════════════════════════════════
CONFIGURATION GUIDE — Adapt this script to YOUR coverage universe:
  1. Edit COVERAGE dict below with your stocks + comps + themes
  2. Edit MARKET_SYMBOLS to match your tickers (grouped by sector)
  3. Edit CATEGORY_META for display labels
  4. Edit the queries list in main() for your sector themes
  5. Update get_aest_date() / get_us_trading_day() if not in AEST timezone
═══════════════════════════════════════════════════════════════════════════
"""

import json
import subprocess
import sys
import os
import urllib.request
import urllib.parse
import concurrent.futures
import time
from datetime import datetime, timezone, timedelta

# ─────────────────────────────────────────────────────────────────────
# COVERAGE UNIVERSE — REPLACE THIS with your stocks, comps, and themes.
# Each stock has: ticker, name, comps [(ticker, name, rationale)],
# and themes — the themes that connect comp movements to your stock.
# ─────────────────────────────────────────────────────────────────────

COVERAGE = {
    "Telco": {
        "TLS.AX": {
            "name": "Telstra",
            "comps": [
                ("VZ", "Verizon", "incumbent telco, similar scale & infra"),
                ("T", "AT&T", "incumbent, fiber/mobile convergence"),
                ("TMUS", "T-Mobile US", "mobile-first dynamics"),
                ("BCE", "BCE Inc", "Canadian incumbent, regulated market comp"),
            ],
            "themes": ["5G/fiber capex", "mobile ARPU trends", "infrastructure spin-off optionality", "dividend sustainability"],
        },
        "TPG.AX": {
            "name": "TPG Telecom",
            "comps": [
                ("TMUS", "T-Mobile US", "THE challenger comp — similar disruption arc"),
                ("CHTR", "Charter", "broadband/fixed-line overlay"),
                ("VOD.L", "Vodafone", "former parent, global brand association"),
            ],
            "themes": ["mobile competition intensity", "network sharing deals", "NBN migration economics"],
        },
        "ABB.AX": {
            "name": "Aussie Broadband",
            "comps": [
                ("CHTR", "Charter", "cable broadband challenger"),
                ("CMCSA", "Comcast", "broadband/cable leader"),
                ("CABO", "Cable One", "regional broadband"),
            ],
            "themes": ["NBN subscriber growth", "B2B/enterprise ramp", "ARPU & margin trajectory"],
        },
        "SLC.AX": {
            "name": "Superloop",
            "comps": [
                ("CHTR", "Charter", "broadband challenger — shared comp with ABB"),
                ("LUMN", "Lumen Technologies", "enterprise fibre/network services"),
                ("CABO", "Cable One", "regional broadband + fibre overlay"),
            ],
            "themes": ["NBN market share gains", "enterprise/fibre infrastructure rollout", "M&A optionality (sector consolidation)"],
        },
    },

    "Online Classifieds": {
        "SEK.AX": {
            "name": "SEEK",
            "comps": [
                ("RTO.L", "Recruit Holdings", "Japan employment giant — best global comp"),
                ("UPWK", "Upwork", "US freelance/employment platform"),
                ("PRX.AS", "Prosus", "global internet/classifieds portfolio investor"),
            ],
            "themes": ["labour market strength", "AI in recruitment/matching", "international expansion (Asia/LatAm)"],
        },
        "CAR.AX": {
            "name": "CAR Group",
            "comps": [
                ("AUTO.L", "Auto Trader UK", "best direct comp — online auto classifieds"),
                ("CARG", "Cars.com", "US auto classifieds"),
                ("KMX", "CarMax", "used car volumes — demand proxy"),
            ],
            "themes": ["auto market transaction volumes", "digitisation of dealer ops", "EV transition impact on listings"],
        },
        "REA.AX": {
            "name": "REA Group",
            "comps": [
                ("Z", "Zillow", "US property portal leader"),
                ("RDFN", "Redfin", "US prop-tech, brokerage model"),
                ("COMP", "Compass", "US real estate brokerage tech"),
                ("OPEN", "Opendoor", "iBuyer — adjacent but sentiment-linked"),
            ],
            "themes": ["RBA rate decisions → listing volumes", "property market turnover", "AI in property search/valuation"],
        },
    },

    "Education": {
        "IEL.AX": {
            "name": "IDP Education",
            "comps": [
                ("DUOL", "Duolingo", "English language testing competition — Duolingo English Test gaining share"),
                ("EDU", "New Oriental Education", "Chinese student outbound flows — demand proxy for IEL placement"),
                ("LAUR", "Laureate Education", "international universities operator — student volume comp"),
                ("COUR", "Coursera", "online education — adjacent ed-tech sentiment"),
            ],
            "themes": [
                "international student visa policy (AU/UK/US/Canada caps & quotas)",
                "IELTS testing volumes vs Duolingo English Test share gains",
                "Chinese & Indian student outbound flows",
                "AUD/GBP impact on student affordability",
            ],
        },
    },

    "Media": {
        "NWS.AX": {
            "name": "News Corp",
            "comps": [
                ("NYT", "New York Times", "digital subscription comp"),
                ("FOX", "Fox Corp", "spun-off sibling — sports/news media"),
                ("CMCSA", "Comcast", "diversified media + broadband"),
                ("WBD", "Warner Bros Discovery", "streaming/media"),
                ("PARA", "Paramount Global", "media/streaming M&A target"),
            ],
            "themes": ["digital subscription growth (WSJ/Dow Jones)", "advertising cycle", "Foxtel/Kayo streaming ARPU", "REA Group stake value"],
        },
    },

    "Tech Infra / DC": {
        "LIF.US": {
            "name": "Life360 (US listed)",
            "au_ticker": "360.AX",
            "comps": [
                ("ARLO", "Arlo Technologies", "smart home security/IoT"),
                ("ADT", "ADT Inc", "home security incumbent"),
                ("GRMN", "Garmin", "GPS/location devices"),
                ("AAPL", "Apple", "Find My ecosystem — competitive threat"),
            ],
            "themes": ["subscription monetisation & ARPU", "Tile/Bluetooth tracker market", "connected car/ADR integration", "digital native advertising (Nativo acquisition)"],
        },
        "XRO.AX": {
            "name": "Xero",
            "comps": [
                ("INTU", "Intuit", "direct competitor (QuickBooks) — THE comp"),
                ("BILL", "Bill.com", "SMB fintech/SaaS"),
                ("WDAY", "Workday", "enterprise SaaS multiple comp"),
                ("HUBS", "HubSpot", "SMB SaaS growth benchmark"),
            ],
            "themes": ["SMB spending environment", "SaaS valuation multiples", "international expansion (UK/US/Asia)", "AI in accounting automation"],
        },
        "WTC.AX": {
            "name": "WiseTech Global",
            "comps": [
                ("VEEV", "Veeva Systems", "vertical SaaS comp (pharma) — best analog"),
                ("TYL", "Tyler Technologies", "vertical SaaS (government)"),
                ("SAP", "SAP SE", "enterprise software/logistics modules"),
                ("FDX", "FedEx", "logistics volumes — demand proxy for CargoWise"),
            ],
            "themes": ["global trade/freight volumes", "SaaS adoption in logistics", "compliance/customs tech regulatory tailwinds"],
        },
        "NXT.AX": {
            "name": "NextDC",
            "comps": [
                ("EQIX", "Equinix", "global colo/interconnection leader"),
                ("DLR", "Digital Realty", "global data centre REIT"),
                ("IRM", "Iron Mountain", "diversified data mgmt + DC expansion"),
                ("GDS", "GDS Holdings", "Asia DC operator — regional growth comp"),
                ("MU", "Micron", "HBM memory demand → GPU deployment → DC demand signal"),
            ],
            "themes": [
                "hyperscaler capex (MSFT/GOOGL/META/AMZN — see AI Infra Tracker)",
                "AI compute demand & GPU deployment",
                "AU data sovereignty regulation",
                "power/energy constraints & land availability",
                "semiconductor supply (NVDA/AMD/AVGO/ARM — SOX index)",
            ],
        },
        "MP1.AX": {
            "name": "Megaport",
            "comps": [
                ("NET", "Cloudflare", "edge/cloud network — closest tech analog"),
                ("ZS", "Zscaler", "cloud security/networking"),
                ("EQIX", "Equinix", "interconnection (Megaport runs on Equinix DCs)"),
                ("CSCO", "Cisco", "networking infrastructure incumbent"),
                ("MU", "Micron", "AI memory demand → GPU clusters → interconnection demand"),
            ],
            "themes": [
                "cloud adoption & multi-cloud networking",
                "edge computing & NaaS growth",
                "AI infrastructure buildout (GPU clusters → interconnection demand)",
                "semiconductor cycle (NVDA/AMD/AVGO — SOX index)",
            ],
        },
    },

    "Tech Global / Fintech": {
        "XYZ.US": {
            "name": "Block (US listed)",
            "au_ticker": "XYZ.AX",
            "comps": [
                ("PYPL", "PayPal", "payments incumbent — THE comp"),
                ("AFRM", "Affirm", "BNPL direct comp (Afterpay parity)"),
                ("HOOD", "Robinhood", "consumer fintech disruption"),
                ("COIN", "Coinbase", "crypto/fintech overlap"),
                ("INTU", "Intuit", "fintech SaaS (Credit Karma, Mailchimp)"),
            ],
            "themes": ["BNPL regulation (Afterpay)", "Cash App monetisation", "SMB payment volumes (Square POS)", "consumer spending trends"],
        },
    },
}

# Key US indices and sector bellwethers to track for market sentiment
US_INDICES = ["NASDAQ composite close", "S&P 500 close", "Philadelphia semiconductor index SOX"]
US_SECTOR_BELLWETHERS = ["NVDA", "MSFT", "GOOGL", "AMZN", "META", "AAPL", "AMD", "ARM", "AVGO", "MU", "CRWD"]

# All unique US comp tickers extracted from coverage (for comp-watch queries)
def get_all_comp_tickers():
    """Return deduplicated list of all US/global comp tickers from coverage."""
    tickers = set()
    for sector_data in COVERAGE.values():
        for stock_info in sector_data.values():
            for comp_ticker, _, _ in stock_info["comps"]:
                tickers.add(comp_ticker)
    return sorted(tickers)

# SearXNG config — change URL if you have a different instance
SEARXNG_URL = os.environ.get("SEARXNG_URL", "http://localhost:8080")
# Path to SearXNG search helper script (or set to None to skip SearXNG)
SEARXNG_SCRIPT = os.environ.get("SEARXNG_SEARCH_SCRIPT")


# ─────────────────────────────────────────────────────────────────────
# Yahoo Finance market data — free v8 chart API, no key needed.
# ─────────────────────────────────────────────────────────────────────

# All symbols to fetch, grouped by category for display.
# Each entry: (yahoo_symbol, display_ticker, display_name)
MARKET_SYMBOLS = {
    "indices": [
        ("^IXIC", "NASDAQ", "NASDAQ Composite"),
        ("^GSPC", "S&P 500", "S&P 500"),
        ("^SOX", "SOX", "PHLX Semiconductor"),
        ("^DJI", "Dow Jones", "Dow Jones Industrial"),
    ],
    "bellwethers": [
        ("NVDA", "NVDA", "Nvidia"), ("MSFT", "MSFT", "Microsoft"),
        ("GOOGL", "GOOGL", "Alphabet"), ("AMZN", "AMZN", "Amazon"),
        ("META", "META", "Meta"), ("AAPL", "AAPL", "Apple"),
        ("AMD", "AMD", "AMD"), ("ARM", "ARM", "ARM Holdings"),
        ("AVGO", "AVGO", "Broadcom"), ("MU", "MU", "Micron"),
        ("CRWD", "CRWD", "CrowdStrike"),
    ],
    "comps_telco": [
        ("VZ", "VZ", "Verizon"), ("T", "T", "AT&T"),
        ("TMUS", "TMUS", "T-Mobile"), ("BCE", "BCE", "BCE Inc"),
        ("CHTR", "CHTR", "Charter"), ("CMCSA", "CMCSA", "Comcast"),
        ("CABO", "CABO", "Cable One"), ("LUMN", "LUMN", "Lumen"),
    ],
    "comps_classifieds": [
        ("Z", "Z", "Zillow"), ("UPWK", "UPWK", "Upwork"),
        ("KMX", "KMX", "CarMax"), ("CARG", "CARG", "CarGurus"),
        ("AUTO.L", "AUTO.L", "Auto Trader UK"),
        ("RTO.L", "RTO.L", "Recruit Holdings"),
        ("PRX.AS", "PRX.AS", "Prosus"),
    ],
    "comps_saas": [
        ("INTU", "INTU", "Intuit"), ("BILL", "BILL", "Bill.com"),
        ("WDAY", "WDAY", "Workday"), ("HUBS", "HUBS", "HubSpot"),
        ("VEEV", "VEEV", "Veeva"), ("TYL", "TYL", "Tyler Tech"),
        ("SAP", "SAP", "SAP"), ("FDX", "FDX", "FedEx"),
    ],
    "comps_dc_cloud": [
        ("EQIX", "EQIX", "Equinix"), ("DLR", "DLR", "Digital Realty"),
        ("IRM", "IRM", "Iron Mountain"), ("GDS", "GDS", "GDS Holdings"),
        ("NET", "NET", "Cloudflare"), ("ZS", "ZS", "Zscaler"),
        ("CSCO", "CSCO", "Cisco"),
    ],
    "comps_fintech": [
        ("PYPL", "PYPL", "PayPal"), ("AFRM", "AFRM", "Affirm"),
        ("HOOD", "HOOD", "Robinhood"), ("COIN", "COIN", "Coinbase"),
    ],
    "comps_iot": [
        ("ARLO", "ARLO", "Arlo"), ("ADT", "ADT", "ADT"),
        ("GRMN", "GRMN", "Garmin"),
    ],
    "comps_education": [
        ("DUOL", "DUOL", "Duolingo"), ("EDU", "EDU", "New Oriental"),
        ("LAUR", "LAUR", "Laureate"), ("COUR", "COUR", "Coursera"),
    ],
    "comps_media": [
        ("NYT", "NYT", "NY Times"), ("FOX", "FOX", "Fox Corp"),
        ("WBD", "WBD", "Warner Bros Discovery"),
    ],
    "fx": [
        ("AUDUSD=X", "AUD/USD", "AUD/USD"),
    ],
    "au_stocks": [
        ("TLS.AX", "TLS.AX", "Telstra"), ("TPG.AX", "TPG.AX", "TPG Telecom"),
        ("ABB.AX", "ABB.AX", "Aussie Broadband"), ("SLC.AX", "SLC.AX", "Superloop"),
        ("SEK.AX", "SEK.AX", "SEEK"), ("CAR.AX", "CAR.AX", "CAR Group"),
        ("REA.AX", "REA.AX", "REA Group"), ("IEL.AX", "IEL.AX", "IDP Education"),
        ("NWS.AX", "NWS.AX", "News Corp"), ("XRO.AX", "XRO.AX", "Xero"),
        ("WTC.AX", "WTC.AX", "WiseTech"), ("NXT.AX", "NXT.AX", "NextDC"),
        ("MP1.AX", "MP1.AX", "Megaport"), ("360.AX", "360.AX", "Life360"),
        ("XYZ.AX", "XYZ.AX", "Block (XYZ)"),
    ],
}

# Category labels and emoji for display — edit to match your sectors
CATEGORY_META = {
    "indices": ("📊", "US INDICES"),
    "bellwethers": ("🧭", "US SECTOR BELLWETHERS"),
    "comps_telco": ("📞", "TELCO COMPS → TLS/TPG/ABB/SLC"),
    "comps_classifieds": ("📋", "CLASSIFIEDS COMPS → SEK/CAR/REA"),
    "comps_saas": ("💻", "SAAS COMPS → XRO/WTC"),
    "comps_dc_cloud": ("🏗️", "DC/CLOUD COMPS → NXT/MP1"),
    "comps_fintech": ("💳", "FINTECH COMPS → XYZ/Block"),
    "comps_iot": ("📍", "IOT/SECURITY COMPS → LIF/360"),
    "comps_education": ("🎓", "EDUCATION COMPS → IEL"),
    "comps_media": ("📰", "MEDIA COMPS → NWS"),
    "fx": ("💱", "FX"),
    "au_stocks": ("🇦🇺", "AU COVERAGE (LAST CLOSE)"),
}


# ═════════════════════════════════════════════════════════════════════
# CORE FUNCTIONS — You shouldn't need to edit below this line
# ═════════════════════════════════════════════════════════════════════

def fetch_yahoo_quote(yahoo_symbol, display_ticker, name, max_retries=2):
    """Fetch a single quote from Yahoo Finance v8 chart API."""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(yahoo_symbol)}?interval=1d&range=5d"
    for attempt in range(max_retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read())
            meta = data["chart"]["result"][0]["meta"]
            price = meta.get("regularMarketPrice")
            prev = meta.get("chartPreviousClose")
            if price is None or prev is None or prev == 0:
                prev = meta.get("previousClose", 0)
            change_pct = ((price - prev) / prev * 100) if (price and prev) else None
            short_name = meta.get("shortName", meta.get("longName", display_ticker))
            return {
                "ticker": display_ticker,
                "name": short_name if short_name and len(short_name) < 50 else name,
                "price": price,
                "prev_close": prev if prev else None,
                "change_pct": change_pct,
                "currency": meta.get("currency", ""),
                "ok": price is not None,
            }
        except Exception:
            if attempt < max_retries:
                time.sleep(0.5)
            continue
    return {"ticker": display_ticker, "name": name, "price": None,
            "prev_close": None, "change_pct": None, "currency": "", "ok": False}


def fetch_trending_tickers(count=15):
    """Fetch trending US tickers from Yahoo Finance.
    This is the dynamic discovery layer — catches emergent interest without hardcoding."""
    url = "https://query1.finance.yahoo.com/v1/finance/trending/US?count=" + str(count)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
        quotes = data.get("finance", {}).get("result", [{}])[0].get("quotes", [])
        return [q.get("symbol") for q in quotes if q.get("symbol")]
    except Exception as e:
        print(f"  [trending tickers fetch failed: {e}]", file=sys.stderr)
        return []


def fetch_trending_quotes(already_tracked):
    """Fetch prices for trending tickers NOT already in our coverage."""
    trending = fetch_trending_tickers(15)
    if not trending:
        return []
    new_tickers = [t for t in trending if t not in already_tracked]
    if not new_tickers:
        return []
    print(f"  Trending tickers not in coverage: {new_tickers}", file=sys.stderr)
    quotes = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = {executor.submit(fetch_yahoo_quote, t, t, t): t for t in new_tickers}
        for future in concurrent.futures.as_completed(futures):
            q = future.result()
            if q["ok"]:
                quotes.append(q)
    return quotes


def fetch_all_market_data():
    """Fetch all market quotes in parallel. Returns dict of {category: [quotes]}."""
    all_quotes = {}
    tasks = []
    for cat, symbols in MARKET_SYMBOLS.items():
        for yahoo_sym, display_sym, name in symbols:
            tasks.append((cat, yahoo_sym, display_sym, name))
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as executor:
        futures = {
            executor.submit(fetch_yahoo_quote, ysym, dsym, name): (cat, dsym)
            for cat, ysym, dsym, name in tasks
        }
        for future in concurrent.futures.as_completed(futures):
            cat, dsym = futures[future]
            quote = future.result()
            all_quotes.setdefault(cat, []).append(quote)
    ordered = {}
    for cat in MARKET_SYMBOLS:
        display_order = {s[1]: i for i, s in enumerate(MARKET_SYMBOLS[cat])}
        ordered[cat] = sorted(all_quotes.get(cat, []), key=lambda q: display_order.get(q["ticker"], 99))
    return ordered


def format_change(change_pct):
    if change_pct is None:
        return "n/a"
    arrow = "▲" if change_pct > 0 else "▼" if change_pct < 0 else "→"
    return f"{arrow} {change_pct:+.2f}%"


def format_market_data(all_quotes):
    lines = ["## 📊 ACTUAL MARKET DATA (Yahoo Finance)", ""]
    lines.append("These are real closing prices — use these exact numbers, not search results.")
    lines.append("")
    for cat in MARKET_SYMBOLS:
        emoji, label = CATEGORY_META.get(cat, ("", cat))
        quotes = all_quotes.get(cat, [])
        lines.append(f"### {emoji} {label}")
        lines.append("")
        if cat == "fx":
            for q in quotes:
                if q["ok"]:
                    lines.append(f"- **{q['ticker']}**: {q['price']:.4f} ({format_change(q['change_pct'])})")
                else:
                    lines.append(f"- **{q['ticker']}**: ⚠️ fetch failed")
            lines.append("")
            continue
        lines.append("| Ticker | Name | Price | Change |")
        lines.append("|--------|------|-------|--------|")
        for q in quotes:
            if q["ok"]:
                price_str = f"{q['price']:.2f}" if q['price'] > 1 else f"{q['price']:.4f}"
                lines.append(f"| {q['ticker']} | {q['name']} | {price_str} | {format_change(q['change_pct'])} |")
            else:
                lines.append(f"| {q['ticker']} | {q['name']} | ⚠️ | fetch failed |")
        lines.append("")
    # Big movers summary
    lines.append("### 🔥 BIG MOVERS (|change| > 3%)")
    movers = []
    for cat, quotes in all_quotes.items():
        if cat == "fx":
            continue
        for q in quotes:
            if q["change_pct"] is not None and abs(q["change_pct"]) > 3.0:
                movers.append((abs(q["change_pct"]), q))
    movers.sort(key=lambda x: x[0], reverse=True)
    if movers:
        for _, q in movers[:15]:
            direction = "🟢" if q["change_pct"] > 0 else "🔴"
            lines.append(f"- {direction} **{q['ticker']}** ({q['name']}): {q['change_pct']:+.2f}%")
    else:
        lines.append("- No moves > 3% — quiet session")
    lines.append("")
    return "\n".join(lines)


def get_local_date(tz_offset_hours=10):
    """Get current date in local timezone for search queries."""
    tz = timezone(timedelta(hours=tz_offset_hours))
    now = datetime.now(tz)
    return now.strftime("%Y-%m-%d"), now.strftime("%A, %B %d %Y")


def get_us_trading_day():
    """Get the most recent COMPLETED US trading day date."""
    utc_now = datetime.now(timezone.utc)
    est_offset = -4 if utc_now.month in range(4, 11) else -5
    us_tz = timezone(timedelta(hours=est_offset))
    us_now = utc_now.astimezone(us_tz)
    if us_now.hour >= 16:
        trading_day = us_now
    else:
        trading_day = us_now - timedelta(days=1)
    while trading_day.weekday() >= 5:
        trading_day -= timedelta(days=1)
    return trading_day.strftime("%A, %B %d %Y"), trading_day.strftime("%Y-%m-%d")


def check_searxng():
    if not SEARXNG_SCRIPT or not os.path.exists(SEARXNG_SCRIPT):
        return False
    try:
        urllib.request.urlopen(f"{SEARXNG_URL}/search?q=test&format=json", timeout=5)
        return True
    except:
        return False


def run_searxng(query, count=8):
    if not SEARXNG_SCRIPT:
        return []
    try:
        result = subprocess.run(
            ["python3", SEARXNG_SCRIPT, "-q", query, "-u", SEARXNG_URL, "-c", str(count), "--pretty"],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode == 0:
            data = json.loads(result.stdout)
            return data.get("results", [])
        return []
    except Exception as e:
        print(f"  [search error: {e}]", file=sys.stderr)
        return []


def search_batch(queries):
    all_results = {}
    for label, query in queries:
        results = run_searxng(query)
        all_results[label] = results
        print(f"  ✓ {label}: {len(results)} results", file=sys.stderr)
    return all_results


def format_search_results(label, results, max_items=5):
    if not results:
        return f"### {label}\n_No results found._\n"
    lines = [f"### {label}"]
    for i, r in enumerate(results[:max_items]):
        title = r.get("title", "No title")
        url = r.get("url", "")
        content = r.get("content", r.get("description", ""))
        if content and len(content) > 200:
            content = content[:200] + "..."
        lines.append(f"**{i+1}. {title}**")
        if content:
            lines.append(f"   {content}")
        lines.append(f"   Source: {url}")
        lines.append("")
    return "\n".join(lines)


def main():
    local_date, local_date_long = get_local_date(tz_offset_hours=10)  # AEST
    us_date_long, us_date_short = get_us_trading_day()

    print("# Morning Brief — Raw Data Collection")
    print(f"**Date:** {local_date_long}")
    print(f"**US Trading Day:** {us_date_long}")
    print()
    print("---")
    print()

    # ═══ SECTION 1: MARKET DATA ═══
    print("Fetching market data from Yahoo Finance...", file=sys.stderr)
    all_quotes = fetch_all_market_data()
    print(format_market_data(all_quotes))

    # ═══ SECTION 1b: DYNAMIC TRENDING TICKERS ═══
    print("Fetching trending tickers from Yahoo Finance...", file=sys.stderr)
    already_tracked = set()
    for cat_symbols in MARKET_SYMBOLS.values():
        for _, display_sym, _ in cat_symbols:
            already_tracked.add(display_sym)
    trending_quotes = fetch_trending_quotes(already_tracked)

    print("### 🔥 TRENDING ON YAHOO FINANCE (not in coverage — market focus)")
    print()
    if trending_quotes:
        print("> These are tickers the market is paying attention to that aren't in")
        print("> your coverage universe. If any moved significantly or have a read-through")
        print("> to covered names, FLAG THEM — don't let emergent catalysts slip through.")
        print()
        print("| Ticker | Name | Price | Change |")
        print("|--------|------|-------|--------|")
        trending_quotes.sort(key=lambda q: abs(q.get("change_pct") or 0), reverse=True)
        for q in trending_quotes:
            price_str = f"{q['price']:.2f}" if q['price'] > 1 else f"{q['price']:.4f}"
            print(f"| {q['ticker']} | {q['name']} | {price_str} | {format_change(q['change_pct'])} |")
    else:
        print("_All trending tickers already in coverage, or fetch failed._")
    print()
    print("---")
    print()

    # ═══ SECTION 2: NEWS & THEMES (SearXNG) ═══
    searxng_ok = check_searxng()
    print(f"**SearXNG Status:** {'✅ Online' if searxng_ok else '❌ Offline — agent should use web_search'}")
    print()

    if not searxng_ok:
        print("⚠️ SearXNG is offline. Agent should use web_search for news/headlines.")
        print("Market price data above is still valid — use it.")
        print()
        print_coverage_reference()
        return

    # ═══════════════════════════════════════════════════════════════
    # QUERIES — Edit these to match your sector.
    # Three layers:
    #   Layer 2: Market Narrative (broad, dynamic — catches emergent catalysts)
    #   Layer 1: Theme Trackers (your sector's structural themes)
    #   Layer 1: Per-stock news queries
    #   Layer 1: Calendar/events
    # ═══════════════════════════════════════════════════════════════
    queries = [
        # ── LAYER 2: MARKET NARRATIVE (dynamic — catches whatever mattered today) ──
        ("🔥 MARKET NARRATIVE: What Drove the Session",
         f"stock market today {us_date_long} summary movers earnings"),
        ("🔥 MARKET NARRATIVE: Post-Market & After-Hours",
         f"earnings report after hours after market close {us_date_long}"),
        ("🔥 MARKET NARRATIVE: Biggest Movers & Catalysts",
         f"biggest stock movers gainers losers {us_date_long} catalyst"),

        # ── LAYER 1: THEME TRACKERS (edit for your sector) ──
        ("Theme: Hyperscaler Capex & Buildout",
         f"hyperscaler data centre capex spending 2026 Microsoft Google Amazon Meta {us_date_long}"),
        ("Theme: Neoclouds & GPU Cloud",
         f"neocloud GPU cloud CoreWeave Lambda Labs Crusoe data centre 2026"),
        ("Theme: Power, Land & Constraints",
         f"data centre power energy grid constraints nuclear SMR land availability 2026"),
        ("Theme: DC Leasing & Pre-Leasing",
         f"data centre pre-leasing capacity pipeline colocation demand 2026"),
        ("Semiconductor Earnings & AI Chip Demand",
         f"Micron NVIDIA AMD Broadcom semiconductor earnings HBM AI chip demand {us_date_long}"),

        # ── LAYER 1: SECTOR POLICY (edit for your sector) ──
        ("Education Policy: Student Visas & Caps",
         f"international student visa cap policy Australia UK Canada US 2026"),

        # ── LAYER 1: LOCAL MARKET ──
        ("ASX Pre-Market / Futures",
         f"ASX 200 SPI futures pre-market Australia {local_date}"),

        # ── LAYER 1: COVERAGE NEWS (edit for your stocks) ──
        ("AU TMT Sector News",
         f"Australia telecommunications technology media news {local_date}"),
        ("Telco Sector News (TLS TPG ABB SLC)",
         f"Telstra TPG Telecom Aussie Broadband Superloop news {local_date}"),
        ("Online Classifieds News (SEK CAR REA)",
         f"SEEK CAR Group REA Group Domain news {local_date}"),
        ("IDP Education News (IEL)",
         f"IDP Education IELTS international students news {local_date}"),
        ("Tech Infra / Data Centre News (NXT MP1 XRO WTC LIF)",
         f"NextDC Megaport Xero WiseTech Life360 data centre cloud news {local_date}"),
        ("Media News (NWS)",
         f"News Corp Foxtel REA digital media {local_date}"),
        ("Block / XYZ News",
         f"Block Inc Cash App Afterpay Square payments news {local_date}"),

        # ── LAYER 1: EVENTS & CATALYSTS ──
        ("US Earnings This Week",
         f"earnings calendar this week {us_date_long} telecom SaaS payments semiconductor"),
        ("AU Earnings & Corporate Calendar",
         f"ASX announcements quarterly update AGM dividend ex-div {local_date} Telstra Xero NextDC"),
        ("Macro Calendar / Central Bank",
         f"RBA Federal Reserve FOMC economic calendar interest rate {local_date}"),
        ("Broker Actions (AU TMT)",
         f"broker upgrade downgrade Telstra TPG Xero WiseTech NextDC Life360 {local_date}"),
    ]

    print(f"Running {len(queries)} news/theme searches...", file=sys.stderr)
    results = search_batch(queries)

    for label, query in queries:
        formatted = format_search_results(label, results.get(label, []), max_items=5)
        print(formatted)

    print("---")
    print()
    print_coverage_reference()

    # ── Synthesis instructions (edit section list for your sector) ──
    print()
    print("## Synthesis Instructions")
    print(f"Synthesize the above raw data into a morning brief.")
    print(f"NOTE: The overnight US session is {us_date_long}. The local date is {local_date_long}.")
    print(f"IMPORTANT: Use the ACTUAL prices from the Yahoo Finance data section — do NOT invent numbers.")
    print()
    print("Sections:")
    print(f"1. 📊 OVERNIGHT — US close summary using actual Yahoo prices + 1-2 sentence narrative")
    print("2. 🔥 MARKET FOCUS — What the market actually cared about today. Use Market Narrative + Trending Tickers.")
    print("   - SURFACE EMERGENT NAMES: If a trending ticker isn't in coverage but moved significantly, flag it with a read-through.")
    print("   - This section prevents blind spots — the market's focus shifts daily, your brief must reflect that.")
    print("3. 🔍 COVERAGE WATCH — For EACH stock, note its key comp movements and flag 🟢/🔴/⚪")
    print("4. 🏗️ THEME TRACKER — Key developments across structural themes")
    print("5. 📰 TOP HEADLINES — 5-7 most relevant stories with coverage linkage")
    print("6. 🗓️ UPCOMING EVENTS — Earnings, macro data, ex-div dates, policy updates")
    print("7. ⚡ ACTION ITEMS — Anything needing attention today")
    print("Keep it to ~400 words. Scannable, not deep analysis. This is a scan, not a note.")


def print_coverage_reference():
    print("## Coverage Universe & Comps (for synthesis)")
    print()
    for sector, stocks in COVERAGE.items():
        print(f"### {sector}")
        for ticker, info in stocks.items():
            au_note = f" (Local: {info.get('au_ticker', ticker)})" if "au_ticker" in info else ""
            print(f"**{ticker} — {info['name']}**{au_note}")
            themes = info.get("themes", [])
            if themes:
                print(f"  Themes: {', '.join(themes)}")
            comps = info.get("comps", [])
            if comps:
                print("  Comps:")
                for ct, cn, cr in comps:
                    print(f"    - {ct} ({cn}) — {cr}")
            print()


if __name__ == "__main__":
    main()
