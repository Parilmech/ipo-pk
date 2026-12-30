import json
import os
import re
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
            data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, list):
                return data
            if isinstance(data, dict):
                for key in ("data", "rows", "records", "ipoList"):
                    if isinstance(data.get(key), list):
                        return data[key]
    except Exception as e:
        print(f"Fetch note ({url}): {e}")
    return []

def calc_estimate(sub_raw):
    try:
        sub = float(sub_raw)
    except Exception:
        sub = 0.0
    if sub >= 50:
        return 35, "Strong Demand"
    if sub >= 15:
        return 18, "Positive"
    if sub >= 3:
        return 7, "Moderate"
    if sub > 0:
        return 0, "Neutral / Watch"
    return 0, "Awaiting Bids"

def parse_upper(band):
    if not band:
        return None
    nums = re.findall(r"\d+(?:\.\d+)?", str(band))
    return float(nums[-1]) if nums else None

def key_of(item):
    return (item.get("symbol") or item.get("name") or "").strip().upper()

old_data = {}
if os.path.exists("data.json"):
    try:
        with open("data.json", "r", encoding="utf-8") as f:
            old_data = json.load(f)
    except Exception as e:
        print(f"Old data read error: {e}")

history_map = {}
for item in old_data.get("ipos", []) + old_data.get("past", []):
    k = key_of(item)
    if k:
        history_map[k] = dict(item)

def normalize_active(raw_list, status_label):
    out = []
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
            "status": status_label,
        }
        k = key_of(item)
        prev = history_map.get(k, {})
        if prev.get("actualListingPrice") is not None:
            item["actualListingPrice"] = prev["actualListingPrice"]
            item["actualGainPct"] = prev.get("actualGainPct")
        history_map[k] = dict(item)
        out.append(item)
    return out

current_raw = fetch_json("https://www.nseindia.com/api/ipo-current-issue")
upcoming_raw = fetch_json("https://www.nseindia.com/api/all-upcoming-issues?category=ipo")
past_raw = (
    fetch_json("https://www.nseindia.com/api/ipo-past-issues")
    or fetch_json("https://www.nseindia.com/api/public-past-issues")
)

active_ipos = []
active_ipos.extend(normalize_active(current_raw, "Open"))
active_ipos.extend(normalize_active(upcoming_raw, "Upcoming"))
active_keys = {key_of(i) for i in active_ipos}

past_map = {}

for row in past_raw[:40]:
    sym = row.get("symbol") or row.get("companyName") or ""
    k = sym.strip().upper()
    prev = history_map.get(k, {})
    price_range = row.get("issuePrice") or prev.get("priceRange") or "TBA"
    upper = parse_upper(price_range)

    actual_open = row.get("listingPrice") or row.get("openPrice") or row.get("issuePrice")
    try:
        actual_open = float(actual_open) if actual_open not in (None, "", "-") else prev.get("actualListingPrice")
    except Exception:
        actual_open = prev.get("actualListingPrice")

    actual_gain = None
    if upper and actual_open:
        actual_gain = round(((actual_open - upper) / upper) * 100, 1)

    past_item = {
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
        "actualGainPct": actual_gain,
        "status": "Listed",
    }
    if k:
        past_map[k] = past_item

for k, old_item in history_map.items():
    if k and k not in active_keys and k not in past_map:
        moved = dict(old_item)
        moved["status"] = "Listed"
        past_map[k] = moved

past_ipos = list(past_map.values())

output = {
    "app": "IPO - PK",
    "lastUpdated": now_str,
    "source": "NSE India (Current + Upcoming + Archive)",
    "count": len(active_ipos),
    "pastCount": len(past_ipos),
    "ipos": active_ipos,
    "past": past_ipos,
}

with open("data.json", "w", encoding="utf-8") as f:
    json.dump(output, f, indent=2, ensure_ascii=False)

print(f"Updated data.json: {len(active_ipos)} active, {len(past_ipos)} past at {now_str}")
