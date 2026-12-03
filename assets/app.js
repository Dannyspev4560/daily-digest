(() => {
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const isHe = (s) => /[֐-׿]/.test(s || "");
  const params = new URLSearchParams(location.search);
  const demo = params.has("demo");
  let dates = [];

  async function getJSON(path) {
    const r = await fetch(path, { cache: "no-cache" });
    if (!r.ok) throw new Error(`${path}: ${r.status}`);
    return r.json();
  }

  function fmtDate(iso) {
    const d = new Date(iso + "T12:00:00");
    return d.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
  }

  function itemHTML(it) {
    const dir = isHe(it.title) ? "rtl" : "auto";
    const links = [`<a href="${esc(it.url)}" target="_blank" rel="noopener">Read at source</a>`];
    if (it.discussion) links.push(`<a href="${esc(it.discussion)}" target="_blank" rel="noopener">Discussion</a>`);
    return `<li class="item"><details>
      <summary>
        <span class="headline" dir="${dir}">${esc(it.title)}</span>
        <span class="teaser">${esc(it.summary)}</span>
        <span class="source" dir="auto">${esc(it.source)}</span>
      </summary>
      ${it.why ? `<p class="why">${esc(it.why)}</p>` : ""}
      <div class="links">${links.join("")}</div>
    </details></li>`;
  }

  function gameHTML(g) {
    const side = (s) => {
      const cls = g.final ? (s.winner ? "win" : "lose") : "";
      return `<span class="${cls}">${esc(s.abbr)} ${esc(s.score ?? "")}</span>`;
    };
    const p = g.player_line;
    let line = "";
    if (p && p.dnp) line = `<div class="statline">${esc(p.name)} did not play</div>`;
    else if (p) line = `<div class="statline"><b>${esc(p.name)}</b> ${esc(p.pts)} points, ${esc(p.reb)} rebounds, ${esc(p.ast)} assists in ${esc(p.min)} minutes (${esc(p.fg)} FG)</div>`;
    return `<a class="game" href="${esc(g.url)}" target="_blank" rel="noopener">
      <div class="score">${side(g.away)}<span class="muted">${esc(g.status)}</span>${side(g.home)}</div>${line}</a>`;
  }

  function quoteHTML(q) {
    const c = q.change_pct;
    const cls = c == null ? "" : c >= 0 ? "up" : "down";
    const sign = c > 0 ? "+" : "";
    return `<div class="quote"><b>${esc(q.symbol)}</b>
      <span>${esc(q.price)}</span> <span class="${cls}">${c == null ? "" : sign + c.toFixed(2) + "%"}</span></div>`;
  }

  function render(day) {
    $("date").textContent = fmtDate(day.date);
    const t = day.generated_at ? new Date(day.generated_at) : null;
    $("meta").textContent = demo ? "Demo data" : t ? `Updated ${t.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })}` : "";
    document.title = `Digest, ${fmtDate(day.date)}`;

    const sections = day.sections.filter((s) => s.items.length || (s.games || []).length || (s.quotes || []).length);
    let html = "";
    if (day.top_story) {
      const ts = day.top_story;
      html += `<article class="top">
        <h2 dir="${isHe(ts.title) ? "rtl" : "auto"}"><a href="${esc(ts.url)}" target="_blank" rel="noopener">${esc(ts.title)}</a></h2>
        <p>${esc(ts.summary)}</p>
        ${ts.why ? `<p class="muted">${esc(ts.why)}</p>` : ""}
        <span class="source muted">${esc(ts.source)}</span>
      </article>`;
    }
    html += `<div class="sections">` + sections.map((s) => `
      <section class="section" id="${esc(s.key)}">
        <div class="section-head"><h2>${esc(s.title)}</h2>${s.items.length ? `<span class="muted">${s.items.length}</span>` : ""}</div>
        ${(s.games || []).length ? `<div class="games">${s.games.map(gameHTML).join("")}</div>` : ""}
        ${(s.quotes || []).length ? `<div class="quotes">${s.quotes.map(quoteHTML).join("")}</div>` : ""}
        <ul class="items">${s.items.map(itemHTML).join("")}</ul>
      </section>`).join("") + `</div>`;
    if (!day.top_story && !sections.length) html = `<p class="empty muted">Nothing passed the filter for this day.</p>`;
    $("main").innerHTML = html;

    $("tabs").innerHTML = `<div class="tabs-inner">` +
      sections.map((s) => `<a href="#${esc(s.key)}" data-key="${esc(s.key)}">${esc(s.title)}</a>`).join("") + `</div>`;
    watchTabs();
    updateNav(day.date);
  }

  function watchTabs() {
    const links = [...document.querySelectorAll(".tabs a")];
    const set = (key) => links.forEach((a) => a.classList.toggle("active", a.dataset.key === key));
    links.forEach((a) => a.addEventListener("click", (e) => {
      e.preventDefault();
      document.getElementById(a.dataset.key).scrollIntoView();
      set(a.dataset.key);
    }));
    const obs = new IntersectionObserver((entries) => {
      const visible = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
      if (visible[0]) set(visible[0].target.id);
    }, { rootMargin: "-56px 0px -60% 0px" });
    document.querySelectorAll(".section").forEach((s) => obs.observe(s));
  }

  function updateNav(current) {
    const i = dates.indexOf(current);
    $("prev").disabled = i < 0 || i >= dates.length - 1;
    $("next").disabled = i <= 0;
    $("prev").onclick = () => go(dates[i + 1]);
    $("next").onclick = () => go(dates[i - 1]);
  }

  async function go(date) {
    if (!date) return;
    history.replaceState(null, "", `${location.pathname}${location.search}#${date}`);
    try {
      render(await getJSON(`data/${date}.json`));
      window.scrollTo(0, 0);
    } catch (e) {
      $("main").innerHTML = `<p class="empty muted">Could not load ${esc(date)}.</p>`;
    }
  }

  async function start() {
    if (demo) return render(await getJSON("data/demo.json"));
    try {
      dates = (await getJSON("data/index.json")).dates || [];
    } catch { dates = []; }
    if (!dates.length) {
      $("status").textContent = "No digest yet. Run the Daily digest workflow in GitHub Actions to create the first one.";
      $("prev").disabled = $("next").disabled = true;
      return;
    }
    const wanted = location.hash.slice(1);
    go(dates.includes(wanted) ? wanted : dates[0]);
  }

  start();
})();
