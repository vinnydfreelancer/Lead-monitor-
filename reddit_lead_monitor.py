#!/usr/bin/env python3
"""
Reddit Lead Monitor
--------------------
Searches Reddit for posts matching your keywords (people asking for help
with websites, marketing, ads, etc.) and sends a push notification via
ntfy.sh with a direct link to the post.

SETUP:
1. pip install requests
2. Install the "ntfy" app on your phone (App Store / Play Store) - free.
3. In the app, create/subscribe to a topic name (e.g. "mya1x-freelance-leads").
   Pick something random - anyone who knows the exact topic name can see it.
4. Fill in NTFY_TOPIC below with that name.
5. Edit SUBREDDITS and KEYWORDS to match what you're looking for.
6. Run it: python3 reddit_lead_monitor.py
   (See bottom of file for how to run this automatically on a schedule.)
"""

import requests
import time
import json
import os
import sys

# ============ CONFIG - EDIT THESE ============

NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "PUT-YOUR-RANDOM-TOPIC-NAME-HERE")

SUBREDDITS = [
    "forhire",
    "slavelabour",
    "smallbusiness",
    "Entrepreneur",
    "webdev",
    "marketing",
    "SEO",
    "digital_marketing",
    "PPC",
    "FacebookAds",
    "googleads",
    "TikTokMarketing",
    "socialmedia",
    "freelance",
    "juststart",
    "artificial",
]

# Keywords/phrases to match (case-insensitive). Post matches if ANY appear
# in the title or body. Tailored to: web design, Facebook ads, SEO,
# copywriting, social media management, TikTok ads, Google ads, AI services.
KEYWORDS = [
    # Web design
    "need a website",
    "need help with my website",
    "need a landing page",
    "looking for a web developer",
    "looking for a web designer",
    "need a wordpress",
    "shopify help",
    "website redesign",
    # Facebook / TikTok / Google ads
    "looking for a marketer",
    "need help with marketing",
    "need help with ads",
    "ads aren't converting",
    "ads not converting",
    "need someone to run my ads",
    "facebook ads help",
    "meta ads help",
    "tiktok ads help",
    "google ads help",
    "ppc help",
    "need a media buyer",
    "roas is bad",
    # SEO
    "seo help",
    "need seo",
    "ranking on google",
    "not ranking on google",
    # Copywriting
    "need a copywriter",
    "need help with copywriting",
    "need sales copy",
    "email copywriter",
    # Social media management
    "need social media help",
    "need a social media manager",
    "manage my instagram",
    "manage my tiktok",
    # AI services
    "need ai help",
    "ai automation",
    "chatbot for my business",
    "need an ai chatbot",
    # General freelancing help
    "need a freelancer",
    "looking to hire",
    "need help with freelancing",
    "freelance advice needed",
]

# How far back to look each run (in hours). Keep small since this runs often.
LOOKBACK_HOURS = 2

# ============ END CONFIG ============

SEEN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "seen_posts.json")
HEADERS = {"User-Agent": "lead-monitor-script/1.0 (personal use)"}


def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r") as f:
            return set(json.load(f))
    return set()


def save_seen(seen_ids):
    # Keep the file from growing forever - cap at last 2000 ids
    trimmed = list(seen_ids)[-2000:]
    with open(SEEN_FILE, "w") as f:
        json.dump(trimmed, f)


def search_subreddit(subreddit, keyword, seen_ids, cutoff_ts):
    """Search a subreddit for a keyword using Reddit's public search JSON endpoint."""
    url = f"https://www.reddit.com/r/{subreddit}/search.json"
    params = {
        "q": keyword,
        "restrict_sr": 1,
        "sort": "new",
        "limit": 15,
    }
    matches = []
    try:
        resp = requests.get(url, headers=HEADERS, params=params, timeout=10)
        if resp.status_code != 200:
            print(f"  [warn] {subreddit} returned {resp.status_code}, skipping")
            return matches
        data = resp.json()
    except Exception as e:
        print(f"  [warn] failed to fetch r/{subreddit} for '{keyword}': {e}")
        return matches

    for child in data.get("data", {}).get("children", []):
        post = child.get("data", {})
        post_id = post.get("id")
        created = post.get("created_utc", 0)

        if not post_id or post_id in seen_ids:
            continue
        if created < cutoff_ts:
            continue

        matches.append(post)

    return matches


def send_push(title, message, url):
    try:
        requests.post(
            f"https://ntfy.sh/{NTFY_TOPIC}",
            data=message.encode("utf-8"),
            headers={
                "Title": title.encode("utf-8"),
                "Click": url,
                "Priority": "default",
            },
            timeout=10,
        )
        print(f"  [sent] {title}")
    except Exception as e:
        print(f"  [error] failed to send notification: {e}")


def main():
    if NTFY_TOPIC == "PUT-YOUR-RANDOM-TOPIC-NAME-HERE":
        print("ERROR: Set NTFY_TOPIC at the top of the script before running.")
        sys.exit(1)

    seen_ids = load_seen()
    cutoff_ts = time.time() - (LOOKBACK_HOURS * 3600)
    new_matches = 0

    for subreddit in SUBREDDITS:
        for keyword in KEYWORDS:
            matches = search_subreddit(subreddit, keyword, seen_ids, cutoff_ts)
            for post in matches:
                post_id = post["id"]
                title = post.get("title", "(no title)")
                permalink = "https://www.reddit.com" + post.get("permalink", "")
                subreddit_name = post.get("subreddit", subreddit)

                send_push(
                    title=f"Lead in r/{subreddit_name}",
                    message=title,
                    url=permalink,
                )
                seen_ids.add(post_id)
                new_matches += 1

            # Be polite to Reddit's servers
            time.sleep(1.5)

    save_seen(seen_ids)
    print(f"Done. {new_matches} new lead(s) found this run.")


if __name__ == "__main__":
    main()

# ============================================================
# HOW TO RUN THIS AUTOMATICALLY (pick one):
#
# OPTION A - Your own computer (Mac/Linux), runs every 15 min:
#   Run: crontab -e
#   Add this line:
#   */15 * * * * /usr/bin/python3 /full/path/to/reddit_lead_monitor.py >> /full/path/to/log.txt 2>&1
#
# OPTION B - Free cloud, no computer needed to stay on (recommended):
#   Use GitHub Actions. Put this script in a GitHub repo, add a
#   .github/workflows/monitor.yml file that runs on a schedule (cron) and
#   calls `python reddit_lead_monitor.py`. Runs free on GitHub's servers.
#   Ask me and I'll generate that workflow file for you.
#
# OPTION C - Windows Task Scheduler:
#   Create a basic task that runs `python reddit_lead_monitor.py` every 15 min.
# ============================================================
