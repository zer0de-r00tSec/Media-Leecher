/* Profil-Tab für Media-Leecher (Kompromiss-Version):
   1. Der PC lädt das ganze Profil fertig, auch wenn dieses Gerät schläft (Cookies kommen von hier).
   2. Fertig: „ZIP herunterladen“ (Ordner mit Albumnamen) oder am Handy „In Fotos sichern“.
   3. Nach 2 Stunden löscht der PC alles. Verlauf und „Nur Neues“-Liste bleiben auf diesem Gerät. */
(() => {
  const css = `
  .pd{margin:0;padding:0}
  .pd h2{font-size:1.1rem;margin:4px 0 10px}
  .pd input[type=url],.pd input[type=text],.pd input[type=number]{width:100%;font-size:16px;-webkit-user-select:text;user-select:text}
  .pd .wrap{flex-wrap:wrap;align-items:center;margin:8px 0}
  .pd label.chip{display:inline-block;margin:0}
  .pd .field{margin:14px 0}
  .pd .field>label,.pd .lbl{display:block;margin:0 0 8px;color:var(--fg,inherit);font-size:.95rem;font-weight:600}
  .pd .radio{display:flex;gap:10px;align-items:flex-start;margin:0 0 10px;color:var(--fg,inherit);font-size:.95rem;line-height:1.35;cursor:pointer}
  .pd .radio input{flex:none;width:20px;height:20px;min-width:0;margin:1px 10px 0 0;padding:0;border:0;border-radius:50%;background:none;accent-color:var(--acc,#e1306c)}
  .pd .radio>span{flex:1;font-weight:600}
  .pd .radio small{font-weight:400}
  .pd .radio small{display:block;color:var(--mute,#999);font-size:.82rem}
  .pd #pd-custom{margin:2px 0 4px 30px;width:calc(100% - 30px)}
  .pd .muted{color:var(--mute,#999);font-size:.85rem}
  .pd .err{color:var(--err,#d33)} .pd .ok{color:var(--ok,#3c8)}
  .pd .keepopen{margin:10px 0 0;padding:10px 12px;border-radius:10px;background:var(--card2,#2223);color:var(--warn,#fb3);font-weight:600}
  .pd .bar{height:8px;border-radius:4px;background:var(--line,#8883);overflow:hidden;margin:8px 0}
  .pd .bar>i{display:block;height:100%;background:var(--acc,#e1306c);transition:width .4s}
  .pd .bar.ind>i{width:30%!important;animation:pdmove 1.2s infinite linear}
  @keyframes pdmove{from{margin-left:-30%}to{margin-left:100%}}
  .pd .st{font-weight:600;flex:none}
  .pd .st.ok{color:var(--ok,#3c8)} .pd .st.bad{color:var(--err,#d33)}
  .pd details pre{white-space:pre-wrap;word-break:break-all;font-size:12px;max-height:220px;overflow:auto}
  .pd .stats{display:flex;gap:14px;flex-wrap:wrap}
  .pd .between{justify-content:space-between;align-items:center}
  .pd .save{margin-top:10px;padding-top:10px;border-top:1px solid var(--line,#8884)}
  .pd .save button{margin:4px 6px 4px 0}
  .pd select{font:inherit;font-size:16px;color:var(--fg,inherit);background:var(--bg,transparent);border:1px solid var(--line,#8886);border-radius:10px;padding:8px}
  .pd .hist{font-size:.85rem}
  .pd .tip{margin:0 0 12px;padding:10px 12px;border-radius:10px;background:var(--card2,#2223);font-size:.9rem;color:var(--fg,inherit)}
  .pd .done{color:var(--ok,#3c8);font-weight:700;font-size:1.05rem;margin:8px 0 4px}
  .pd a.btnlink{display:inline-block;text-decoration:none;text-align:center;border-radius:10px;padding:12px 14px;margin:4px 6px 4px 0;background:var(--acc,#e1306c);color:#fff;font-weight:600}
  `;
  const style = document.createElement("style"); style.textContent = css; document.head.appendChild(style);

  const ML = window.MediaLeecher || {};
  const dbg = () => !!(window.MediaLeecher && window.MediaLeecher.info && window.MediaLeecher.info.debug);
  const LS_KNOWN = "ml.profile.known.", LS_JOBS = "ml.profile.jobs", LS_HIST = "ml.profile.history", LS_PREF = "ml.profile.prefs";
  const lsGet = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } };
  const lsSet = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { console.warn(e); } };
  const prefs = Object.assign({ album: "display", parallel: 4 }, lsGet(LS_PREF, {}));
  const savePrefs = () => lsSet(LS_PREF, prefs);

  async function raw(path, opts = {}) {
    const r = await fetch("/api/profile" + path, { credentials: "same-origin", ...opts,
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) } });
    if (r.status === 401) throw new Error("Zugriffsschlüssel fehlt");
    return r;
  }
  async function api(path, opts = {}) {
    const r = await raw(path, opts);
    if (r.status === 204) return null;
    const data = await r.json().catch(() => ({}));
    if (!r.ok) { const e = new Error(data.detail || ("Fehler " + r.status)); e.status = r.status; throw e; }
    return data;
  }
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const dur = s => s < 60 ? s + " s" : s < 3600 ? Math.floor(s / 60) + " min " + (s % 60) + " s" : Math.floor(s / 3600) + " h " + Math.floor(s % 3600 / 60) + " min";
  const mb = n => (n / 1048576).toFixed(1) + " MB";
  const sid = site => site === "twitter" ? "x" : site;   // Dienst-Kennung wie in der Basis-App
  const knownKey = (site, account) => LS_KNOWN + sid(site) + ":" + account.toLowerCase();
  const cookiesFor = url => { try { return (ML.cookiesFor && ML.cookiesFor(url)) || ""; } catch { return ""; } };
  const isMobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) || (navigator.maxTouchPoints > 1 && /Mac/.test(navigator.platform));
  const canShareFiles = (() => { try { return !!navigator.canShare && navigator.canShare({ files: [new File(["x"], "x.jpg", { type: "image/jpeg" })] }); } catch { return false; } })();

  const root = document.getElementById("profile-tab") || document.getElementById("profile") || document.body.appendChild(document.createElement("section"));
  root.classList.add("pd");
  root.innerHTML = `
    <h2>Ganzes Profil laden</h2>
    <div class="tip">💻 <b>Empfohlen am Rechner:</b> Ein ganzes Profil kommt als ZIP-Datei. Am Handy geht es auch, dort kannst du es zusätzlich mit „In Fotos sichern“ in die Galerie holen.</div>
    <div class="card">
      <input type="url" id="pd-url" placeholder="Profil-Link, z. B. https://www.instagram.com/name/" autocomplete="off">
      <div id="pd-detect" class="muted" style="margin-top:6px">Unterstützt: Instagram, X/Twitter, Facebook.</div>
      <div id="pd-parts" class="row wrap"></div>

      <div class="field" id="pd-album">
        <span class="lbl">Als Album speichern</span>
        <label class="radio"><input type="radio" name="pd-album" value="display"><span>Mit Namen
          <small>Anzeigename des Profils, z. B. „Max Muster“. Fehlt er, wird der Accountname genommen.</small></span></label>
        <label class="radio"><input type="radio" name="pd-album" value="account"><span>Mit Accountnamen
          <small id="pd-accname">z. B. „max.muster“</small></span></label>
        <label class="radio"><input type="radio" name="pd-album" value="custom"><span>Eigener Name</span></label>
        <input type="text" id="pd-custom" placeholder="Albumname" autocomplete="off" hidden>
      </div>

      <div class="row wrap"><label class="chip"><input type="checkbox" id="pd-new" checked><span>Nur Neues (stoppt bei Bekanntem)</span></label></div>
      <div class="field">
        <label for="pd-limit">Anzahl begrenzen (optional)</label>
        <input type="number" id="pd-limit" min="0" step="1" inputmode="numeric" pattern="[0-9]*" placeholder="leer = alle Dateien">
        <div class="muted" style="margin-top:6px">Leer = alles. Eine Zahl, z. B. 50, lädt nur die neuesten 50 Dateien.</div>
      </div>
      <div class="field">
        <label for="pd-par">Gleichzeitige Übertragungen bei „In Fotos sichern“</label>
        <select id="pd-par">${[2, 3, 4, 5, 6, 8, 10].map(n => `<option value="${n}">${n}</option>`).join("")}</select>
      </div>
      <button id="pd-go" class="primary" disabled>Profil laden</button><p id="pd-msg" class="msg"></p>
      <div id="pd-keepopen" class="keepopen" hidden>Läuft auf dem PC. Du kannst die Seite schließen oder das Handy sperren. Wenn du zurückkommst, steht hier „Download fertig“. Die ZIP liegt dann 2 Stunden bereit.</div>
    </div>
    <div id="pd-jobs"></div>
    <details class="card hist" id="pd-histbox"><summary>Verlauf auf diesem Gerät</summary><div id="pd-hist"></div>
      <div class="row wrap" style="margin-top:8px"><button id="pd-hist-clear">Verlauf löschen</button>
      <button id="pd-known-clear">„Nur Neues“-Listen löschen</button></div></details>`;
  const $ = id => root.querySelector("#" + id);
  let sites = {}, detected = null;

  // ---------- Formular ----------
  root.querySelectorAll('input[name=pd-album]').forEach(r => {
    r.checked = r.value === prefs.album;
    r.onchange = () => { prefs.album = r.value; savePrefs(); $("pd-custom").hidden = r.value !== "custom"; if (r.value === "custom") $("pd-custom").focus(); };
  });
  $("pd-custom").hidden = prefs.album !== "custom";
  $("pd-par").value = String(prefs.parallel);
  $("pd-par").onchange = () => { prefs.parallel = Math.min(10, Math.max(2, +$("pd-par").value || 4)); savePrefs(); };
  function renderParts() {
    const box = $("pd-parts");
    if (!detected) { box.innerHTML = ""; return; }
    const s = sites[detected.site];
    box.innerHTML = Object.entries(s.parts).map(([k, label]) =>
      `<label class="chip"><input type="checkbox" value="${k}" ${s.default.includes(k) ? "checked" : ""}><span>${esc(label)}</span></label>`).join("");
  }
  let t;
  $("pd-url").addEventListener("input", () => {
    clearTimeout(t);
    t = setTimeout(async () => {
      const url = $("pd-url").value.trim();
      detected = null; $("pd-go").disabled = true;
      if (!url) { $("pd-detect").textContent = ""; renderParts(); return; }
      try {
        detected = await api("/check?url=" + encodeURIComponent(url));
        const known = lsGet(knownKey(detected.site, detected.account), []).length;
        const login = cookiesFor(url) ? `<span class="ok">angemeldet</span>`
          : `<span class="err">nicht angemeldet, nur Öffentliches</span>` + (ML.openLogin ? ` <a href="#" id="pd-login">Anmelden</a>` : "");
        $("pd-detect").innerHTML = `<b>${esc(sites[detected.site].label)}</b> · Konto <b>${esc(detected.account)}</b> · ${login}` +
          (known ? ` · ${known} schon bekannt` : "");
        $("pd-accname").textContent = "„" + detected.account + "“";
        $("pd-go").disabled = false;
        const l = root.querySelector("#pd-login");
        if (l) l.onclick = e => { e.preventDefault(); ML.openLogin(sid(detected.site)); };
      } catch (e) { $("pd-detect").innerHTML = `<span class="err">${esc(e.message)}</span>`; }
      renderParts();
    }, 300);
  });

  async function startJob(p) {
    const d = await api("/check?url=" + encodeURIComponent(p.url));
    const known = lsGet(knownKey(d.site, d.account), []);  // auch zum Fortsetzen
    const job = await api("/jobs", { method: "POST", body: JSON.stringify({ ...p, cookies: cookiesFor(p.url), known }) });
    const mine = lsGet(LS_JOBS, {}); mine[job.id] = p; lsSet(LS_JOBS, mine);
    return job;
  }
  $("pd-go").onclick = async () => {
    const parts = [...root.querySelectorAll("#pd-parts input:checked")].map(i => i.value);
    const album_mode = (root.querySelector("input[name=pd-album]:checked") || {}).value || "display";
    const album_custom = $("pd-custom").value.trim();
    $("pd-msg").textContent = "";
    if (album_mode === "custom" && !album_custom) { $("pd-msg").textContent = "Bitte einen Albumnamen eingeben."; $("pd-custom").focus(); return; }
    $("pd-go").disabled = true;
    try {
      await startJob({ url: $("pd-url").value.trim(), parts, limit: +$("pd-limit").value || 0,
        only_new: $("pd-new").checked, album_mode, album_custom });
      $("pd-url").value = ""; $("pd-custom").value = ""; detected = null; renderParts(); $("pd-detect").textContent = "";
      $("pd-keepopen").hidden = false; refresh();
    } catch (e) { $("pd-msg").textContent = e.message; $("pd-go").disabled = false; }
  };

  // ---------- Sammeln: alle Dateien parallel ins Gerät (noch nicht speichern) ----------
  const bag = new Map();   // jobId -> {album, items: Map(file_id -> File), busy, err}
  function bagOf(id) { if (!bag.has(id)) bag.set(id, { album: "", items: new Map(), shared: new Set(), busy: false, err: "", saving: false }); return bag.get(id); }

  async function collect(j) {
    const b = bagOf(j.id);
    if (b.busy) return; b.busy = true; b.err = "";
    try {
      const list = await api(`/jobs/${j.id}/files`);
      b.album = list.album;
      const todo = list.files.filter(f => !b.items.has(f.file_id) && !b.shared.has(f.file_id));
      let i = 0;
      const worker = async () => {
        while (i < todo.length) {
          const f = todo[i++];
          const r = await raw(`/jobs/${j.id}/file/${f.file_id}`);
          if (!r.ok) continue;
          const blob = await r.blob();
          b.items.set(f.file_id, new File([blob], f.name, { type: blob.type || guessType(f.name) }));
        }
      };
      await Promise.all(Array.from({ length: Math.min(prefs.parallel, todo.length || 1) }, worker));
    } catch (e) { b.err = e.message; }
    b.busy = false;
    render();
  }
  function guessType(n) {
    const e = n.split(".").pop().toLowerCase();
    return { jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", webp: "image/webp", gif: "image/gif",
      heic: "image/heic", mp4: "video/mp4", mov: "video/quicktime", webm: "video/webm", m4a: "audio/mp4" }[e] || "application/octet-stream";
  }
  function done(id, ids) {   // in Fotos gesichert (auf dem PC bleibt es bis zum Löschen/Ablauf)
    const b = bagOf(id);
    for (const fid of ids) { b.items.delete(fid); b.shared.add(fid); }
    markSaved(id); render();
  }

  // ---------- Speichern ----------
  async function shareBatch(id) {
    const b = bagOf(id);
    const batch = []; let size = 0;
    for (const [fid, f] of b.items) { if (batch.length >= 20 || size + f.size > 200 * 1048576 && batch.length) break; batch.push([fid, f]); size += f.size; }
    if (!batch.length) return;
    try {
      await navigator.share({ files: batch.map(x => x[1]), title: b.album });
      await done(id, batch.map(x => x[0]));
    } catch (e) { if (e.name !== "AbortError") b.err = "Teilen: " + e.message; render(); }
  }
  // ---------- Klicks ----------
  root.addEventListener("click", ev => {   // ZIP-Link: „Nur Neues“-Liste übernehmen
    const a = ev.target.closest("a[data-zip]"); if (a) markSaved(a.dataset.zip);
  });
  root.addEventListener("click", async ev => {
    const btn = ev.target.closest("button[data-act]"); if (!btn) return;
    const id = btn.dataset.id, act = btn.dataset.act;
    if (act === "share") return shareBatch(id);        // sofort, wegen Nutzer-Geste (iOS)
    btn.disabled = true;
    try {
      if (act === "cancel") await api(`/jobs/${id}/cancel`, { method: "POST" });
      if (act === "collect") { const j = lastJobs.find(x => x.id === id); if (j) collect(j); }
      if (act === "resume") await api(`/jobs/${id}/resume`, { method: "POST" });
      if (act === "delete") { if (confirm("Dateien jetzt vom PC löschen?")) { const j = lastJobs.find(x => x.id === id); if (j) logHist(j); await api(`/jobs/${id}`, { method: "DELETE" }); bag.delete(id); } }
      if (act === "again") { const h = lsGet(LS_HIST, [])[+btn.dataset.i]; if (h && h.p) { await startJob(h.p); $("pd-keepopen").hidden = false; } }
    } catch (e) { $("pd-msg").textContent = e.message; }
    refresh();
  });
  $("pd-hist-clear").onclick = () => { lsSet(LS_HIST, []); renderHist(); };
  $("pd-known-clear").onclick = () => {
    if (!confirm("Alle „Nur Neues“-Listen löschen? Danach wird bei jedem Profil wieder alles geladen.")) return;
    Object.keys(localStorage).filter(k => k.startsWith(LS_KNOWN)).forEach(k => localStorage.removeItem(k));
  };

  // ---------- „Nur Neues“-Liste und Verlauf (nur auf diesem Gerät) ----------
  async function markSaved(id) {
    try {
      const k = await api(`/jobs/${id}/keys`);
      if (k && k.keys.length) { const key = knownKey(k.site, k.account); lsSet(key, [...new Set([...lsGet(key, []), ...k.keys])]); }
    } catch { }
    const j = lastJobs.find(x => x.id === id); if (j) logHist(j);
  }
  function logHist(j) {
    const h = lsGet(LS_HIST, []);
    if (h.some(x => x.id === j.id)) return;
    h.unshift({ id: j.id, t: Date.now(), p: lsGet(LS_JOBS, {})[j.id], site: sid(j.site), platform: sid(j.site), label: j.site_label,
      account: j.account, album: j.album, status: j.status, note: j.note,
      downloaded: j.downloaded, delivered: j.downloaded, skipped: j.skipped, errors: j.errors, log: j.log });
    lsSet(LS_HIST, h.slice(0, 30)); renderHist();
  }
  function renderHist() {
    const h = lsGet(LS_HIST, []);
    $("pd-hist").innerHTML = h.length ? h.map((x, i) => `<div style="margin:8px 0">
      <b>${esc(x.label || x.site)}</b> · ${esc(x.album || x.account)} · ${esc(x.status)} <span class="muted">${new Date(x.t).toLocaleString()}</span><br>
      <span class="muted">${x.delivered} gespeichert, ${x.skipped} übersprungen${x.errors ? ", " + x.errors + " Fehler" : ""}. ${esc(x.note)}</span>
      ${x.p ? `<button data-act="again" data-i="${i}" style="margin-top:6px">Erneut / fortsetzen</button>` : ""}
      ${dbg() && x.log && x.log.length ? `<details><summary class="muted">Protokoll</summary><pre>${esc(x.log.join("\n"))}</pre></details>` : ""}</div>`).join("")
      : `<p class="muted">Noch nichts.</p>`;
  }
  renderHist();

  // ---------- Anzeige ----------
  const ACTIVE = ["wartet", "läuft", "pausiert"];
  const openLogs = new Set();
  const hhmm = ts => new Date(ts * 1000).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
  function saveHtml(j) {
    if (!j.pending) return "";
    const active = ACTIVE.includes(j.status);
    if (active && !j.buffer_full) return "";
    const zip = `<a class="btnlink" data-zip="${j.id}" href="/api/profile/jobs/${j.id}/zip" download>${active ? "Bisherigen Teil als ZIP" : "ZIP herunterladen"} (${j.pending_mb} MB)</a>`;
    const b = bag.get(j.id);
    let photos = "";
    if (canShareFiles) {
      if (!b || (!b.busy && !b.items.size && !b.shared.size)) photos = `<button data-act="collect" data-id="${j.id}">In Fotos sichern</button>`;
      else if (b.busy) photos = `<span class="muted">Hole Dateien aufs Handy … ${b.items.size} von ${j.pending}</span>`;
      else if (b.items.size) photos = `<button class="primary" data-act="share" data-id="${j.id}">In Fotos sichern (${Math.min(20, b.items.size)} von ${b.items.size} übrig)</button>`;
      else photos = `<span class="ok">Alles in Fotos gesichert.</span>`;
    }
    return `<div class="save">
      ${active ? "" : `<div class="done">✓ Download fertig</div>`}
      <div class="muted">${j.pending} Dateien · Album „${esc(j.album)}“${dbg() && j.storage ? " · " + esc(j.storage) : ""}${j.expires ? ` · liegt bis ${hhmm(j.expires)} Uhr bereit` : ""}</div>
      <div class="row wrap">${zip}${photos}</div>
      <div class="row wrap">${active ? `<button data-act="resume" data-id="${j.id}">Weiter laden (Teil vom PC löschen)</button>`
        : `<button data-act="delete" data-id="${j.id}">Jetzt vom PC löschen</button>`}</div>
      ${b && b.err ? `<div class="err">${esc(b.err)}</div>` : ""}</div>`;
  }
  function jobHtml(j, isMine) {
    const running = j.status === "läuft" || j.status === "pausiert", waiting = j.status === "wartet";
    const pct = j.progress != null ? Math.round(j.progress * 100) : null;
    const bar = running ? (pct != null ? `<div class="bar"><i style="width:${pct}%"></i></div>` : `<div class="bar ind"><i></i></div>`) : "";
    const cls = j.status === "fertig" ? "ok" : /fehl|Fehler/.test(j.status) ? "bad" : "";
    return `<div class="card">
      <div class="row between">
        <div><b>${esc(j.site_label)}</b> · ${esc(j.album)}${dbg() ? ` <span class="muted">(${esc(j.parts.join(", "))})</span>` : ""}</div>
        <span class="st ${cls}">${esc(j.status)}${pct != null && running ? " · " + pct + " %" : ""}</span></div>
      ${bar}
      <div class="stats muted"><span>⬇ ${j.downloaded} geladen</span>${dbg() && j.storage ? `<span>💾 ${esc(j.storage)}</span>` : ""}
        ${j.skipped ? `<span>↷ ${j.skipped} schon vorhanden</span>` : ""}${dbg() && j.pending ? `<span>${j.pending_mb} MB</span>` : ""}
        ${j.errors ? `<span>⚠ ${j.errors} Fehler</span>` : ""}${j.elapsed ? `<span>⏱ ${dur(j.elapsed)}</span>` : ""}</div>
      <div class="muted">${esc(j.note)}${dbg() && j.current && running ? "<br>" + esc(j.current) : ""}</div>
      ${saveHtml(j)}
      ${(running || waiting) ? `<div class="row wrap" style="margin-top:8px"><button data-act="cancel" data-id="${j.id}">Abbrechen</button></div>` : ""}
      ${j.log.length ? `<details data-id="${j.id}" ${openLogs.has(j.id) ? "open" : ""}><summary class="muted">Protokoll</summary><pre>${esc(j.log.join("\n"))}</pre></details>` : ""}
    </div>`;
  }
  root.addEventListener("toggle", e => {
    const d = e.target; if (d.tagName !== "DETAILS" || !d.dataset.id) return;
    d.open ? openLogs.add(d.dataset.id) : openLogs.delete(d.dataset.id);
  }, true);

  let lastJobs = [], busy = false, wakeLock = null;
  async function keepAwake(on) {
    try {
      if (on && !wakeLock && navigator.wakeLock) { wakeLock = await navigator.wakeLock.request("screen"); wakeLock.onrelease = () => wakeLock = null; }
      if (!on && wakeLock) { await wakeLock.release(); wakeLock = null; }
    } catch { }
  }
  function render() {
    const mine = lsGet(LS_JOBS, {});
    $("pd-jobs").innerHTML = lastJobs.map(j => jobHtml(j, j.id in mine)).join("");
  }
  async function refresh() {
    if (busy) return; busy = true;
    try {
      const d = await api("/jobs");
      lastJobs = d.jobs;
      const mine = lsGet(LS_JOBS, {});
      for (const id of Object.keys(mine)) if (!lastJobs.some(j => j.id === id)) delete mine[id];
      lsSet(LS_JOBS, mine);
      render();
      const own = lastJobs.filter(j => j.id in mine);
      keepAwake(false);
      if (!own.some(j => ACTIVE.includes(j.status))) $("pd-keepopen").hidden = true;
      if (own.some(j => !ACTIVE.includes(j.status))) document.title = "✓ Profil fertig · Media-Leecher";
      for (const j of lastJobs) if (!ACTIVE.includes(j.status) && !j.pending && j.id in mine) { logHist(j); delete mine[j.id]; lsSet(LS_JOBS, mine); }
    } catch (e) { $("pd-jobs").innerHTML = `<p class="err">${esc(e.message)}</p>`; }
    busy = false;
  }
  document.addEventListener("visibilitychange", () => { if (!document.hidden) { wakeLock = null; refresh(); } });
  api("/sites").then(s => { sites = s; }).catch(e => { $("pd-detect").innerHTML = `<span class="err">${esc(e.message)}</span>`; });
  refresh();
  setInterval(() => { if (!document.hidden) refresh(); }, 1500);
})();
