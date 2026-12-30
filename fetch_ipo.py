import json
import urllib.request
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
now = datetime.now(IST)
now_str = now.strftime("%d %b %Y, %I:%M %p IST")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.nseindia.com/market-data/all-upcoming-issues-ipo",
}

def fetch_json(url):
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return []

def calc_estimate(sub_raw):
    try:
        sub = float(sub_raw)
    except Exception:
        sub = 0.0
    if sub >= 50:
        return 35, "Strong Demand"
    elif sub >= 15:
        return 18, "Positive"
    elif sub >= 3:
        return 7, "Moderate"
    elif sub > 0:
        return 0, "Neutral / Watch"
    return 0, "Awaiting Bids"

def normalize_list(raw_list, status_label):
    items = []
    if not isinstance(raw_list, list):
        return items
    for row in raw_list:
        sub_val = row.get("noOfTime") or row.get("subscription") or 0
        gain_pct, sentiment = calc_estimate(sub_val)
        items.append({
            "name": row.get("companyName") or row.get("symbol") or "Unnamed IPO",
            "symbol": row.get("symbol", ""),
            "series": row.get("series", "EQ"),
            "issueStartDate": row.get("issueStartDate", "TBA"),
            "issueEndDate": row.get("issueEndDate", "TBA"),
            "listingDate": row.get("listingDate", "TBA"),
            "priceRange": row.get("issuePrice") or row.get("priceBand") or "TBA",
            "subscription": str(sub_val),
            "estimatedGainPct": gain_pct,
            "sentiment": sentiment,
            "status": status_label
        })
    return items

current_raw = fetch_json("https://www.nseindia.com/api/ipo-current-issue")
upcoming_raw = fetch_json("https://www.nseindia.com/api/all-upcoming-issues?category=ipo")

ipos = []
ipos.extend(normalize_list(current_raw, "Open"))
ipos.extend(normalize_list(upcoming_raw, "Upcoming"))

output = {
    "app": "IPO - PK",
    "lastUpdated": now_str,
    "source": "NSE India (Current + Upcoming)",
    "count": len(ipos),
    "ipos": ipos
}

with open("data.json", "w", encoding="utf-8") as f:
    json.dump(output, f, indent=2, ensure_ascii=False)

print(f"Updated data.json with {len(ipos)} IPOs at {now_str}")
