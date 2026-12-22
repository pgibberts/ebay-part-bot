import base64
import json
import os
import re
import time
from datetime import datetime, timezone

import requests

CLIENT_ID = os.environ.get("EBAY_CLIENT_ID", "").strip()
CLIENT_SECRET = os.environ.get("EBAY_CLIENT_SECRET", "").strip()

SEEN_FILE = "seen_items.json"
CONFIG_FILE = "config.json"

API_HOST = "api." + "ebay.com"
WEB_HOST = "www." + "ebay.com"
OAUTH_URL = f"https://{API_HOST}/identity/v1/oauth2/token"
BROWSE_SEARCH_URL = f"https://{API_HOST}/buy/browse/v1/item_summary/search"
OAUTH_SCOPE = f"https://{API_HOST}/oauth/api_scope"

WORKING_CONDITION_IDS = {
    "1000", "1500", "2000", "2010", "2020", "2030", "2500", "3000"
}

CATEGORY_PING_ROLES = {
    "cpu": "1580970277586739260",
    "gpu": "1580970369446060273",
    "motherboard": "1580970410701234248",
    "combo": "1580970410701234248",
    "psu": "1580970532172599478",
    "ssd": "1580970465571246221",
    "ram": "1580970973832679485",
}

SAFE_CONTEXT_PHRASES = [
    "no issue", "no issues", "zero issue", "zero issues",
    "without issue", "without issues", "never mined",
    "never used for mining", "no mining", "not mined",
    "dual fan", "triple fan", "2 fan", "3 fan", "single fan",
]

COMBO_EXTRA_EXCLUDES = [
    "bent pin", "bent pins", "broken pin", "broken pins",
    "missing pin", "missing pins", "damaged pin", "damaged pins",
    "socket damage", "no post", "no boot", "no display",
    "no video", "won't boot", "wont boot", "won't post",
    "wont post", "boot loop", "dell", "hp", "lenovo",
    "acer", "oem", "proprietary", "ddr3", "xeon",
    "pentium", "celeron", "a320", "a520", "h410",
    "h510", "h610", "h810",
]

_CACHED_TOKEN = None
_TOKEN_EXPIRES_AT = 0


def load_seen_prices(path):
    """Loads seen items as a dict {item_id: lowest_price_seen}."""
    if not os.path.exists(path):
        return {}

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, list):
        return {str(item_id): 0.0 for item_id in data}

    if isinstance(data, dict):
        return {str(k): float(v) for k, v in data.items()}

    return {}


def save_seen_prices(path, seen_dict, max_entries=8000):
    """Keeps the most recent entries in seen_items.json."""
    if len(seen_dict) > max_entries:
        keys_to_keep = list(seen_dict.keys())[-max_entries:]
        seen_dict = {k: seen_dict[k] for k in keys_to_keep}

    with open(path, "w", encoding="utf-8") as f:
        json.dump(seen_dict, f, indent=2)


def load_json(path, default):
    if not os.path.exists(path):
        return default

    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def has_excluded_term(title_lower, exclude_list):
    """Checks excluded keywords while preserving safe phrases."""
    cleaned_title = title_lower

    for safe in SAFE_CONTEXT_PHRASES:
        cleaned_title = cleaned_title.replace(safe, " ")

    for bad in exclude_list:
        bad_clean = bad.strip().lower()

        if not bad_clean:
            continue

        pattern = rf"(?<!\w){re.escape(bad_clean)}(?!\w)"

        if re.search(pattern, cleaned_title):
            return True

    return False


def get_ebay_token():
    global _CACHED_TOKEN, _TOKEN_EXPIRES_AT

    if _CACHED_TOKEN and time.time() < _TOKEN_EXPIRES_AT - 60:
        return _CACHED_TOKEN

    if not CLIENT_ID or not CLIENT_SECRET:
        raise RuntimeError(
            "Missing EBAY_CLIENT_ID or EBAY_CLIENT_SECRET environment variables."
        )

    creds = base64.b64encode(
        f"{CLIENT_ID}:{CLIENT_SECRET}".encode()
    ).decode()

    headers = {
        "Authorization": f"Basic {creds}",
        "Content-Type": "application/x-www-form-urlencoded",
    }

    data = {
        "grant_type": "client_credentials",
        "scope": OAUTH_SCOPE,
    }

    resp = requests.post(
        OAUTH_URL,
        headers=headers,
        data=data,
        timeout=15,
    )

    if resp.status_code != 200:
        raise RuntimeError(
            f"OAuth failed ({resp.status_code}): {resp.text}"
        )

    payload = resp.json()

    _CACHED_TOKEN = payload["access_token"]
    _TOKEN_EXPIRES_AT = time.time() + int(
        payload.get("expires_in", 7200)
    )

    return _CACHED_TOKEN


def calculate_tier(total_price, market_value):
    """Rates deals from S to F."""
    discount_pct = (
        (market_value - total_price) / market_value
    ) * 100

    if discount_pct >= 30:
        return "S", "🏆 S-TIER (Insane Snipe)", 0xFFD700, discount_pct

    elif discount_pct >= 20:
        return "A", "🔥 A-TIER (Great Deal)", 0x2ECC71, discount_pct

    elif discount_pct >= 12:
        return "B", "✅ B-TIER (Good Deal)", 0x3498DB, discount_pct

    elif discount_pct >= 4:
        return "C", "⚖️ C-TIER (Decent Value)", 0x95A5A6, discount_pct

    elif discount_pct >= -10:
        return "D", "⚠️ D-TIER (Near/Above Market)", 0xE67E22, discount_pct

    else:
        return "F", "❌ F-TIER (Overpriced)", 0xE74C3C, discount_pct


def send_discord_alert(
    webhook_url,
    category_name,
    search_label,
    item,
    market_value,
    is_price_drop=False,
):
    if not webhook_url:
        print(
            f"Missing webhook secret for {category_name}",
            flush=True,
        )
        return False

    tier_letter, tier_badge, embed_color, discount_pct = calculate_tier(
        item["total_price"],
        market_value,
    )

    drop_tag = "📉 PRICE DROP • " if is_price_drop else ""

    savings_text = (
        f"**{discount_pct:.0f}% OFF** "
        f"(${market_value - item['total_price']:.2f} saved)"
    )

    offer_text = (
        "✅ Accepts Offers"
        if item.get("accepts_offers")
        else "❌ Fixed Price Only"
    )

    role_id = CATEGORY_PING_ROLES.get(
        category_name.lower(),
        "",
    )

    mention_text = (
        f"<@&{role_id}> {tier_badge}!"
        if tier_letter in ("S", "A") and role_id
        else ""
    )

    payload = {
        "username": f"eBay Deal Radar • {category_name.upper()}",
        "content": mention_text,
        "allowed_mentions": {
            "roles": [role_id] if mention_text else []
        },
        "embeds": [
            {
                "author": {
                    "name": f"{drop_tag}{tier_badge}  •  {search_label}"
                },
                "title": item["title"][:250],
                "url": item["url"],
                "color": embed_color,
                "fields": [
                    {
                        "name": "💵 Total (w/ Ship)",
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
                        "name": "📦 US Shipping",
                        "value": item["shipping_text"],
                        "inline": True,
                    },
                    {
                        "name": "📋 Condition",
                        "value": item["condition"],
                        "inline": True,
                    },
                    {
                        "name": "🤝 Best Offer",
                        "value": offer_text,
                        "inline": True,
                    },
                    {
                        "name": "🔗 Quick Action",
                        "value": f"[Buy on eBay]({item['url']})",
                        "inline": False,
                    },
                ],
                "thumbnail": (
                    {"url": item["image"]}
                    if item["image"]
                    else {}
                ),
                "footer": {
                    "text": f"Tier {tier_letter} • Item ID: {item['id']}"
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ],
    }

    try:
        resp = requests.post(
            webhook_url,
            json=payload,
            timeout=15,
        )

        if resp.status_code in (200, 204):
            return True

        print(
            f"Discord error ({category_name}): "
            f"{resp.status_code} {resp.text}",
            flush=True,
        )

    except requests.RequestException as exc:
        print(
            f"Discord request failed ({category_name}): {exc}",
            flush=True,
        )

    return False


def fetch_listings(token, query, max_price, category_id=None):
    headers = {
        "Authorization": f"Bearer {token}",
        "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
        "X-EBAY-C-ENDUSERCTX": (
            "contextualLocation=country=US,zip=10001"
        ),
    }

    cond_ids_str = "|".join(
        sorted(WORKING_CONDITION_IDS)
    )

    filters = [
        "buyingOptions:{FIXED_PRICE}",
        "itemLocationCountry:US",
        "deliveryCountry:US",
        f"price:[..{int(max_price)}]",
        "priceCurrency:USD",
        f"conditionIds:{{{cond_ids_str}}}",
    ]

    params = {
        "q": query,
        "filter": ",".join(filters),
        "sort": "newlyListed",
        "limit": 200,
    }

    if category_id:
        params["category_ids"] = str(category_id)

    # Retry temporary network/server failures.
    # A 429 stops this run rather than repeatedly hitting the API.
    resp = None

    for attempt in range(3):
        try:
            resp = requests.get(
                BROWSE_SEARCH_URL,
                headers=headers,
                params=params,
                timeout=25,
            )

        except requests.RequestException as exc:
            if attempt == 2:
                print(
                    f"API request failed for '{query}': {exc}",
                    flush=True,
                )
                return [], False

            time.sleep(2 ** attempt)
            continue

        if resp.status_code == 429:
            print(
                "eBay API HTTP 429: rate/quota limit. "
                "Stopping this run.",
                flush=True,
            )
            return [], True

        if resp.status_code in (500, 502, 503, 504) and attempt < 2:
            time.sleep(2 ** attempt)
            continue

        break

    if resp is None or resp.status_code != 200:
        status = (
            resp.status_code
            if resp is not None
            else "no response"
        )

        body = resp.text[:500] if resp is not None else ""

        print(
            f"eBay API HTTP {status} for '{query}': {body}",
            flush=True,
        )

        return [], False

    try:
        data = resp.json()

    except ValueError:
        print(
            f"Invalid JSON response from eBay for '{query}'.",
            flush=True,
        )
        return [], False

    results = []

    for summary in data.get("itemSummaries", []):
        raw_id = summary.get("itemId", "")

        item_id = (
            raw_id.split("|")[1]
            if "|" in raw_id
            else raw_id
        )

        if summary.get("itemGroupType") == "SELLER_DEFINED_VARIATIONS":
            continue

        cond_id = str(summary.get("conditionId", ""))
        cond_label = summary.get("condition", "Used")

        if cond_id and cond_id not in WORKING_CONDITION_IDS:
            continue

        if (
            "parts" in cond_label.lower()
            or "not working" in cond_label.lower()
        ):
            continue

        price_info = summary.get("price", {})

        if price_info.get("currency") != "USD":
            continue

        base_price = float(
            price_info.get("value", 0)
        )

        ship_options = summary.get("shippingOptions", [])

        if not ship_options:
            continue

        valid_ship_cost = None

        for opt in ship_options:
            if opt.get("shippingCostType") == "FIXED":
                cost_obj = opt.get("shippingCost", {})

                if (
                    cost_obj.get("currency") == "USD"
                    and "value" in cost_obj
                ):
                    valid_ship_cost = float(
                        cost_obj["value"]
                    )
                    break

        if valid_ship_cost is None:
            continue

        buying_options = summary.get("buyingOptions", [])

        accepts_offers = "BEST_OFFER" in buying_options

        ship_text = (
            "Free US shipping"
            if valid_ship_cost == 0
            else f"+${valid_ship_cost:.2f} US shipping"
        )

        image_url = summary.get(
            "image", {}
        ).get("imageUrl")

        results.append(
            {
                "id": item_id,
                "title": summary.get("title", ""),
                "url": f"https://{WEB_HOST}/itm/{item_id}",
                "total_price": base_price + valid_ship_cost,
                "shipping_text": ship_text,
                "condition": cond_label,
                "accepts_offers": accepts_offers,
                "image": image_url,
            }
        )

    return results, False


def match_best_rule(title_lower, searches, is_ram=False):
    """Finds all matching part rules and returns the highest-value match."""
    valid_matches = []

    for search in searches:
        must_match_any = [
            kw.lower()
            for kw in search.get("must_match_any", [])
        ]

        search_excludes = [
            kw.lower()
            for kw in search.get("excludes", [])
        ]

        if is_ram:
            label_lower = search["label"].lower()

            if "ddr4" in label_lower and "ddr4" not in title_lower:
                continue

            if "ddr5" in label_lower and "ddr5" not in title_lower:
                continue

        if must_match_any and not any(
            re.search(
                rf"(?<!\w){re.escape(req)}(?!\w)",
                title_lower,
            )
            for req in must_match_any
        ):
            continue

        if has_excluded_term(title_lower, search_excludes):
            continue

        valid_matches.append(search)

    if not valid_matches:
        return None

    return max(
        valid_matches,
        key=lambda s: float(s["market_value"]),
    )


def should_process_item(item_id, current_price, seen_prices):
    """Checks new listings and drops of at least $1 without mutating saved state."""
    if item_id not in seen_prices:
        return True, False

    previous_price = float(seen_prices[item_id])

    if previous_price > 0 and current_price <= previous_price - 1.00:
        return True, True

    return False, False


def record_seen_price(item_id, current_price, seen_prices):
    """Remembers the lowest observed price so small drops can accumulate."""
    previous = float(
        seen_prices.get(item_id, 0) or 0
    )

    if previous <= 0 or current_price < previous:
        seen_prices[item_id] = round(
            float(current_price),
            2,
        )


def main():
    config = load_json(CONFIG_FILE, {})
    categories = config.get("categories", {})

    if not categories:
        raise RuntimeError(
            "config.json is missing a non-empty 'categories' object."
        )

    # Check required credentials and webhooks before scanning.
    missing = []

    if not CLIENT_ID:
        missing.append("EBAY_CLIENT_ID")

    if not CLIENT_SECRET:
        missing.append("EBAY_CLIENT_SECRET")

    for cat_key, cat_data in categories.items():
        env_name = cat_data.get("webhook_env")

        if env_name and not os.environ.get(env_name, "").strip():
            missing.append(env_name)

    if missing:
        raise RuntimeError(
            "Missing required environment secrets: "
            + ", ".join(sorted(set(missing)))
        )

    token = get_ebay_token()

    seen_prices = load_seen_prices(SEEN_FILE)

    global_excludes = [
        kw.lower()
        for kw in config.get("global_excludes", [])
    ]

    combo_excludes = (
        global_excludes + COMBO_EXTRA_EXCLUDES
    )

    total_posted = 0

    cpu_searches = categories.get(
        "cpu", {}
    ).get("searches", [])

    for cat_key, cat_data in categories.items():
        webhook_url = os.environ[
            cat_data["webhook_env"]
        ].strip()

        cat_excludes = (
            global_excludes
            + [
                kw.lower()
                for kw in cat_data.get("excludes", [])
            ]
        )

        category_id = cat_data.get("ebay_category_id")
        searches = cat_data.get("searches", [])

        if not searches:
            continue

        raw_queries = cat_data.get(
            "category_query",
            searches[0]["query"],
        )

        queries = (
            raw_queries
            if isinstance(raw_queries, list)
            else [raw_queries]
        )

        cat_max_price = (
            float(cat_data["max_price"])
            if "max_price" in cat_data
            else max(
                float(rule["max_price"])
                for rule in searches
            )
        )

        print(
            f"[{cat_key.upper()}] Scanning newest listings "
            f"(max ${cat_max_price:.2f})...",
            flush=True,
        )

        listings = []
        rate_limited = False

        for query in queries:
            batch, hit_limit = fetch_listings(
                token,
                query,
                cat_max_price,
                category_id,
            )

            listings.extend(batch)

            if hit_limit:
                rate_limited = True
                break

        print(
            f"  Fetched {len(listings)} working US-shipped listings.",
            flush=True,
        )

        if rate_limited:
            break

        for item in listings:
            title_lower = item["title"].lower()

            matched = None
            market_value = 0.0
            label = ""
            alert_category = cat_key
            is_combo = False

            # Handle CPU + motherboard combo listings.
            if cat_key == "motherboard":
                matched_cpu = match_best_rule(
                    title_lower,
                    cpu_searches,
                )

                matched_mobo = match_best_rule(
                    title_lower,
                    searches,
                )

                if matched_cpu and matched_mobo:
                    if has_excluded_term(
                        title_lower,
                        combo_excludes,
                    ):
                        continue

                    market_value = (
                        float(matched_cpu["market_value"])
                        + float(matched_mobo["market_value"])
                    )

                    label = (
                        f"Combo: {matched_cpu['label']} "
                        f"+ {matched_mobo['label']}"
                    )

                    alert_category = "combo"
                    is_combo = True

            # Handle normal single-part listings.
            if not is_combo:
                if has_excluded_term(
                    title_lower,
                    cat_excludes,
                ):
                    continue

                matched = match_best_rule(
                    title_lower,
                    searches,
                    is_ram=(cat_key == "ram"),
                )

                if not matched:
                    continue

                market_value = float(
                    matched["market_value"]
                )

                label = matched["label"]

            should_check, is_price_drop = should_process_item(
                item["id"],
                item["total_price"],
                seen_prices,
            )

            if not should_check:
                continue

            max_price = (
                market_value * 0.92
                if is_combo
                else float(matched["max_price"])
            )

            qualifies = item["total_price"] <= max_price

            tier_letter = (
                calculate_tier(
                    item["total_price"],
                    market_value,
                )[0]
                if market_value > 0
                else "F"
            )

            qualifies = (
                qualifies
                and tier_letter in ("S", "A", "B", "C")
            )

            if qualifies:
                print(
                    f"  [{tier_letter}-TIER | {label}] "
                    f"{item['title']} - "
                    f"${item['total_price']:.2f}",
                    flush=True,
                )

                sent = send_discord_alert(
                    webhook_url,
                    alert_category,
                    label,
                    item,
                    market_value,
                    is_price_drop,
                )

                if sent:
                    total_posted += 1

                    record_seen_price(
                        item["id"],
                        item["total_price"],
                        seen_prices,
                    )

                    time.sleep(1.0)

                else:
                    print(
                        f"  Alert not sent; will retry listing "
                        f"{item['id']} next run.",
                        flush=True,
                    )

            else:
                # Remember the lowest price even when it is not a deal yet.
                record_seen_price(
                    item["id"],
                    item["total_price"],
                    seen_prices,
                )

        time.sleep(0.5)

    save_seen_prices(
        SEEN_FILE,
        seen_prices,
    )

    print(
        f"Run complete. Posted {total_posted} deals.",
        flush=True,
    )


if __name__ == "__main__":
    main()
