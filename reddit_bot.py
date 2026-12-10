import html
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
import requests

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
SEEN_FILE = "seen_reddit.json"
CONFIG_FILE = "config.json"
RSS_URL = "https://reddit.com"


def load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def fetch_rss_posts():
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    }
    resp = requests.get(RSS_URL, headers=headers, timeout=20)
    if resp.status_code != 200:
        print(f"Reddit RSS HTTP {resp.status_code}: {resp.text[:200]}", flush=True)
        return []

    root = ET.fromstring(resp.text)
    ns = {"atom": "http://w3.org"}
    posts = []

    for entry in root.findall("atom:entry", ns):
        id_el = entry.find("atom:id", ns)
        title_el = entry.find("atom:title", ns)
        link_el = entry.find("atom:link", ns)
        author_el = entry.find("atom:author/atom:name", ns)
        content_el = entry.find("atom:content", ns)

        if id_el is None or title_el is None or link_el is None:
            continue

        raw_html = html.unescape(content_el.text or "") if content_el is not None else ""
        # Strip HTML tags to get clean post text
        clean_text = re.sub(r"<[^>]+>", " ", raw_html)
        clean_text = re.sub(r"\s+", " ", clean_text).strip()

        # Extract image thumbnail if present in RSS HTML
        img_match = re.search(r'<img[^>]+src="([^"]+)"', raw_html)
        image_url = img_match.group(1) if img_match else None

        author = (author_el.text or "unknown").replace("/u/", "") if author_el is not None else "unknown"

        posts.append(
            {
                "id": id_el.text.strip(),
                "title": html.unescape(title_el.text.strip()),
                "url": link_el.attrib.get("href", ""),
                "author": author,
                "text": clean_text,
                "image": image_url,
            }
        )

    return posts


def extract_have_section(title):
    """Extracts only what the seller [H]as, ignoring what they [W]ant."""
    match = re.search(r"\[H\](.*?)(?:\[W\]|$)", title, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return title


def extract_location(title):
    match = re.match(r"^(\[[^\]]+\])", title.strip())
    return match.group(1) if match else "Unknown"


def extract_prices_near_keyword(text, keyword):
    """Finds dollar amounts near the matched part keyword in the post body."""
    prices = []
    # Look within 120 characters after the keyword
    for match in re.finditer(re.escape(keyword), text, re.IGNORECASE):
        window = text[match.start() : match.start() + 120]
        found = re.findall(r"\$\s*(\d+(?:\.\d{1,2})?)", window)
        for p in found:
            val = float(p)
            if 15 <= val <= 2500:
                prices.append(f"${val:.0f}")
    if prices:
        return ", ".join(dict.fromkeys(prices))[:100]

    all_found = re.findall(r"\$\s*(\d+(?:\.\d{1,2})?)", text)
    valid = [f"${float(p):.0f}" for p in all_found if 15 <= float(p) <= 2500]
    return ", ".join(dict.fromkeys(valid[:4])) if valid else "See Post"


def send_discord_alert(webhook_url, category_name, search_label, post, detected_prices):
    if not webhook_url:
        print(f"Missing webhook secret for {category_name}", flush=True)
        return

    location = extract_location(post["title"])
    snippet = (post["text"][:280] + "...") if len(post["text"]) > 280 else (post["text"] or "No body text.")

    payload = {
        "username": f"Reddit Deal Radar • {category_name.upper()}",
        "embeds": [
            {
                "author": {
                    "name": f"🟠 r/hardwareswap  •  {search_label}"
                },
                "title": post["title"][:250],
                "url": post["url"],
                "description": snippet,
                "color": 0xFF4500,
                "fields": [
                    {
                        "name": "💵 Listed Price(s)",
                        "value": f"**{detected_prices}**",
                        "inline": True,
                    },
                    {
                        "name": "📍 Location",
                        "value": location,
                        "inline": True,
                    },
                    {
                        "name": "👤 Seller",
                        "value": f"u/{post['author']}",
                        "inline": True,
                    },
                    {
                        "name": "🔗 Quick Action",
                        "value": f"[View on Reddit]({post['url']})",
                        "inline": True,
                    },
                ],
                "thumbnail": {"url": post["image"]} if post["image"] else {},
                "footer": {
                    "text": f"Reddit Bot • {post['id']}"
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ],
    }

    resp = requests.post(webhook_url, json=payload, timeout=15)
    if resp.status_code not in (200, 204):
        print(f"Discord error ({category_name}): {resp.status_code} {resp.text}", flush=True)


def main():
    config = load_json(CONFIG_FILE, {})
    seen_ids = load_json(SEEN_FILE, [])
    seen_set = set(seen_ids)
    posts = fetch_rss_posts()
    print(f"Fetched {len(posts)} new r/hardwareswap RSS posts.", flush=True)

    reddit_noise = ["[buying]", "price check", "meta", "mod post", "local only"]
    total_posted = 0

    for post in posts:
        post_id = post["id"]
        if not post_id or post_id in seen_set:
            continue

        seen_set.add(post_id)
        seen_ids.append(post_id)

        raw_title = post["title"]
        title_lower = raw_title.lower()

        if any(bad in title_lower for bad in reddit_noise):
            continue
        if "[h]" not in title_lower:
            continue

        have_text = extract_have_section(raw_title).lower()
        body_text = post["text"]

        for cat_key, cat_data in config.get("categories", {}).items():
            webhook_url = os.environ.get(cat_data["webhook_env"], "").strip()
            cat_excludes = [kw.lower() for kw in cat_data.get("excludes", [])]

            matched_search = None
            matched_kw = ""

            for search in cat_data.get("searches", []):
                must_match_any = [kw.lower() for kw in search.get("must_match_any", [])]
                search_excludes = cat_excludes + [kw.lower() for kw in search.get("excludes", [])]

                for kw in must_match_any:
                    if re.search(rf"\b{re.escape(kw)}\b", have_text):
                        if not any(bad in have_text for bad in search_excludes):
                            matched_search = search
                            matched_kw = kw
                            break
                if matched_search:
                    break

            if matched_search:
                prices_str = extract_prices_near_keyword(body_text, matched_kw)
                print(f"  [REDDIT -> {cat_key.upper()}] {raw_title}", flush=True)
                send_discord_alert(webhook_url, cat_key, matched_search["label"], post, prices_str)
                total_posted += 1
                time.sleep(1.0)

    save_json(SEEN_FILE, seen_ids[-4000:])
    print(f"Reddit run complete. Posted {total_posted} deals.", flush=True)


if __name__ == "__main__":
    main()
