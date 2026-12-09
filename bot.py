\import base64
import json
import os
import time
from datetime import datetime, timezone
import requests

CLIENT_ID = os.environ.get("EBAY_CLIENT_ID")
CLIENT_SECRET = os.environ.get("EBAY_CLIENT_SECRET")
SEEN_FILE = "seen_items.json"
CONFIG_FILE = "config.json"

OAUTH_URL = "https://ebay.com"
BROWSE_SEARCH_URL = "https://ebay.com"
OAUTH_SCOPE = "https://ebay.com"


def load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def get_ebay_token():
    """Exchanges Client ID and Secret for a temporary OAuth Bearer token."""
    if not CLIENT_ID or not CLIENT_SECRET:
        raise RuntimeError("Missing EBAY_CLIENT_ID or EBAY_CLIENT_SECRET environment variables.")

    creds = base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
    headers = {
        "Authorization": f"Basic {creds}",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    data = {
        "grant_type": "client_credentials",
        "scope": OAUTH_SCOPE,
    }

    resp = requests.post(OAUTH_URL, headers=headers, data=data, timeout=15)
    if resp.status_code != 200:
        raise RuntimeError(f"OAuth failed ({resp.status_code}): {resp.text}")
    return resp.json()["access_token"]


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


def fetch_listings(token, query, max_price):
    headers = {
        "Authorization": f"Bearer {token}",
        "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
    }

    filters = [
        "buyingOptions:{FIXED_PRICE}",
        "itemLocationCountry:US",
        f"price:[..{int(max_price)}]",
        "priceCurrency:USD",
    ]

    params = {
        "q": query,
        "filter": ",".join(filters),
        "sort": "newlyListed",
        "limit": 50,
    }

    try:
        resp = requests.get(BROWSE_SEARCH_URL, headers=headers, params=params, timeout=20)
    except Exception as e:
        print(f"API request failed for '{query}': {e}", flush=True)
        return []

    if resp.status_code != 200:
        print(f"eBay API HTTP {resp.status_code} for '{query}': {resp.text}", flush=True)
        return []

    data = resp.json()
    results = []

    for summary in data.get("itemSummaries", []):
        raw_id = summary.get("itemId", "")
        item_id = raw_id.split("|")[1] if "|" in raw_id else raw_id

        price_info = summary.get("price", {})
        if price_info.get("currency") != "USD":
            continue
        base_price = float(price_info.get("value", 0))

        ship_options = summary.get("shippingOptions", [])
        if ship_options:
            ship_cost_obj = ship_options[0].get("shippingCost", {})
            ship_cost = float(ship_cost_obj.get("value", 0.0))
            ship_text = "Free shipping" if ship_cost == 0 else f"+${ship_cost:.2f} shipping"
        else:
            ship_cost = 0.0
            ship_text = "Check listing"

        image_url = summary.get("image", {}).get("imageUrl")

        results.append(
            {
                "id": item_id,
                "title": summary.get("title", ""),
                "url": f"https://ebay.com{item_id}",
                "total_price": base_price + ship_cost,
                "shipping_text": ship_text,
                "condition": summary.get("condition", "Used / Listed"),
                "image": image_url,
            }
        )

    return results


def main():
    token = get_ebay_token()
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

            print(f"[{cat_key.upper()}] Scanning {label} (max ${max_price:.2f})...", flush=True)

            listings = fetch_listings(token, search["query"], max_price)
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
                    time.sleep(1.0)

            time.sleep(0.5)

    save_json(SEEN_FILE, seen_ids[-8000:])
    print(f"Run complete. Posted {total_posted} deals.", flush=True)


if __name__ == "__main__":
    main()
