"""Source fetchers. Each returns a list of candidate dicts:
{title, url, source, published (datetime|None), snippet}
Every fetcher fails soft: errors are logged and an empty list is returned.
"""
from __future__ import annotations

import datetime as dt
import html
import logging
import os
import re
import urllib.parse

import feedparser
import requests

log = logging.getLogger("digest")
UA = {"User-Agent": "Mozilla/5.0 (daily-digest bot; +https://github.com/Dannyspev4560/daily-digest)"}
TIMEOUT = 20
UTC = dt.timezone.utc


def _get(url, **kw):
    headers = {**UA, **kw.pop("headers", {})}
    r = requests.get(url, headers=headers, timeout=TIMEOUT, **kw)
    r.raise_for_status()
    return r


def _clean(text: str | None, limit: int = 320) -> str:
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(re.sub(r"\s+", " ", text)).strip()
    return text[:limit]


def _entry_time(e):
    for key in ("published_parsed", "updated_parsed"):
        t = e.get(key)
        if t:
            return dt.datetime(*t[:6], tzinfo=UTC)
    return None


IMG_SRC = re.compile(r'<img[^>]+src=["\']([^"\']+)["\']', re.I)
OG_IMAGE = re.compile(
    r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\'][^>]*content=["\']([^"\']+)["\']'
    r'|<meta[^>]+content=["\']([^"\']+)["\'][^>]*(?:property|name)=["\'](?:og:image|twitter:image)["\']', re.I)


def _entry_image(e):
    for key in ("media_thumbnail", "media_content"):
        for m in e.get(key) or []:
            if m.get("url") and (key == "media_thumbnail" or "image" in (m.get("type") or "image") or m.get("medium") == "image"):
                return m["url"]
    for enc in e.get("enclosures") or []:
        if (enc.get("type") or "").startswith("image") and enc.get("href"):
            return enc["href"]
    for blob in [e.get("summary")] + [c.get("value") for c in e.get("content") or []]:
        m = IMG_SRC.search(blob or "")
        if m and m.group(1).startswith("http"):
            return m.group(1)
    return None


def page_image(url: str):
    """Best-effort og:image lookup for an article page (reads at most ~300 KB)."""
    if "news.google.com" in url:
        return None  # redirect pages without the article's metadata
    try:
        with requests.get(url, headers=UA, timeout=8, stream=True) as r:
            r.raise_for_status()
            if "html" not in r.headers.get("content-type", ""):
                return None
            head = r.raw.read(300_000, decode_content=True).decode("utf-8", "ignore")
    except Exception:  # noqa: BLE001
        return None
    m = OG_IMAGE.search(head)
    img = html.unescape(m.group(1) or m.group(2)) if m else None
    if img and img.startswith("//"):
        img = "https:" + img
    return img if img and img.startswith("http") else None


def rss(url: str, source: str | None = None, strip_source_suffix=False):
    r = _get(url)
    feed = feedparser.parse(r.content)
    name = source or _clean(feed.feed.get("title"), 60) or urllib.parse.urlparse(url).netloc
    out = []
    for e in feed.entries[:40]:
        title = _clean(e.get("title"), 200)
        src = name
        if strip_source_suffix:
            # Google News titles look like "Headline - Publisher"
            src = _clean((e.get("source") or {}).get("title"), 60) or name
            if src and title.endswith(" - " + src):
                title = title[: -len(src) - 3]
        if not title or not e.get("link"):
            continue
        out.append({
            "title": title,
            "url": e.link,
            "source": src,
            "published": _entry_time(e),
            "snippet": _clean(e.get("summary")),
            "image": _entry_image(e),
        })
    return out


_last_gnews = 0.0


def google_news(query: str, hebrew=False):
    """Google News search RSS. Spaced out and retried once, since it rate-limits bursts."""
    import time
    global _last_gnews
    wait = 2.0 - (time.monotonic() - _last_gnews)
    if wait > 0:
        time.sleep(wait)
    _last_gnews = time.monotonic()
    try:
        return _google_news(query, hebrew)
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 429:
            time.sleep(10)
            return _google_news(query, hebrew)
        raise


def _google_news(query: str, hebrew=False):
    if hebrew:
        params = {"q": query + " when:2d", "hl": "iw", "gl": "IL", "ceid": "IL:he"}
    else:
        params = {"q": query + " when:2d", "hl": "en-US", "gl": "US", "ceid": "US:en"}
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(params)
    items = rss(url, source="Google News", strip_source_suffix=True)
    for it in items:
        it["snippet"] = ""  # Google News snippets just repeat the title
    return items[:15]


def reddit(sub: str):
    return rss(f"https://www.reddit.com/r/{sub}/top/.rss?t=day", source=f"r/{sub}")[:15]


def hacker_news():
    r = _get("https://hn.algolia.com/api/v1/search", params={"tags": "front_page", "hitsPerPage": 40})
    out = []
    for h in r.json().get("hits", []):
        url = h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}"
        out.append({
            "title": h.get("title", ""),
            "url": url,
            "source": f"Hacker News ({h.get('points', 0)} points)",
            "published": dt.datetime.fromtimestamp(h.get("created_at_i", 0), UTC),
            "snippet": "",
            "discussion": f"https://news.ycombinator.com/item?id={h['objectID']}",
        })
    return out


def arxiv(terms: str):
    query = " OR ".join(f'abs:"{t.strip()}"' for t in terms.split("|") if t.strip())
    params = {"search_query": query, "sortBy": "submittedDate", "sortOrder": "descending", "max_results": 30}
    r = _get("https://export.arxiv.org/api/query", params=params)
    feed = feedparser.parse(r.content)
    return [{
        "title": _clean(e.title, 200),
        "url": e.link,
        "source": "arXiv",
        "published": _entry_time(e),
        "snippet": _clean(e.get("summary"), 400),
    } for e in feed.entries]


def hf_papers():
    r = _get("https://huggingface.co/api/daily_papers")
    out = []
    for p in r.json()[:30]:
        paper = p.get("paper", p)
        pid = paper.get("id")
        if not pid:
            continue
        out.append({
            "title": _clean(paper.get("title"), 200),
            "url": f"https://huggingface.co/papers/{pid}",
            "source": f"HF Papers ({paper.get('upvotes', 0)} upvotes)",
            "published": None,
            "snippet": _clean(paper.get("summary"), 400),
        })
    return out


def github_new(min_stars: str):
    """Fastest-rising brand-new repos: created in the last 7 days, sorted by stars, any topic."""
    since = (dt.date.today() - dt.timedelta(days=7)).isoformat()
    return _github_search(f"created:>{since} stars:>{int(min_stars or 200)}", per_page=25)


def _github_search(q: str, per_page=8):
    headers = {"Accept": "application/vnd.github+json"}
    if os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    r = _get("https://api.github.com/search/repositories",
             params={"q": q, "sort": "stars", "order": "desc", "per_page": per_page}, headers=headers)
    return [{
        "title": repo["full_name"],
        "url": repo["html_url"],
        "source": f"GitHub ({repo['stargazers_count']} stars)",
        "published": None,
        "snippet": _clean(repo.get("description"), 300),
        "image": f"https://opengraph.githubassets.com/1/{repo['full_name']}",
    } for repo in r.json().get("items", [])]


def show_hn():
    """Show HN posts from the last two days, most points first."""
    since = int((dt.datetime.now(UTC) - dt.timedelta(days=2)).timestamp())
    r = _get("https://hn.algolia.com/api/v1/search",
             params={"tags": "show_hn", "numericFilters": f"created_at_i>{since},points>40", "hitsPerPage": 25})
    out = []
    for h in r.json().get("hits", []):
        disc = f"https://news.ycombinator.com/item?id={h['objectID']}"
        out.append({
            "title": h.get("title", ""),
            "url": h.get("url") or disc,
            "source": f"Show HN ({h.get('points', 0)} points)",
            "published": dt.datetime.fromtimestamp(h.get("created_at_i", 0), UTC),
            "snippet": "",
            "discussion": disc,
        })
    return out


def hf_trending():
    """Trending models on Hugging Face."""
    r = _get("https://huggingface.co/api/models", params={"sort": "trendingScore", "limit": 15})
    return [{
        "title": m["id"],
        "url": f"https://huggingface.co/{m['id']}",
        "source": f"Hugging Face trending ({m.get('likes', 0)} likes)",
        "published": None,
        "snippet": " ".join(x for x in [m.get("pipeline_tag") or "", f"{m.get('downloads', 0)} downloads"] if x),
        "image": f"https://cdn-thumbnails.huggingface.co/social-thumbnails/models/{m['id']}.png",
    } for m in r.json()]


def github_trending(terms: str):
    since = (dt.date.today() - dt.timedelta(days=7)).isoformat()
    headers = {"Accept": "application/vnd.github+json"}
    if os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    out, seen = [], set()
    for term in [t.strip() for t in terms.split("|") if t.strip()]:
        q = f"{term} in:name,description,topics created:>{since} stars:>30"
        try:
            r = _get("https://api.github.com/search/repositories",
                     params={"q": q, "sort": "stars", "order": "desc", "per_page": 8}, headers=headers)
        except Exception as exc:  # noqa: BLE001
            log.warning("github search %r failed: %s", term, exc)
            continue
        for repo in r.json().get("items", []):
            if repo["html_url"] in seen:
                continue
            seen.add(repo["html_url"])
            out.append({
                "title": repo["full_name"],
                "url": repo["html_url"],
                "source": f"GitHub ({repo['stargazers_count']} stars)",
                "published": None,
                "snippet": _clean(repo.get("description"), 300),
                "image": f"https://opengraph.githubassets.com/1/{repo['full_name']}",
            })
    return out


def fetch_spec(spec: str):
    """Dispatch a feed spec string from interests.yaml."""
    if spec.startswith("http"):
        return rss(spec)
    kind, _, arg = spec.partition(":")
    return {
        "gnews": lambda: google_news(arg),
        "gnews-he": lambda: google_news(arg, hebrew=True),
        "reddit": lambda: reddit(arg),
        "hn": hacker_news,
        "show_hn": show_hn,
        "hf_trending": hf_trending,
        "github_new": lambda: github_new(arg),
        "arxiv": lambda: arxiv(arg),
        "hf_papers": hf_papers,
        "github_trending": lambda: github_trending(arg),
    }[kind]()


# ---------- structured data (not summarized by the model) ----------

ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"


def nba_games(teams: list[str], player: str, us_date: dt.date):
    """Results for the given team abbreviations on the given US date, plus a player stat line."""
    r = _get(f"{ESPN}/scoreboard", params={"dates": us_date.strftime("%Y%m%d")})
    games = []
    for ev in r.json().get("events", []):
        comp = ev["competitions"][0]
        sides = {c["team"]["abbreviation"]: c for c in comp["competitors"]}
        mine = [t for t in teams if t in sides]
        if not mine:
            continue
        home = next(c for c in comp["competitors"] if c["homeAway"] == "home")
        away = next(c for c in comp["competitors"] if c["homeAway"] == "away")
        game = {
            "team": mine[0],
            "status": comp["status"]["type"]["shortDetail"],
            "final": comp["status"]["type"]["completed"],
            "away": {"abbr": away["team"]["abbreviation"], "score": away.get("score"), "winner": away.get("winner", False)},
            "home": {"abbr": home["team"]["abbreviation"], "score": home.get("score"), "winner": home.get("winner", False)},
            "url": next((l["href"] for l in ev.get("links", []) if "boxscore" in l.get("rel", [])),
                        f"https://www.espn.com/nba/game/_/gameId/{ev['id']}"),
            "player_line": None,
        }
        if comp["status"]["type"]["completed"]:
            try:
                game["player_line"] = _player_line(ev["id"], player)
            except Exception as exc:  # noqa: BLE001
                log.warning("box score for %s failed: %s", ev["id"], exc)
        games.append(game)
    games.sort(key=lambda g: teams.index(g["team"]))
    return games


def _player_line(event_id: str, player: str):
    r = _get(f"{ESPN}/summary", params={"event": event_id})
    for team in r.json().get("boxscore", {}).get("players", []):
        for block in team.get("statistics", []):
            labels = block.get("labels", [])
            for a in block.get("athletes", []):
                name = a["athlete"]["displayName"]
                if player.lower() not in name.lower():
                    continue
                if not a.get("stats"):
                    return {"name": name, "dnp": True}
                s = dict(zip(labels, a["stats"]))
                return {"name": name, "min": s.get("MIN"), "pts": s.get("PTS"), "reb": s.get("REB"),
                        "ast": s.get("AST"), "fg": s.get("FG"), "3pt": s.get("3PT"), "pm": s.get("+/-")}
    return None


def quotes(tickers):
    """Daily change for each ticker. Entries are "NVDA" or {symbol: "^GSPC", label: "S&P 500"}."""
    out = []
    for t in tickers:
        symbol, label = (t["symbol"], t.get("label", t["symbol"])) if isinstance(t, dict) else (t, t)
        try:
            r = _get(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}",
                     params={"range": "5d", "interval": "1d"})
            res = r.json()["chart"]["result"][0]
            meta = res["meta"]
            closes = [c for c in res["indicators"]["quote"][0].get("close", []) if c is not None]
            price = meta.get("regularMarketPrice") or closes[-1]
            # previous session's close = second-to-last daily close
            prev = closes[-2] if len(closes) >= 2 else meta.get("chartPreviousClose")
            out.append({"symbol": label, "price": round(price, 2),
                        "change_pct": round((price - prev) / prev * 100, 2) if prev else None,
                        "currency": meta.get("currency", "USD")})
        except Exception as exc:  # noqa: BLE001
            log.warning("quote %s failed: %s", symbol, exc)
    return out
