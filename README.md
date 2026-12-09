# Daily digest

A personal morning briefing: Israeli tech, frontier AI, tools for agent and data work, NBA (Deni Avdija first, then the Rockets) and a stock watchlist.

Every morning a GitHub Action collects items from the sources in `interests.yaml`, asks Claude to pick and summarize what matters, and commits `data/<date>.json`. GitHub Pages serves the static page that renders it.

## Setup (once)

1. **Model access** (pick one): to use your **Claude subscription**, run `claude setup-token` on your computer and add the token as a repo secret named `CLAUDE_CODE_OAUTH_TOKEN`. Otherwise add an OpenRouter key as `OPENROUTER_API_KEY`. If both are set, the subscription is used.
   Old note: Settings → Secrets and variables → Actions → New repository secret: `OPENROUTER_API_KEY` (your OpenRouter key). Both the daily agent and `@claude` use it.
2. **Pages**: Settings → Pages → Source: *Deploy from a branch*, branch `main`, folder `/ (root)`.
   The site will be at `https://dannyspev4560.github.io/daily-digest/`.
3. **First run**: Actions → *Daily digest* → *Run workflow*. Check the log: each source prints how many items it returned, and broken feeds show `FAILED` (they're skipped, not fatal).
4. **Edit by describing**: make sure the Claude GitHub app has access to this repo. Then open an issue such as
   `@claude make the top story smaller on phones` and Claude opens a pull request. Only you can trigger it.

Preview the layout with sample data: `https://dannyspev4560.github.io/daily-digest/?demo`.

## Changing what shows up

Edit `interests.yaml` (or ask `@claude` to):

- `about_me` and each section's `brief` tell the model what you care about.
- `feeds` accept RSS/Atom URLs or shortcuts:
  `gnews:<query>`, `gnews-he:<Hebrew query>`, `reddit:<sub>`, `hn`, `arxiv:<term|term>`, `hf_papers`, `github_trending:<term|term>`.
- `tickers` under `stocks` is the watchlist (placeholder for now).
- `openrouter_model` (any OpenRouter model id), `max_items_per_section`, `dedupe_days`.

## Running locally

```bash
pip install -r agent/requirements.txt
python agent/digest.py --dry-run         # no model call, just the newest items
OPENROUTER_API_KEY=... python agent/digest.py
python -m http.server                    # then open http://localhost:8000
```

## Cost

One model call a day with roughly 10–30k input tokens. Expect a few dollars a month; set a credit limit on the key in OpenRouter.
