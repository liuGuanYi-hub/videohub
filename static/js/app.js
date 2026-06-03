// 影视聚合前端：搜索页 + 排行榜 + 播放页
const App = (() => {
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  async function getJSON(url) {
    const r = await fetch(url);
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }

  function escapeHtml(s) {
    return String(s ?? "").replace(/[&<>"']/g, c => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;",
      '"': "&quot;", "'": "&#39;"
    }[c]));
  }

  function pickFirstPlayHref(item) {
    const s = item.sources[0];
    return `/play?source=${encodeURIComponent(s.source)}&vod_id=${encodeURIComponent(s.vod_id)}`;
  }

  function cardHTML(item) {
    return `
      <article class="card" data-href="${pickFirstPlayHref(item)}">
        <div class="poster">
          ${item.vod_pic ? `<img src="${escapeHtml(item.vod_pic)}" loading="lazy" alt="" referrerpolicy="no-referrer">` : ""}
          ${item.vod_remarks ? `<span class="badge">${escapeHtml(item.vod_remarks)}</span>` : ""}
        </div>
        <div class="meta">
          <div class="title">${escapeHtml(item.vod_name)}</div>
          <div class="sub">
            <span>${escapeHtml(item.type_name || "")}</span>
            <span>${escapeHtml(item.vod_year || "")}</span>
            ${item.vod_area ? `<span>${escapeHtml(item.vod_area)}</span>` : ""}
          </div>
          <div class="srcs">${item.sources.map(s => escapeHtml(s.source)).join(" / ")}</div>
        </div>
      </article>
    `;
  }

  function attachCardClicks(root) {
    $$(".card", root).forEach(card => {
      card.addEventListener("click", () => { location.href = card.dataset.href; });
    });
  }

  // ---------- 搜索结果 ----------
  function renderResults(items) {
    const grid = $("#results");
    const status = $("#status");
    grid.style.display = "";
    if (!items.length) {
      status.textContent = "没有找到结果，换个关键词试试";
      grid.innerHTML = "";
      return;
    }
    status.textContent = `共 ${items.length} 个结果`;
    grid.innerHTML = items.map(cardHTML).join("");
    attachCardClicks(grid);
  }

  async function doSearch(q) {
    const status = $("#status");
    status.textContent = `搜索「${q}」中…`;
    $$(".cat-block").forEach(b => b.style.display = "none");
    try {
      const data = await getJSON(`/api/search?q=${encodeURIComponent(q)}`);
      renderResults(data.items || []);
    } catch (e) {
      status.textContent = "搜索失败：" + e.message;
    }
  }

  // ---------- 排行榜 ----------
  async function loadCategory(block) {
    const cat = block.dataset.cat;
    const grid = $(".cat-grid", block);
    const st = $(".cat-status", block);
    try {
      const data = await getJSON(`/api/list?cat=${encodeURIComponent(cat)}`);
      if (!(data.items && data.items.length)) {
        st.textContent = "暂无数据 (可能采集站全部不可达，建议配代理)";
        return;
      }
      st.textContent = `${data.items.length} 部`;
      grid.innerHTML = data.items.map(cardHTML).join("");
      attachCardClicks(grid);
    } catch (e) {
      st.textContent = "加载失败：" + e.message;
    }
  }

  function initSearchPage() {
    const input = $("#q");
    if (input) input.focus();
    const urlQ = new URLSearchParams(location.search).get("q");
    if (urlQ) {
      input.value = urlQ;
      doSearch(urlQ.trim());
      return;
    }
    // 没有 q -> 加载排行榜
    $$(".cat-block").forEach(loadCategory);
  }

  // ---------- 播放页 ----------
  let hlsInstance = null;
  let currentLines = [];
  let curLine = 0;
  let curEp = 0;
  let curVod = null;

  function playUrl(url) {
    const video = $("#player");
    if (hlsInstance) { hlsInstance.destroy(); hlsInstance = null; }
    if (window.Hls && Hls.isSupported()) {
      hlsInstance = new Hls();
      hlsInstance.loadSource(url);
      hlsInstance.attachMedia(video);
      hlsInstance.on(Hls.Events.ERROR, (_, data) => {
        if (data.fatal) {
          $("#now-playing").textContent = "播放出错: " + data.details + "（可尝试切换线路）";
        }
      });
    } else if (video.canPlayType("application/vnd.apple.mpegurl")) {
      video.src = url;
    } else {
      video.src = url;
    }
    video.play().catch(() => {});
  }

  function renderLines() {
    const box = $("#lines");
    box.innerHTML = currentLines.map((l, i) =>
      `<button class="tab ${i === curLine ? "active" : ""}" data-i="${i}">${escapeHtml(l.line || ("线路" + (i + 1)))}</button>`
    ).join("");
    $$("button", box).forEach(b => {
      b.addEventListener("click", () => {
        curLine = parseInt(b.dataset.i, 10);
        curEp = 0;
        renderLines();
        renderEpisodes();
        playCurrent();
      });
    });
  }

  function renderEpisodes() {
    const box = $("#episodes");
    const line = currentLines[curLine];
    if (!line) { box.innerHTML = ""; return; }
    box.innerHTML = line.episodes.map((ep, i) =>
      `<button class="ep ${i === curEp ? "active" : ""}" data-i="${i}">${escapeHtml(ep.name)}</button>`
    ).join("");
    $$("button", box).forEach(b => {
      b.addEventListener("click", () => {
        curEp = parseInt(b.dataset.i, 10);
        renderEpisodes();
        playCurrent();
      });
    });
    const active = box.querySelector(".ep.active");
    if (active) active.scrollIntoView({ block: "nearest" });
  }

  function playCurrent() {
    const line = currentLines[curLine];
    if (!line) return;
    const ep = line.episodes[curEp];
    if (!ep) return;
    playUrl(ep.url);
    $("#now-playing").textContent =
      `正在播放: ${curVod.vod_name} · ${line.line} · ${ep.name}`;
    const url = new URL(location.href);
    url.searchParams.set("line", curLine);
    url.searchParams.set("ep", curEp);
    history.replaceState(null, "", url);
    document.title = `${curVod.vod_name} · ${ep.name}`;
  }

  function renderInfo(d) {
    $("#info").innerHTML = `
      <div class="vod-pic">${d.vod_pic ? `<img src="${escapeHtml(d.vod_pic)}" alt="" referrerpolicy="no-referrer">` : ""}</div>
      <h2>${escapeHtml(d.vod_name)}</h2>
      <p class="sub">${escapeHtml(d.type_name || "")} · ${escapeHtml(d.vod_area || "")} · ${escapeHtml(d.vod_year || "")} · ${escapeHtml(d.vod_remarks || "")}</p>
      <p class="content">${escapeHtml((d.vod_content || "").replace(/<[^>]+>/g, ""))}</p>
    `;
  }

  async function initPlayPage() {
    const source = $("#qs-source").value;
    const vod_id = $("#qs-vod-id").value;
    curLine = parseInt($("#qs-line").value || "0", 10) || 0;
    curEp   = parseInt($("#qs-ep").value   || "0", 10) || 0;
    try {
      const d = await getJSON(`/api/detail?source=${encodeURIComponent(source)}&vod_id=${encodeURIComponent(vod_id)}`);
      curVod = d;
      currentLines = d.lines || [];
      if (!currentLines.length) {
        $("#now-playing").textContent = "未解析到任何可播放地址";
        return;
      }
      if (curLine >= currentLines.length) curLine = 0;
      if (curEp >= currentLines[curLine].episodes.length) curEp = 0;
      renderInfo(d);
      renderLines();
      renderEpisodes();
      playCurrent();
    } catch (e) {
      $("#now-playing").textContent = "加载详情失败: " + e.message;
    }
  }

  return { initSearchPage, initPlayPage };
})();
