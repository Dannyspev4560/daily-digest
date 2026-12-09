"""Build today's digest: fetch sources -> let Claude pick and summarize -> write data/<date>.json.

Usage:
  python agent/digest.py            # normal run (needs OPENROUTER_API_KEY or ANTHROPIC_API_KEY)
  python agent/digest.py --dry-run  # no model call; takes the newest items per section (for testing)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import os
import re
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import sources  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
IL = ZoneInfo("Asia/Jerusalem")
US_EAST = ZoneInfo("America/New_York")
MAX_AGE_HOURS = 48
HEBREW = re.compile(r"[֐-׿]")

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("digest")


def recent_urls(days: int) -> set[str]:
    """Links shown on previous days (today's file is ignored, so a re-run can rebuild today)."""
    urls = set()
    today = dt.datetime.now(IL).date().isoformat()
    for f in [f for f in sorted(DATA.glob("20*.json")) if f.stem != today][-days:]:
        day = json.loads(f.read_text())
        for item in [day.get("top_story") or {}] + [i for s in day.get("sections", []) for i in s["items"]]:
            for key in ("url", "gnews_url"):
                if item.get(key):
                    urls.add(item[key])
    return urls


def collect(cfg) -> dict[str, list[dict]]:
    now = dt.datetime.now(dt.timezone.utc)
    seen = recent_urls(cfg.get("dedupe_days", 3))
    cache: dict[str, list] = {}
    by_section = {}
    for sec in cfg["sections"]:
        items, urls = [], set()
        for spec in sec.get("feeds", []):
            if spec not in cache:
                try:
                    cache[spec] = sources.fetch_spec(spec)
                    log.info("%-60s %3d items", spec[:60], len(cache[spec]))
                except Exception as exc:  # noqa: BLE001
                    log.warning("%-60s FAILED: %s", spec[:60], exc)
                    cache[spec] = []
            for it in cache[spec]:
                pub = it.get("published")
                if pub and (now - pub).total_seconds() > MAX_AGE_HOURS * 3600:
                    continue
                if it["url"] in seen or it["url"] in urls:
                    continue
                urls.add(it["url"])
                items.append(it)
        by_section[sec["key"]] = items[:60]
    return by_section


def build_prompt(cfg, candidates):
    lines = []
    for sec in cfg["sections"]:
        lines.append(f"\n## Section `{sec['key']}` — {sec['title']}\nWhat belongs here: {sec['brief'].strip()}")
        if sec.get("tickers"):
            names = [t["label"] if isinstance(t, dict) else t for t in sec["tickers"]]
            lines.append(f"Watchlist: {', '.join(names)}")
        for it in candidates[sec["key"]]:
            when = it["published"].strftime("%Y-%m-%d") if it.get("published") else "?"
            snippet = f" — {it['snippet']}" if it.get("snippet") else ""
            lines.append(f"[{it['id']}] {it['title']} ({it['source']}, {when}){snippet}")
    return f"""You are editing a personal daily tech digest for one reader.

About the reader:
{cfg['about_me'].strip()}

Below are today's candidate items, grouped by section. Each has an id in brackets.

Your job:
1. Pick the single most important item for this reader as the top story.
2. For each section pick at most {cfg.get('max_items_per_section', 5)} items worth his time. Fewer is fine;
   an empty section is fine. Merge duplicates (same story from several outlets) by choosing the best source.
3. Write a summary for each pick: 1-2 plain, factual sentences in English. Concrete numbers and names.
4. Headlines: keep Hebrew headlines in Hebrew exactly as given. Otherwise you may tighten the headline (max ~12 words).
5. Where a section says so, add a `why` line: one short sentence on how it helps the reader's work.

Style rules: no emojis, no exclamation marks, no hype words (game-changer, revolutionary, groundbreaking,
huge, insane). Do not invent facts that are not in the item. Only use ids from the list.
{''.join(lines)}
"""


TOOL = {
    "name": "publish_digest",
    "description": "Publish today's digest.",
    "input_schema": {
        "type": "object",
        "properties": {
            "top_story": {
                "type": "object",
                "properties": {"id": {"type": "string"}, "title": {"type": "string"},
                               "summary": {"type": "string"}, "why": {"type": "string"}},
                "required": ["id", "title", "summary"],
            },
            "sections": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "key": {"type": "string"},
                        "items": {"type": "array", "items": {
                            "type": "object",
                            "properties": {"id": {"type": "string"}, "title": {"type": "string"},
                                           "summary": {"type": "string"}, "why": {"type": "string"}},
                            "required": ["id", "title", "summary"],
                        }},
                    },
                    "required": ["key", "items"],
                },
            },
        },
        "required": ["top_story", "sections"],
    },
}


def _parse_json(text: str):
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        return json.loads(text[start:end + 1])
    raise RuntimeError(f"model returned no digest: {text[:500]}")


def ask_claude_subscription(cfg, candidates):
    """Run the editor step through Claude Code (`claude -p`), billed to the Claude subscription
    behind CLAUDE_CODE_OAUTH_TOKEN instead of an API key."""
    import subprocess

    prompt = build_prompt(cfg, candidates) + """
Answer with only a JSON object, no prose and no code fences, in exactly this shape:
{"top_story": {"id": "c1", "title": "...", "summary": "...", "why": "..."},
 "sections": [{"key": "<section key>", "items": [{"id": "c2", "title": "...", "summary": "...", "why": "..."}]}]}
`why` is optional. Do not use any tools.
"""
    cmd = ["claude", "-p", "--output-format", "json", "--model", cfg.get("claude_code_model", "sonnet")]
    run = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=900)
    if run.returncode != 0:
        raise RuntimeError(f"claude -p failed ({run.returncode}): {run.stderr[-800:] or run.stdout[-800:]}")
    out = json.loads(run.stdout)
    if out.get("is_error"):
        raise RuntimeError(f"claude -p error: {str(out.get('result'))[:800]}")
    log.info("claude code usage: %s, cost-equivalent $%s", out.get("usage"), out.get("total_cost_usd"))
    return _parse_json(out.get("result", ""))


def ask_model(cfg, candidates):
    if os.getenv("CLAUDE_CODE_OAUTH_TOKEN"):
        return ask_claude_subscription(cfg, candidates)

    import anthropic

    if os.getenv("OPENROUTER_API_KEY"):
        # OpenRouter speaks the Anthropic Messages API at this base URL
        client = anthropic.Anthropic(base_url="https://openrouter.ai/api",
                                     auth_token=os.environ["OPENROUTER_API_KEY"], api_key=None)
        model = cfg.get("openrouter_model", "anthropic/claude-sonnet-5.5")
    else:
        client = anthropic.Anthropic()
        model = cfg.get("model", "claude-sonnet-5-5")
    msg = client.messages.create(
        model=model,
        max_tokens=8000,
        tools=[TOOL],
        tool_choice={"type": "auto"},  # forced tool use isn't supported for every model on OpenRouter
        messages=[{"role": "user", "content": build_prompt(cfg, candidates)
                   + "\nReturn the result by calling the publish_digest tool."}],
    )
    log.info("model usage: %s", msg.usage)
    for block in msg.content:
        if block.type == "tool_use":
            return block.input
    # fallback: the model answered with JSON text instead of a tool call
    return _parse_json("".join(b.text for b in msg.content if b.type == "text"))


def fake_model(cfg, candidates):
    secs, top = [], None
    for sec in cfg["sections"]:
        picks = candidates[sec["key"]][: cfg.get("max_items_per_section", 5)]
        secs.append({"key": sec["key"], "items": [
            {"id": it["id"], "title": it["title"], "summary": it.get("snippet") or it["title"]} for it in picks]})
        if not top and picks:
            top = dict(secs[-1]["items"][0])
    return {"top_story": top or {}, "sections": secs}


def resolve(pick, index):
    src = index.get(pick.get("id"))
    if not src:
        return None
    title = pick.get("title") or src["title"]
    if HEBREW.search(src["title"]):
        title = src["title"]  # never let the model rewrite Hebrew headlines
    out = {"title": title, "summary": pick.get("summary", ""), "url": src["url"], "source": src["source"],
           "lang": "he" if HEBREW.search(title) else "en", "image": src.get("image")}
    if pick.get("why"):
        out["why"] = pick["why"]
    if src.get("discussion"):
        out["discussion"] = src["discussion"]
    return out


def resolve_google_news(items):
    """Swap Google News redirect links for the real article URLs (keeps the original for dedupe)."""
    todo = [i for i in items if i and "news.google.com" in i["url"]]
    if not todo:
        return
    try:
        from googlenewsdecoder import gnewsdecoder
        results = gnewsdecoder([i["url"] for i in todo], timeout=15)
    except Exception as exc:  # noqa: BLE001
        log.warning("google news decode failed: %s", exc)
        return
    ok = 0
    for item, res in zip(todo, results):
        if res.get("success") and res.get("decoded_url"):
            item["gnews_url"], item["url"] = item["url"], res["decoded_url"]
            ok += 1
    log.info("google news links resolved: %d of %d", ok, len(todo))


def add_images(items):
    """Fill missing thumbnails from each article's og:image, in parallel."""
    from concurrent.futures import ThreadPoolExecutor

    todo = [i for i in items if i and not i.get("image")]
    with ThreadPoolExecutor(max_workers=8) as pool:
        for item, img in zip(todo, pool.map(lambda i: sources.page_image(i["url"]), todo)):
            item["image"] = img
    log.info("images: %d of %d items", sum(1 for i in items if i and i.get("image")), len([i for i in items if i]))


def model_label(cfg, dry_run):
    if dry_run:
        return "dry-run"
    if os.getenv("CLAUDE_CODE_OAUTH_TOKEN"):
        return "claude-code:" + cfg.get("claude_code_model", "sonnet")
    if os.getenv("OPENROUTER_API_KEY"):
        return cfg.get("openrouter_model")
    return cfg.get("model")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    cfg = yaml.safe_load((ROOT / "interests.yaml").read_text())
    DATA.mkdir(exist_ok=True)
    now = dt.datetime.now(IL)
    today = now.date().isoformat()

    candidates = collect(cfg)
    index, n = {}, 0
    for key, items in candidates.items():
        for it in items:
            n += 1
            it["id"] = f"c{n}"
            index[it["id"]] = it
    log.info("%d candidates total", n)

    result = fake_model(cfg, candidates) if args.dry_run else ask_model(cfg, candidates)

    top = resolve(result.get("top_story") or {}, index)
    used = {top["url"]} if top else set()
    sections = []
    for sec in cfg["sections"]:
        picked = next((s for s in result["sections"] if s["key"] == sec["key"]), {"items": []})
        items = []
        for p in picked["items"]:
            r = resolve(p, index)
            if r and r["url"] not in used:
                used.add(r["url"])
                items.append(r)
        entry = {"key": sec["key"], "title": sec["title"], "items": items}
        if sec.get("nba"):
            us_date = (dt.datetime.now(US_EAST) - dt.timedelta(hours=8)).date()  # last night's games
            try:
                entry["games"] = sources.nba_games(sec["nba"]["teams"], sec["nba"]["player"], us_date)
            except Exception as exc:  # noqa: BLE001
                log.warning("nba games failed: %s", exc)
        if sec.get("tickers"):
            entry["quotes"] = sources.quotes(sec["tickers"])
        sections.append(entry)

    if not args.dry_run:
        picked = [top] + [i for s in sections for i in s["items"]]
        resolve_google_news(picked)
        add_images(picked)

    day = {
        "date": today,
        "generated_at": now.isoformat(timespec="minutes"),
        "model": model_label(cfg, args.dry_run),
        "top_story": top,
        "sections": sections,
    }
    (DATA / f"{today}.json").write_text(json.dumps(day, ensure_ascii=False, indent=1))

    dates = sorted({f.stem for f in DATA.glob("20*.json")}, reverse=True)
    (DATA / "index.json").write_text(json.dumps({"dates": dates}, indent=1))
    log.info("wrote data/%s.json", today)


if __name__ == "__main__":
    main()
