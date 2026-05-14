# test

import os, re, time, requests
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from datetime import datetime

START_URL = "https://tollperks.com/rewards/"
DISCORD_WEBHOOK = os.environ.get("DISCORD_WEBHOOK")
USER_AGENT = "Mozilla/5.0 (compatible; TollPerksChecker/1.1)"
REQUEST_DELAY = 0.6

INCLUDE = re.compile(r"\b(gift\s*card|e[-\s]?gift|egift|prepaid\s*card|visa\s*card|mastercard\s*card|reward\s*card|digital\s*card)\b", re.I)
EXCLUDE = re.compile(r"enter\s+to\s+win", re.I)
SEEN_FILE = "seen_urls.txt"

def load_seen():
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            return set(x.strip() for x in f if x.strip())
    except FileNotFoundError:
        return set()

def save_seen(seen):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        for u in sorted(seen): f.write(u+"\n")

def soup(session, url):
    r = session.get(url, headers={"User-Agent": USER_AGENT}, timeout=20)
    r.raise_for_status()
    return BeautifulSoup(r.text, "html.parser")

def is_reward_link(a):
    href = (a.get("href") or "").strip()
    if not href or href.startswith(("#","mailto:","tel:","javascript:")):
        return False
    p = urlparse(href).path.lower()
    return ("/rewards/" in p and not p.rstrip("/").endswith("/rewards")
            and all(tok not in p for tok in ("/category/","/tag/","/page/")))

def text_of(el):
    return " ".join(el.get_text(" ", strip=True).split())

def next_link(s, base):
    a = s.find("a", rel=lambda v: v and "next" in v.lower())
    return urljoin(base, a["href"]) if a and a.get("href") else None

def iterate_pages(session, start):
    seen, url = set(), start
    while url and url not in seen:
        seen.add(url)
        s = soup(session, url)
        yield url, s
        url = next_link(s, url)

def scrape():
    session = requests.Session()
    results, seen_local = [], set()
    for page_url, s in iterate_pages(session, START_URL):
        for a in s.select("a"):
            if not is_reward_link(a): continue
            u = urljoin(page_url, a["href"])
            if u in seen_local: continue
            seen_local.add(u)

            t = text_of(a) or ""
            if not t:
                p = a.find_parent(["article","div","li"])
                if p: t = text_of(p)

            if INCLUDE.search(t) and not EXCLUDE.search(t):
                results.append({"title": t.strip(), "url": u, "found_on": page_url})
        time.sleep(REQUEST_DELAY)
    return results

def send_discord(items):
    if not DISCORD_WEBHOOK or not items:
        return
    lines = [f"🎁 **{x['title']}**\n{x['url']}\n" for x in items]
    msg = "\n".join(lines)
    if len(msg) > 1900: msg = msg[:1900] + "\n… (truncated)"
    try:
        r = requests.post(DISCORD_WEBHOOK, json={"username":"TollPerks Bot", "content":msg}, timeout=12)
        r.raise_for_status()
        print("Sent to Discord.")
    except Exception as e:
        print("Discord send failed:", e)

def main():
    print("Running at", datetime.utcnow().isoformat(), "UTC")
    seen = load_seen()
    found = scrape()
    new  = [x for x in found if x["url"] not in seen]
    if new:
        print(f"Found {len(new)} new.")
        send_discord(new)
        for x in new: seen.add(x["url"])
        save_seen(seen)
    else:
        print("No new gift-card rewards.")

if __name__ == "__main__":
    main()
