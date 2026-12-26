(async () => {
  const q = new URLSearchParams(location.search), id = q.get("list");

  // resume where this viewer stopped (saved in their own browser)
  const vid = document.getElementById("player");
  if (vid) {
    const slot = "pos:" + document.body.dataset.token + ":" + q.get("hash");
    const store = f => { try { return f(localStorage); } catch (e) { return null; } };
    let ready = false, last = 0;
    const restore = () => {
      const t = +store(l => l.getItem(slot));
      if (t > 10 && t < vid.duration - 30) vid.currentTime = t;
      ready = true;
    };
    vid.readyState >= 1 ? restore() : vid.addEventListener("loadedmetadata", restore, { once: true });
    const save = () => {
      if (ready && !vid.ended && vid.currentTime > 10) store(l => l.setItem(slot, Math.floor(vid.currentTime)));
    };
    vid.addEventListener("timeupdate", () => { if (Date.now() - last > 5000) { last = Date.now(); save(); } });
    vid.addEventListener("pause", save);
    window.addEventListener("pagehide", save);
    vid.addEventListener("ended", () => store(l => l.removeItem(slot)));
  }
  if (!id) return;
  let data;
  try {
    const r = await fetch("/playlist/" + encodeURIComponent(id));
    if (!r.ok) return;
    data = await r.json();
  } catch (e) { return; }
  const items = data.items, key = q.get("hash");
  const at = items.findIndex(i => i.hash === key);
  if (!items.length) return;
  const url = i => "/watch/" + i.num + "?hash=" + encodeURIComponent(i.hash) + "&list=" + encodeURIComponent(id);
  if (at < 0) return location.replace(url(items[0]));   // this episode was removed from the list

  const css = document.createElement("style");
  css.textContent = `
.eps{margin-top:14px;background:var(--card);border:1px solid var(--border);border-radius:18px;padding:12px}
.eps h2{margin:0 4px 10px;font-size:15px;color:var(--accent)}
.eps .list{max-height:330px;overflow:auto}
.ep{display:flex;gap:10px;align-items:center;padding:11px 10px;margin-top:6px;border:1px solid var(--border);border-radius:12px;color:var(--text);text-decoration:none;font-weight:600;font-size:13px;overflow-wrap:anywhere}
.ep b{flex:none;color:var(--muted);font-size:12px}
.ep.cur{border-color:var(--accent);background:var(--surface)}
.ep.cur b{color:var(--accent)}
.ov{position:absolute;top:0;right:0;bottom:0;width:min(330px,85%);z-index:6;overflow:auto;padding:8px;background:rgba(10,8,6,.95);display:none}
.ov.open{display:block}
.ov .top{position:sticky;top:-8px;z-index:1;display:flex;justify-content:space-between;align-items:center;margin:-8px -8px 0;padding:6px 8px 6px 14px;background:#0a0806;color:#fff;font-weight:700}
.ov .top button{width:42px;height:42px;border:0;border-radius:50%;background:rgba(255,255,255,.14);color:#fff;font-size:22px;cursor:pointer}
.ov .ep{color:#fff}
.ov .ep.cur{background:rgba(255,255,255,.1)}
.nxt{display:block;margin-top:14px;padding:14px;border-radius:14px;background:var(--accent);color:var(--on);text-align:center;font-weight:700;text-decoration:none}`;
  document.head.append(css);

  const rows = () => items.map((it, n) => {
    const a = document.createElement("a");
    a.className = "ep" + (n === at ? " cur" : "");
    a.href = url(it);
    const b = document.createElement("b");
    b.textContent = it.code || n + 1;
    const s = document.createElement("span");
    s.textContent = it.name;
    a.append(b, s);
    return a;
  });

  // list under the player
  const box = document.createElement("div"); box.className = "eps";
  const h = document.createElement("h2");
  h.textContent = data.title + " (" + (at + 1) + " of " + items.length + ")";
  const list = document.createElement("div"); list.className = "list";
  list.append(...rows()); box.append(h, list);
  document.querySelector(".stage").after(box);
  if (items[at + 1]) {
    const nx = document.createElement("a");
    nx.className = "nxt";
    nx.href = url(items[at + 1]) + "&auto=1";
    nx.textContent = "Next episode";
    box.before(nx);
  }

  // side panel inside the player, so it also works in fullscreen
  const scr = document.querySelector(".screen"), rg = document.querySelector(".rg");
  if (scr && rg) {
    const ov = document.createElement("div"); ov.className = "ov";
    const top = document.createElement("div"); top.className = "top";
    const x = document.createElement("button");
    x.type = "button"; x.textContent = "✕"; x.setAttribute("aria-label", "Close episodes");
    x.onclick = e => { e.stopPropagation(); ov.classList.remove("open"); };
    top.append("Episodes", x);
    ov.append(top, ...rows());
    ov.addEventListener("click", e => e.stopPropagation());
    // tapping the video beside the panel closes it instead of pausing
    ["pointerdown", "click"].forEach(type => scr.addEventListener(type, e => {
      if (!ov.classList.contains("open") || ov.contains(e.target)) return;
      e.stopPropagation(); e.preventDefault();
      if (type === "click") ov.classList.remove("open");
    }, true));
    ov.addEventListener("pointerdown", e => e.stopPropagation());
    scr.append(ov);
    const btn = document.createElement("button");
    btn.setAttribute("aria-label", "Episodes");
    btn.innerHTML = '<svg viewBox="0 0 24 24"><path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/></svg>';
    btn.onclick = () => ov.classList.toggle("open");
    rg.prepend(btn);
  }

  // autoplay the next episode
  const v = document.getElementById("player"), next = items[at + 1];
  if (v) {
    if (next) v.addEventListener("ended", () => location.assign(url(next) + "&auto=1"));
    if (q.get("auto")) v.play().catch(() => {});
  }
})();
