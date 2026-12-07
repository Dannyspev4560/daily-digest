# Design rules

Read this before changing anything in `index.html` or `assets/`.

## Who reads it
One person, mostly on a phone, once in the morning. The page should take about two minutes to read.

## Layout
- Mobile first. Design and check at 390px wide before desktop.
- Phone: date header with previous/next day, sticky underlined section tabs, top story, sections, and a bottom navigation bar (Today, Saved, Archive).
- Top story: large bold serif headline, then its image (if any), then the summary. The only large element on the page.
- Every other item is an outlined card: bold headline, summary in mauve (up to 4 lines), source, then "Read more" and "Save" pill buttons; thumbnail on the right. No image means a quiet tile with the source's initial.
- Saved: two-column grid of tall thumbnails with headline, section and date. Saved items live in the browser (per device).
- Desktop (52rem and wider): same content in two columns; the bottom bar becomes links in the top bar. Never add content that exists only on desktop.
- Sections with nothing in them are hidden, not padded.

## Look
- Editorial news-reader style, based on the reference Daniel picked: white page, serif type throughout, thin outlined cards, one deep red accent.
- Typefaces: headlines in Fraunces (Latin) and Suez One (Hebrew); text in Newsreader (Latin) and David Libre (Hebrew). Headlines weight 600, text 400/500.
- Colors are CSS variables at the top of `assets/style.css`; light and dark follow the system setting.
  Ink for headlines, mauve (`--body`) for summaries, grey for meta, red (`--accent`) only for the active nav item, "why" lines and saved state.
  Green/red only for price moves.
- No emojis anywhere (UI or summaries), no gradients, glows, sparkle icons or chat bubbles. Icons are thin line SVGs.
- No ALL-CAPS labels, no decorative eyebrows, no numbered markers.
- Motion only in response to a tap. Respect reduced motion.

## Language
- Summaries in English. Hebrew headlines stay in Hebrew and render right-to-left (`dir="rtl"`/`dir="auto"`).
- UI copy in plain sentence case.

## Accessibility floor
- Visible keyboard focus, tap targets at least 40px, contrast at least 4.5:1 for body text in both themes.
