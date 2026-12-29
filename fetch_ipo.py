import json
import urllib.request
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
now_str = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")

def fetch_nse_ipos():
    # NSE public current IPO endpoint
    url = "https://www.nseindia.com/api/ipo-current-issue"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
        "Referer": "https://www.nseindia.com/market-data/all-upcoming-issues-ipo"
    }
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
            if isinstance(raw, list) and len(raw) > 0:
                return raw
    except Exception as e:
        print(f"NSE fetch note: {e}")
    return []

def build_synthetic_estimate(item):
    # Basic automated scoring from available subscription fields
    sub = float(item.get("noOfTime") or item.get("subscription") or 1.0)
    if sub >= 50:
        gain_pct = 38
        sentiment = "Strong Demand"
    elif sub >= 15:
        gain_pct = 20
        sentiment = "Positive"
    elif sub >= 3:
        gain_pct = 8
        sentiment = "Moderate"
    else:
        gain_pct = 0
        sentiment = "Neutral / Watch"
    return gain_pct, sentiment

nse_data = fetch_nse_ipos()
ipos = []

for row in nse_data:
    name = row.get("companyName") or row.get("symbol") or "Unnamed IPO"
    gain_pct, sentiment = build_synthetic_estimate(row)
    ipos.append({
        "name": name,
        "symbol": row.get("symbol", ""),
        "series": row.get("series", "EQ"),
        "issueStartDate": row.get("issueStartDate", "TBA"),
        "issueEndDate": row.get("issueEndDate", "TBA"),
        "priceRange": row.get("issuePrice", "TBA"),
        "subscription": row.get("noOfTime", "N/A"),
        "estimatedGainPct": gain_pct,
        "sentiment": sentiment,
        "status": "Open"
    })

output = {
    "app": "IPO - PK",
    "lastUpdated": now_str,
    "source": "NSE India Public Feed",
    "count": len(ipos),
    "ipos": ipos
}

with open("data.json", "w", encoding="utf-8") as f:
    json.dump(output, f, indent=2, ensure_ascii=False)

print(f"Updated data.json with {len(ipos)} IPOs at {now_str}")
