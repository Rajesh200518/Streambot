(async () => {
  const q = new URLSearchParams(location.search), id = q.get("list");
  if (!id) return;
  let data;
  try {
    const r = await fetch("/playlist/" + encodeURIComponent(id));
    if (!r.ok) return;
    data = await r.json();
  } catch (e) { return; }
  const items = data.items, key = q.get("hash");
  const at = items.findIndex(i => i.hash === key);
  if (!items.length || at < 0) return;
  const url = i => "/watch/" + i.num + "?hash=" + encodeURIComponent(i.hash) + "&list=" + encodeURIComponent(id);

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
.ov .ep{color:#fff}
.ov .ep.cur{background:rgba(255,255,255,.1)}`;
  document.head.append(css);

  const rows = () => items.map((it, n) => {
    const a = document.createElement("a");
    a.className = "ep" + (n === at ? " cur" : "");
    a.href = url(it);
    const b = document.createElement("b");
    b.textContent = it.code || n + 1;
    const s = document.createElement("span");
    s.textContent = it.name.replace(/\.(mkv|mp4|avi|webm)$/i, "");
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

  // side panel inside the player, so it also works in fullscreen
  const scr = document.querySelector(".screen"), rg = document.querySelector(".rg");
  if (scr && rg) {
    const ov = document.createElement("div"); ov.className = "ov"; ov.append(...rows());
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
