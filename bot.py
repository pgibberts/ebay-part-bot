import json
import os
import random
import re
import time
from datetime import datetime, timezone
from urllib.parse import urlencode
from bs4 import BeautifulSoup
from curl_cffi import requests

PROXY_URL = os.environ.get("PROXY_URL")
SEEN_FILE = "seen_items.json"
CONFIG_FILE = "config.json"

EBAY_BASE = "https://ebay.com"
EBAY_SEARCH_PATH = "/sch/i.html"
EBAY_ITEM_PATH = "/itm/"

def load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

def build_ebay_search_url(query):
    params = {
        "_nkw": query,
        "LH_BIN": "1",       # Buy It Now only
        "_sop": "10",        # Sort by Newly Listed
        "LH_PrefLoc": "1",   # US Only
    }
    return f"{EBAY_BASE}{EBAY_SEARCH_PATH}?{urlencode(params)}"

def parse_price(price_text):
    if not price_text:
        return None
    first_part = price_text.split("to")[0]
    match = re.search(r"[\d,]+\.\d{2}", first_part)
    if match:
        return float(match.group(0).replace(",", ""))
    return None

def calculate_tier(total_price, market_value):
    """Grades a listing from S to F based on percentage saved vs. market value."""
    discount_pct = ((market_value - total_price) / market_value) * 100

    if discount_pct >= 30:
        return "S", "🏆 S-TIER (Insane Snipe)", 0xFFD700, discount_pct
    elif discount_pct >= 20:
        return "A", "🔥 A-TIER (Great Deal)", 0x2ECC71, discount_pct
    elif discount_pct >= 10:
        return "B", "✅ B-TIER (Solid Price)", 0x3498DB, discount_pct
    elif discount_pct >= 0:
        return "C", "⚖️ C-TIER (Fair Value)", 0x95A5A6, discount_pct
    elif discount_pct >= -15:
        return "D", "⚠️ D-TIER (Above Market)", 0xE67E22, discount_pct
    else:
        return "F", "❌ F-TIER (Overpriced)", 0xE74C3C, discount_pct

def send_discord_alert(webhook_url, category_name, search_label, item, market_value):
    if not webhook_url:
        print(f"Missing webhook secret for {category_name}", flush=True)
        return

    tier_letter, tier_badge, embed_color, discount_pct = calculate_tier(
        item["total_price"], market_value
    )

    savings_text = (
        f"**{discount_pct:.0f}% OFF** (${market_value - item['total_price']:.2f} saved)"
        if discount_pct >= 0
        else f"**{abs(discount_pct):.0f}% OVER** market"
    )

    payload = {
        "username": f"eBay Deal Radar • {category_name.upper()}",
        "embeds": [
            {
                "author": {
                    "name": f"{tier_badge}  •  {search_label}"
                },
                "title": item["title"][:250],
                "url": item["url"],
                "color": embed_color,
                "fields": [
                    {
                        "name": "💵 Total Price",
                        "value": f"**${item['total_price']:.2f}**",
                        "inline": True,
                    },
                    {
                        "name": "📊 Est. Market",
                        "value": f"~~${market_value:.2f}~~",
                        "inline": True,
                    },
                    {
                        "name": "🏷️ Value Score",
                        "value": savings_text,
                        "inline": True,
                    },
                    {
                        "name": "📦 Shipping",
                        "value": item["shipping_text"],
                        "inline": True,
                    },
                    {
                        "name": "📋 Condition",
                        "value": item["condition"],
                        "inline": True,
                    },
                    {
                        "name": "🔗 Quick Action",
                        "value": f"[View on eBay]({item['url']})",
                        "inline": True,
                    },
                ],
                "thumbnail": {"url": item["image"]} if item["image"] else {},
                "footer": {
                    "text": f"Tier {tier_letter} • Item ID: {item['id']}"
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ],
    }

    resp = requests.post(webhook_url, json=payload, timeout=15)
    if resp.status_code not in (200, 204):
        print(f"Discord error ({category_name}): {resp.status_code} {resp.text}", flush=True)

def fetch_listings(url):
    proxies = {"http": PROXY_URL, "https": PROXY_URL} if PROXY_URL else None
    headers = {
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": f"{EBAY_BASE}/",
    }

    try:
        resp = requests.get(
            url,
            impersonate="chrome124",
            headers=headers,
            proxies=proxies,
            timeout=30,
        )
    except Exception as e:
        print(f"Request failed for {url}: {e}", flush=True)
        return []

    if resp.status_code != 200:
        print(f"HTTP {resp.status_code} for {url}", flush=True)
        return []

    html = resp.text
    if "Pardon Our Interruption" in html or "Checking your browser" in html:
        print("Bot detection triggered (CAPTCHA / Akamai block).", flush=True)
        return []

    soup = BeautifulSoup(html, "html.parser")
    results = []

    for card in soup.select("li.s-item"):
        link_el = card.select_one("a.s-item__link")
        title_el = card.select_one(".s-item__title")
        price_el = card.select_one(".s-item__price")
        ship_el = card.select_one(".s-item__shipping, .s-item__freeXDays")
        cond_el = card.select_one(".SECONDARY_INFO")
        img_el = card.select_one(".s-item__image-wrapper img")

        if not link_el or not title_el or not price_el:
            continue

        title = title_el.get_text(strip=True)
        if title.lower() == "shop on ebay":
            continue

        raw_url = link_el.get("href", "")
        id_match = re.search(r"/itm/(?:[^/]+/)?(\d+)", raw_url)
        if not id_match:
            continue
        item_id = id_match.group(1)

        base_price = parse_price(price_el.get_text(strip=True))
        if base_price is None:
            continue

        ship_text = ship_el.get_text(strip=True) if ship_el else "Free shipping"
        ship_cost = 0.0 if "free" in ship_text.lower() else (parse_price(ship_text) or 0.0)
        condition = cond_el.get_text(strip=True) if cond_el else "Used / Listed"

        results.append(
            {
                "id": item_id,
                "title": title,
                "url": f"{EBAY_BASE}{EBAY_ITEM_PATH}{item_id}",
                "total_price": base_price + ship_cost,
                "shipping_text": ship_text,
                "condition": condition,
                "image": img_el.get("src") if img_el else None,
            }
        )

    return results

def main():
    config = load_json(CONFIG_FILE, {})
    seen_ids = load_json(SEEN_FILE, [])
    seen_set = set(seen_ids)
    global_excludes = [kw.lower() for kw in config.get("global_excludes", [])]
    total_posted = 0

    for cat_key, cat_data in config.get("categories", {}).items():
        webhook_url = os.environ.get(cat_data["webhook_env"])
        cat_excludes = global_excludes + [kw.lower() for kw in cat_data.get("excludes", [])]

        for search in cat_data.get("searches", []):
            label = search["label"]
            max_price = float(search["max_price"])
            market_value = float(search["market_value"])
            search_url = build_ebay_search_url(search["query"])

            print(f"[{cat_key.upper()}] Scanning {label} (max ${max_price:.2f})...", flush=True)

            listings = fetch_listings(search_url)
            print(f"  Found {len(listings)} listings.", flush=True)

            for item in listings:
                if item["id"] in seen_set:
                    continue

                seen_set.add(item["id"])
                seen_ids.append(item["id"])

                title_lower = item["title"].lower()
                if any(bad in title_lower for bad in cat_excludes):
                    continue

                if item["total_price"] <= max_price:
                    tier_letter, _, _, _ = calculate_tier(item["total_price"], market_value)
                    print(f"  [{tier_letter}-TIER] {item['title']} - ${item['total_price']:.2f}", flush=True)
                    send_discord_alert(webhook_url, cat_key, label, item, market_value)
                    total_posted += 1
                    time.sleep(1.5)

            time.sleep(random.uniform(3.5, 7.0))

    save_json(SEEN_FILE, seen_ids[-8000:])
    print(f"Run complete. Posted {total_posted} deals.", flush=True)

if __name__ == "__main__":
    main()
