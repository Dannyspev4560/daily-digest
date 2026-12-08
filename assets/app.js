(() => {
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const isHe = (s) => /[֐-׿]/.test(s || "");
  const dirOf = (s) => (isHe(s) ? "rtl" : "auto");
  const demo = new URLSearchParams(location.search).has("demo") || !!window.DEMO_DATA;
  const SAVED_KEY = "digest.saved";

  let dates = [];
  let currentDay = null;

  // ---------- storage (per browser; fails soft) ----------
  function loadSaved() {
    try { return JSON.parse(localStorage.getItem(SAVED_KEY)) || []; } catch { return []; }
  }
  function storeSaved(list) {
    try { localStorage.setItem(SAVED_KEY, JSON.stringify(list)); } catch { /* private mode */ }
  }
  let saved = loadSaved();
  const isSaved = (url) => saved.some((s) => s.url === url);

  async function getJSON(path) {
    const r = await fetch(path, { cache: "no-cache" });
    if (!r.ok) throw new Error(`${path}: ${r.status}`);
    return r.json();
  }
  const fmtDate = (iso, opts = { weekday: "long", day: "numeric", month: "long" }) =>
    new Date(iso + "T12:00:00").toLocaleDateString("en-GB", opts);

  // ---------- pieces ----------
  function thumb(it) {
    const initial = esc((it.source || "?").replace(/^r\//, "").trim().charAt(0).toUpperCase());
    if (it.image) {
      return `<div class="thumb"><img src="${esc(it.image)}" alt="" loading="lazy" referrerpolicy="no-referrer"
        onerror="this.parentNode.innerHTML='<span>${initial}</span>'"></div>`;
    }
    return `<div class="thumb" aria-hidden="true"><span>${initial}</span></div>`;
  }

  function card(it, sectionTitle) {
    const pressed = isSaved(it.url);
    return `<article class="card">
      <div>
        <h3 dir="${dirOf(it.title)}"><a href="${esc(it.url)}" target="_blank" rel="noopener">${esc(it.title)}</a></h3>
        <p class="sum">${esc(it.summary)}</p>
        ${it.why ? `<p class="why">${esc(it.why)}</p>` : ""}
        <span class="src" dir="auto">${esc(it.source)}</span>
        <div class="actions">
          <a class="pill" href="${esc(it.url)}" target="_blank" rel="noopener">Read more</a>
          <button class="pill save" type="button" aria-pressed="${pressed}"
            data-url="${esc(it.url)}" data-section="${esc(sectionTitle)}">${pressed ? "Saved" : "Save"}</button>
          ${it.discussion ? `<a class="pill" href="${esc(it.discussion)}" target="_blank" rel="noopener">Discussion</a>` : ""}
        </div>
      </div>
      ${thumb(it)}
    </article>`;
  }

  function game(g) {
    const side = (s) => `<span class="${g.final && !s.winner ? "lose" : ""}">${esc(s.abbr)} ${esc(s.score ?? "")}</span>`;
    const p = g.player_line;
    let line = "";
    if (p && p.dnp) line = `<div class="statline">${esc(p.name)} did not play</div>`;
    else if (p) line = `<div class="statline"><b>${esc(p.name)}</b> ${esc(p.pts)} points, ${esc(p.reb)} rebounds, ${esc(p.ast)} assists in ${esc(p.min)} minutes (${esc(p.fg)} FG)</div>`;
    return `<a class="game" href="${esc(g.url)}" target="_blank" rel="noopener">
      <div class="score">${side(g.away)}<span class="status">${esc(g.status)}</span>${side(g.home)}</div>${line}</a>`;
  }

  function quote(q) {
    const c = q.change_pct;
    const cls = c == null ? "" : c >= 0 ? "up" : "down";
    const price = Number(q.price).toLocaleString("en-US", { maximumFractionDigits: 2 });
    return `<div class="quote"><b>${esc(q.symbol)}</b><span class="px">${esc(price)}</span>
      <span class="chg ${cls}">${c == null ? "" : (c > 0 ? "+" : "") + c.toFixed(2) + "%"}</span></div>`;
  }

  // ---------- views ----------
  function setView(view) {
    document.querySelectorAll("[data-view]").forEach((a) => a.classList.toggle("active", a.dataset.view === view));
    $("daynav").hidden = view !== "today";
    if (view !== "today") $("tabs").innerHTML = "";
  }

  function renderDay(day) {
    currentDay = day;
    setView("today");
    $("title").textContent = fmtDate(day.date);
    const t = day.generated_at ? new Date(day.generated_at) : null;
    $("meta").textContent = demo ? "Sample data" : t ? `Updated ${t.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })}` : "";
    document.title = `Digest, ${fmtDate(day.date)}`;

    const sections = day.sections.filter((s) => s.items.length || (s.games || []).length || (s.quotes || []).length);
    let html = "";
    const ts = day.top_story;
    if (ts) {
      html += `<article class="lead${ts.image ? "" : " no-img"}">
        <div class="lead-text">
          <h2 dir="${dirOf(ts.title)}"><a href="${esc(ts.url)}" target="_blank" rel="noopener">${esc(ts.title)}</a></h2>
          <p>${esc(ts.summary)}</p>
          ${ts.why ? `<p class="why">${esc(ts.why)}</p>` : ""}
          <span class="src" dir="auto">${esc(ts.source)}</span>
        </div>
        ${ts.image ? `<img class="lead-img" src="${esc(ts.image)}" alt="" referrerpolicy="no-referrer" onerror="this.remove()">` : ""}
      </article>`;
    }
    html += `<div class="sections">` + sections.map((s) => `
      <section class="section" id="${esc(s.key)}">
        <h2>${esc(s.title)}</h2>
        ${(s.quotes || []).length ? `<div class="quotes">${s.quotes.map(quote).join("")}</div>` : ""}
        ${(s.games || []).map(game).join("")}
        <div class="cards">${s.items.map((it) => card(it, s.title)).join("")}</div>
      </section>`).join("") + `</div>`;
    if (!ts && !sections.length) html = `<p class="empty">Nothing passed the filter for this day.</p>`;
    $("main").innerHTML = html;

    $("tabs").innerHTML = `<div class="tabs-inner">` +
      sections.map((s) => `<a href="#${esc(s.key)}" data-key="${esc(s.key)}">${esc(s.title)}</a>`).join("") + `</div>`;
    watchTabs();
    updateDayNav(day.date);
  }

  function renderSaved() {
    setView("saved");
    $("title").textContent = "Saved";
    $("meta").textContent = saved.length ? `${saved.length} saved on this device` : "";
    document.title = "Saved";
    $("main").innerHTML = saved.length
      ? `<div class="shelf">${saved.map((s) => `<a href="${esc(s.url)}" target="_blank" rel="noopener">
          ${thumb(s)}
          <h3 dir="${dirOf(s.title)}">${esc(s.title)}</h3>
          <p>${esc(s.section)}</p>
          <time>${esc(fmtDate(s.date, { day: "numeric", month: "short", year: "numeric" }))}</time>
        </a>`).join("")}</div>`
      : `<p class="empty">Nothing saved yet. Tap Save on any story to keep it here.</p>`;
  }

  function renderArchive() {
    setView("archive");
    $("title").textContent = "Archive";
    $("meta").textContent = dates.length ? `${dates.length} days` : "";
    document.title = "Archive";
    $("main").innerHTML = dates.length
      ? `<ul class="archive">${dates.map((d) => `<li><a href="#${esc(d)}">${esc(fmtDate(d))}<span>${esc(d.slice(0, 4))}</span></a></li>`).join("")}</ul>`
      : `<p class="empty">No past days yet. The first digest appears after the daily workflow runs.</p>`;
  }

  // ---------- behaviour ----------
  document.addEventListener("click", (e) => {
    const btn = e.target.closest(".save");
    if (!btn || !currentDay) return;
    const url = btn.dataset.url;
    if (isSaved(url)) {
      saved = saved.filter((s) => s.url !== url);
    } else {
      const all = [currentDay.top_story, ...currentDay.sections.flatMap((s) => s.items)].filter(Boolean);
      const it = all.find((i) => i.url === url);
      if (it) saved.unshift({ title: it.title, url: it.url, source: it.source, image: it.image || null,
        section: btn.dataset.section, date: currentDay.date });
    }
    storeSaved(saved);
    const on = isSaved(url);
    btn.setAttribute("aria-pressed", on);
    btn.textContent = on ? "Saved" : "Save";
  });

  function watchTabs() {
    const links = [...document.querySelectorAll(".tabs a")];
    const set = (key) => links.forEach((a) => a.classList.toggle("active", a.dataset.key === key));
    links.forEach((a) => a.addEventListener("click", (e) => {
      e.preventDefault();
      document.getElementById(a.dataset.key).scrollIntoView();
      set(a.dataset.key);
    }));
    if (links[0]) set(links[0].dataset.key);
    const obs = new IntersectionObserver((entries) => {
      const vis = entries.filter((x) => x.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
      if (vis[0]) set(vis[0].target.id);
    }, { rootMargin: "-56px 0px -60% 0px" });
    document.querySelectorAll(".section").forEach((s) => obs.observe(s));
  }

  function updateDayNav(current) {
    const i = dates.indexOf(current);
    $("prev").disabled = i < 0 || i >= dates.length - 1;
    $("next").disabled = i <= 0;
    $("prev").onclick = () => { location.hash = dates[i + 1]; };
    $("next").onclick = () => { location.hash = i === 1 ? "" : dates[i - 1]; };
  }

  async function showDay(date) {
    if (demo) return renderDay(window.DEMO_DATA || (await getJSON("data/demo.json")));
    if (!dates.length) {
      setView("today");
      $("title").textContent = "Today";
      $("main").innerHTML = `<p class="empty">No digest yet. Run the Daily digest workflow in GitHub Actions to create the first one.</p>`;
      $("prev").disabled = $("next").disabled = true;
      return;
    }
    try {
      renderDay(await getJSON(`data/${date}.json`));
      window.scrollTo(0, 0);
    } catch {
      $("main").innerHTML = `<p class="empty">Could not load ${esc(date)}. Pick another day from the archive.</p>`;
    }
  }

  function route() {
    const h = decodeURIComponent(location.hash.slice(1));
    if (h === "saved") return renderSaved();
    if (h === "archive") return renderArchive();
    if (/^\d{4}-\d{2}-\d{2}$/.test(h) && dates.includes(h)) return showDay(h);
    if (currentDay && document.getElementById(h)) return; // section anchor
    return showDay(dates[0]);
  }

  async function start() {
    if (!demo) {
      try { dates = (await getJSON("data/index.json")).dates || []; } catch { dates = []; }
    } else {
      dates = [(window.DEMO_DATA || {}).date || "2026-12-07"];
    }
    window.addEventListener("hashchange", route);
    route();
  }

  start();
})();
