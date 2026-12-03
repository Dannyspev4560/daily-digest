# Design rules

Read this before changing anything in `index.html` or `assets/`.

## Who reads it
One person, mostly on a phone, once in the morning. The page should take about two minutes to read.

## Layout
- Mobile first. Design and check at 390px wide before desktop.
- Order: date header, sticky section tabs, top story, then sections in the order of `interests.yaml`.
- Phone: one column. Each item shows headline, one-line teaser and source; tapping expands the full summary, the "why" line and links.
- Desktop (52rem and wider): the same content in two columns. Never add content that exists only on desktop.
- Sections with nothing in them are hidden, not padded.
- The top story is the only large element on the page.

## Look
- Clean and quiet. No emojis anywhere (UI or summaries), no gradients, glows, sparkle icons or chat bubbles.
- No ALL-CAPS labels, no decorative eyebrows above headings, no numbered markers.
- One typeface: Rubik (supports Hebrew and Latin). Weights 400, 500, 600 only.
- Palette lives in CSS variables at the top of `assets/style.css`: light and dark follow the system setting.
  One accent color (`--accent`), used for the top-story rule, "why" lines and links. Green and red only for price moves.
- Structure comes from type size, weight and spacing; thin rules between items, not boxed cards.
  Surfaces (white blocks) are used only for the top story, game scores and stock quotes.
- Motion only in response to a tap (expand/collapse). Respect reduced motion.

## Language
- Summaries in English. Hebrew headlines stay in Hebrew and render right-to-left (`dir="rtl"`/`dir="auto"`).
- UI copy in plain sentence case.

## Accessibility floor
- Visible keyboard focus, tap targets at least 40px, contrast at least 4.5:1 for body text in both themes.
