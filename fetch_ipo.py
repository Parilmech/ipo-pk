import json
import os
import urllib.request
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
now_str = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")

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

def parse_upper(band):
    import re
    if not band:
        return None
    nums = re.findall(r"\d+(?:\.\d+)?", str(band))
    return float(nums[-1]) if nums else None

# 1. Load existing history so previous Synthetic GMP stays saved
history_map = {}
if os.path.exists("data.json"):
    try:
        with open("data.json", "r", encoding="utf-8") as f:
            old = json.load(f)
            for item in old.get("ipos", []) + old.get("past", []):
                sym = item.get("symbol") or item.get("name")
                if sym:
                    history_map[sym] = item
    except Exception as e:
        print(f"History load note: {e}")

def normalize_active(raw_list, status_label):
    items = []
    if not isinstance(raw_list, list):
        return items
    for row in raw_list:
        sub_val = row.get("noOfTime") or row.get("subscription") or 0
        gain_pct, sentiment = calc_estimate(sub_val)
        price_range = row.get("issuePrice") or row.get("priceBand") or "TBA"
        upper = parse_upper(price_range)
        est_listing = round(upper * (1 + gain_pct / 100), 1) if upper else None
        item = {
            "name": row.get("companyName") or row.get("symbol") or "Unnamed IPO",
            "symbol": row.get("symbol", ""),
            "series": row.get("series", "EQ"),
            "issueStartDate": row.get("issueStartDate", "TBA"),
            "issueEndDate": row.get("issueEndDate", "TBA"),
            "listingDate": row.get("listingDate", "TBA"),
            "priceRange": price_range,
            "subscription": str(sub_val),
            "estimatedGainPct": gain_pct,
            "estimatedListingPrice": est_listing,
            "sentiment": sentiment,
            "status": status_label
        }
        sym = item["symbol"] or item["name"]
        history_map[sym] = item
        items.append(item)
    return items

current_raw = fetch_json("https://www.nseindia.com/api/ipo-current-issue")
upcoming_raw = fetch_json("https://www.nseindia.com/api/all-upcoming-issues?category=ipo")
past_raw = fetch_json("https://www.nseindia.com/api/ipo-past-issues")

active_ipos = []
active_ipos.extend(normalize_active(current_raw, "Open"))
active_ipos.extend(normalize_active(upcoming_raw, "Upcoming"))
active_keys = {i["symbol"] or i["name"] for i in active_ipos}

# 2. Build Past / Listed IPOs list comparing Synthetic GMP vs Actual Open
past_ipos = []
if isinstance(past_raw, list):
    for row in past_raw[:25]:
        sym = row.get("symbol") or row.get("companyName") or ""
        prev = history_map.get(sym, {})
        price_range = row.get("issuePrice") or prev.get("priceRange") or "TBA"
        upper = parse_upper(price_range)
        actual_open = row.get("listingPrice") or row.get("openPrice") or None
        try:
            actual_open = float(actual_open) if actual_open not in (None, "", "-") else None
        except Exception:
            actual_open = None
        actual_gain_pct = None
        if upper and actual_open:
            actual_gain_pct = round(((actual_open - upper) / upper) * 100, 1)

        past_ipos.append({
            "name": row.get("companyName") or prev.get("name") or sym,
            "symbol": sym,
            "series": row.get("series") or prev.get("series") or "EQ",
            "issueStartDate": row.get("issueStartDate") or prev.get("issueStartDate") or "TBA",
            "issueEndDate": row.get("issueEndDate") or prev.get("issueEndDate") or "TBA",
            "listingDate": row.get("listingDate") or row.get("dateOfListing") or prev.get("listingDate") or "TBA",
            "priceRange": price_range,
            "subscription": str(row.get("noOfTime") or prev.get("subscription") or "N/A"),
            "estimatedGainPct": prev.get("estimatedGainPct"),
            "estimatedListingPrice": prev.get("estimatedListingPrice"),
            "actualListingPrice": actual_open,
            "actualGainPct": actual_gain_pct,
            "status": "Listed"
        })

# Include previously tracked IPOs that are no longer active and not in past_raw
seen_past = {p["symbol"] or p["name"] for p in past_ipos}
for key, old_item in history_map.items():
    if key not in active_keys and key not in seen_past:
        old_item["status"] = "Listed"
        past_ipos.append(old_item)

output = {
    "app": "IPO - PK",
    "lastUpdated": now_str,
    "source": "NSE India (Current + Upcoming + Past)",
    "count": len(active_ipos),
    "pastCount": len(past_ipos),
    "ipos": active_ipos,
    "past": past_ipos
}

with open("data.json", "w", encoding="utf-8") as f:
    json.dump(output, f, indent=2, ensure_ascii=False)

print(f"Updated data.json: {len(active_ipos)} active, {len(past_ipos)} past at {now_str}")
