# Notes for Claude

This repo is Daniel's personal daily digest site.

- `interests.yaml`: what to collect and how to judge it (sections, feeds, tickers, NBA teams). Most content requests ("add a section for X", "more Israeli funding news", "drop r/LocalLLaMA") are edits here.
- `agent/digest.py` + `agent/sources.py`: the daily agent. Feed spec strings are dispatched in `sources.fetch_spec`.
- `index.html`, `assets/style.css`, `assets/app.js`: the static page (no build step). Data comes from `data/*.json`.
- `data/`: one JSON file per day plus `index.json`. Don't edit past days by hand. `data/demo.json` is sample data; preview with `index.html?demo`.

Rules:
- Follow `DESIGN.md` for every visual change. Check the phone layout (390px) first.
- Keep it simple: no frameworks, no build tools, no new services unless asked.
- Keep the page and the generated summaries free of emojis.
