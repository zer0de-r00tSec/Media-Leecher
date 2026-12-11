// Media-Leecher – Client.
// Grundsatz: Logins, Verlauf und Protokolle liegen nur hier im Browser (localStorage).
// Der PC lädt nur temporär und löscht alles, sobald die Dateien abgeholt sind.
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const polling = new Map();
let SERVICES = {};   // vom Server: id -> {label, domains, login_cookies, fields, login_url, needs_login}
let INFO = {};

// ---------- lokaler Speicher ----------
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } },
  set(k, v) { localStorage.setItem(k, JSON.stringify(v)); },
};
const EXPIRED = "ml.accounts.expired", SHAREDONE = "ml.share.done";
const ACC = "ml.accounts", ACCMETA = "ml.accounts.meta", HIST = "ml.history", USED = "ml.services", ONB = "ml.onboarded";

function toast(text) {
  const t = $("#toast"); t.textContent = text; t.hidden = false;
  clearTimeout(toast.t); toast.t = setTimeout(() => t.hidden = true, 4000);
}

function serviceOf(url) {
  let host = "";
  try { host = new URL(url).hostname.toLowerCase(); } catch { return null; }
  for (const [id, s] of Object.entries(SERVICES)) if (s.domains.some((d) => host === d || host.endsWith("." + d))) return id;
  return "web";
}

// ---------- Logins ----------
function loginInfo(sid) {
  // {state: "none"|"ok"|"expired"|"incomplete", expires}
  const text = store.get(ACC, {})[sid];
  if (!text) return { state: "none" };
  const names = SERVICES[sid]?.login_cookies || [];
  const now = Date.now() / 1000;
  let exp = null, found = false;
  for (const l of text.split("\n")) {
    const p = l.split("\t");
    if (p.length === 7 && names.includes(p[5])) {
      found = true;
      const e = +p[4]; if (e > 0) exp = exp === null ? e : Math.max(exp, e);
    }
  }
  if (!found) return { state: "incomplete" };
  if (exp !== null && exp < now) return { state: "expired", expires: exp };
  return { state: "ok", expires: exp };
}

function cookiesFor(url) {
  const sid = serviceOf(url);
  if (!sid || sid === "web") return "";
  return loginInfo(sid).state === "ok" ? store.get(ACC, {})[sid] : "";
}

function setAccount(sid, text) {
  const acc = store.get(ACC, {}), meta = store.get(ACCMETA, {});
  if (text) { acc[sid] = text; meta[sid] = Date.now(); const ex = store.get(EXPIRED, {}); delete ex[sid]; store.set(EXPIRED, ex); }
  else { delete acc[sid]; delete meta[sid]; }
  store.set(ACC, acc); store.set(ACCMETA, meta);
}

function dropExpired() {
  for (const sid of Object.keys(store.get(ACC, {}))) {
    if (SERVICES[sid] && loginInfo(sid).state === "expired") {
      setAccount(sid, null);
      store.set(EXPIRED, { ...store.get(EXPIRED, {}), [sid]: Date.now() });
      toast(`Login für ${SERVICES[sid].label} ist abgelaufen und wurde entfernt.`);
    }
  }
}

function parseCookiesTxt(text) {
  const per = {};
  for (let line of text.split(/\r?\n/)) {
    if (line.startsWith("#HttpOnly_")) line = line.slice(10);
    else if (!line || line.startsWith("#")) continue;
    const parts = line.split("\t"); if (parts.length !== 7) continue;
    const host = parts[0].replace(/^\./, "").toLowerCase();
    for (const [sid, s] of Object.entries(SERVICES))
      if (s.domains.some((d) => host === d || host.endsWith("." + d))) (per[sid] ||= []).push(line);
  }
  return per;
}

function importCookies(text, only) {
  const per = parseCookiesTxt(text);
  const took = [], noLogin = [];
  for (const [sid, lines] of Object.entries(per)) {
    if (only && sid !== only) continue;
    const prev = store.get(ACC, {})[sid];
    setAccount(sid, lines.join("\n"));
    if (loginInfo(sid).state === "ok") took.push(SERVICES[sid].label);
    else { noLogin.push(SERVICES[sid].label); prev ? setAccount(sid, prev) : setAccount(sid, null); }
  }
  return { took, noLogin };
}

async function api(path, opts = {}) {
  const r = await fetch(path, { credentials: "same-origin", cache: "no-store", ...opts,
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) } });
  if (r.status === 401) { $("#keybox").hidden = false; throw new Error("Zugriffsschlüssel fehlt"); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) { const e = new Error(data.detail || `Fehler ${r.status}`); e.status = r.status; throw e; }
  return data;
}

// Für das Profil-Modul
window.MediaLeecher = { cookiesFor, api, platformOf: serviceOf, serviceOf, openLogin: (sid) => openLogin(sid), get services() { return SERVICES; }, get info() { return INFO; } };

// ---------- Verlauf (nur im Browser) ----------
function saveHist(job) {
  const h = store.get(HIST, []).filter((j) => j.id !== job.id);
  const old = store.get(HIST, []).find((j) => j.id === job.id) || {};
  h.unshift({ id: job.id, url: job.url, platform: job.platform, state: job.state, error: job.error, mode: job.mode,
              log: job.log, files: job.files, started: job.started, saved: job.saved || old.saved || [], thumb: job.thumb || old.thumb, title: job.title || old.title || "" });
  store.set(HIST, h.slice(0, 60));
}
function histGet(id) { return store.get(HIST, []).find((j) => j.id === id); }
function histDel(id) { store.set(HIST, store.get(HIST, []).filter((j) => j.id !== id)); }

// ---------- Dateien ----------
const fileUrl = (id, n, dl) => `/api/jobs/${id}/file/${n}${dl ? "?download=1" : ""}`;
const isVideo = (n) => /\.(mp4|mov|webm|mkv)$/i.test(n);
const isAudio = (n) => /\.(mp3|m4a|opus|ogg)$/i.test(n);
const size = (b) => b < 1048576 ? Math.max(1, Math.round(b / 1024)) + " KB" : (b / 1048576).toFixed(b > 10485760 ? 0 : 1) + " MB";

// Dateien werden nach dem Laden automatisch in den Speicher DIESES Geräts geholt (RAM des Browsers).
// Dann reicht ein Tipp: das Teilen-Menü bekommt alle Dateien auf einmal („In Fotos sichern“).
// Wichtig für iOS: Die Datei muss vor dem Tipp schon da sein, sonst verfällt die Tipp-Erlaubnis und es braucht zwei Tipps.
const BLOBS = new Map();          // "jobId:n" -> File
const PREFETCH_MAX = 500 * 1048576;
const canShareFiles = () => !!(navigator.canShare && window.isSecureContext && /Android|iPhone|iPad/.test(navigator.userAgent));

async function prefetchJob(job, onProgress) {
  const total = job.files.reduce((a, f) => a + (f.size || 0), 0);
  if (total > PREFETCH_MAX) return false;
  let done = 0;
  for (let n = 0; n < job.files.length; n++) {
    const key = `${job.id}:${n}`;
    if (BLOBS.has(key)) { done += job.files[n].size || 0; continue; }
    const r = await fetch(fileUrl(job.id, n), { credentials: "same-origin", cache: "no-store" });
    if (!r.ok) throw new Error(`Fehler ${r.status}`);
    const blob = await r.blob();
    BLOBS.set(key, new File([blob], job.files[n].name, { type: blob.type || "application/octet-stream" }));
    done += job.files[n].size || 0;
    onProgress?.(total ? done / total : 1);
  }
  return true;
}

function markSaved(id, n) {
  const j = histGet(id); if (!j) return;
  j.saved = [...new Set([...(j.saved || []), n])]; saveHist(j);
}

async function afterSaved(job, ns) {
  ns.forEach((n) => markSaved(job.id, n));
  const all = job.files.every((_, n) => (histGet(job.id)?.saved || []).includes(n));
  if (all) {
    // Alles gesichert: sofort aus dem RAM des Hosts und des Browsers löschen
    job.files.forEach((_, n) => BLOBS.delete(`${job.id}:${n}`));
    try { await api(`/api/jobs/${job.id}`, { method: "DELETE" }); } catch {}
    const h = histGet(job.id); if (h) renderJob(h, false);
  }
}

async function saveFiles(job, ns, btn) {
  const files = ns.map((n) => BLOBS.get(`${job.id}:${n}`));
  const old = btn.textContent;
  try {
    if (files.every(Boolean) && canShareFiles() && navigator.canShare({ files })) {
      await navigator.share({ files });          // iOS: „Bild/Video sichern“ bzw. „X Objekte sichern“
    } else if (files.every(Boolean)) {
      for (const f of files) {
        const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(f), download: f.name });
        document.body.append(a); a.click(); a.remove();
        await new Promise((r) => setTimeout(r, 300));
      }
    } else {
      for (const n of ns) {                       // nicht vorab geholt (sehr groß): direkt vom Host
        const a = Object.assign(document.createElement("a"), { href: fileUrl(job.id, n, true), download: job.files[n].name });
        document.body.append(a); a.click(); a.remove();
        await new Promise((r) => setTimeout(r, 700));
      }
    }
    btn.textContent = "✓ Gespeichert"; btn.disabled = true;
    await afterSaved(job, ns);
  } catch (e) {
    if (e.name !== "AbortError") toast("Speichern ging nicht: " + e.message);
    btn.textContent = old;
  }
}

// ---------- Aufträge ----------
function label(sid) { return SERVICES[sid]?.label || "Web"; }

function renderJob(job, alive = true) {
  let el = document.getElementById("job-" + job.id);
  if (!el) {
    el = $("#jobtpl").content.firstElementChild.cloneNode(true);
    el.id = "job-" + job.id;
    el.querySelector(".x").onclick = async () => {
      histDel(job.id); el.remove(); updateBulk();
      try { await api(`/api/jobs/${job.id}`, { method: "DELETE" }); } catch {}
    };
    $("#jobs").prepend(el);
  }
  el.dataset.alive = alive ? "1" : "";
  el.dataset.service = job.platform;
  el.querySelector(".badge").textContent = label(job.platform) + (job.mode === "audio" ? " · Ton" : "");
  const src = el.querySelector(".src");
  if (INFO.debug) { src.href = job.url; src.textContent = job.url; }
  else { src.removeAttribute("href"); src.textContent = histGet(job.id)?.title || ""; }
  const st = el.querySelector(".state");
  st.className = "state " + job.state;
  if (job.state === "running") st.innerHTML = '<span class="spin"></span>Lädt …';
  else if (job.state === "done") st.textContent = alive ? `✓ ${job.files.length === 1 ? "Fertig" : job.files.length + " Dateien fertig"}` : "";
  else {
    st.textContent = "✗ " + (job.error || "Fehler");
    if (SERVICES[job.platform]) {
      const a = Object.assign(document.createElement("a"), { href: "#", textContent: ` Login für ${label(job.platform)} prüfen` });
      a.onclick = (e) => { e.preventDefault(); openLogin(job.platform); };
      st.append(a);
    }
  }
  if (INFO.debug) { el.querySelector(".dbg").hidden = false; el.querySelector(".log").textContent = (job.log || []).join("\n"); }

  const box = el.querySelector(".files");
  const saved = new Set(histGet(job.id)?.saved || []);
  if (job.state === "done" && alive && box.dataset.mode !== "alive") {
    box.dataset.mode = "alive"; box.textContent = "";
    const open = job.files.map((_, n) => n).filter((n) => !saved.has(n));
    const main = Object.assign(document.createElement("button"), { type: "button", className: "primary wide saveall-job" });
    const label = () => (canShareFiles() ? "📥 In Fotos sichern" : "📥 Speichern") + (job.files.length > 1 ? ` (${open.length})` : "");
    main.textContent = "Wird aufs Gerät geholt …"; main.disabled = true;
    main.onclick = () => saveFiles(job, open, main);
    if (open.length) box.before(main);
    prefetchJob(job, (p) => { main.textContent = `Wird aufs Gerät geholt … ${Math.round(p * 100)} %`; })
      .then(() => { main.textContent = label(); main.disabled = false; })
      .catch(() => { main.textContent = label(); main.disabled = false; });
    job.files.forEach((f, n) => {
      const card = document.createElement("div"); card.className = "file";
      let media;
      if (isVideo(f.name)) media = Object.assign(document.createElement("video"), { controls: true, preload: "none", playsInline: true, poster: histGet(job.id)?.thumb || "" });
      else if (isAudio(f.name)) {
        media = document.createElement("div"); media.className = "audio";
        if (histGet(job.id)?.thumb) media.style.backgroundImage = `url(${histGet(job.id).thumb})`;
        media.append(Object.assign(document.createElement("audio"), { controls: true, preload: "none" }));
        media.querySelector("audio").src = fileUrl(job.id, n);
      } else media = Object.assign(document.createElement("img"), { loading: "lazy", alt: "" });
      if (!isAudio(f.name)) media.src = fileUrl(job.id, n);
      const b = document.createElement("button");
      b.textContent = saved.has(n) ? "✓ Gespeichert" : `Nur diese · ${size(f.size)}`;
      b.className = "savebtn";
      b.onclick = () => saveFiles(job, [n], b);
      card.append(media); if (job.files.length > 1) card.append(b); box.append(card);
    });
    if (job.expires && INFO.debug) {
      const p = document.createElement("p"); p.className = "gone";
      p.textContent = `Liegt im RAM des Hosts bis ${new Date(job.expires * 1000).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" })} Uhr, dann gelöscht.`;
      box.after(p);
    }
  } else if (job.state === "done" && !alive && box.dataset.mode !== "gone") {
    box.dataset.mode = "gone"; box.textContent = "";
    el.querySelectorAll(".saveall-job").forEach((x) => x.remove());
    el.querySelectorAll(".files ~ .gone").forEach((p) => p.remove());
    const p = document.createElement("p"); p.className = "gone";
    const ok = job.files.filter((_, n) => saved.has(n)).length;
    p.textContent = INFO.debug
      ? job.files.map((f, n) => (saved.has(n) ? "✓ " : "– ") + f.name).join("\n") + "\nAuf dem PC bereits gelöscht."
      : ok === job.files.length ? "✓ Gespeichert" : ok ? `✓ ${ok} von ${job.files.length} gespeichert` : "Nicht mehr verfügbar. Link erneut laden.";
    p.style.whiteSpace = "pre-line"; box.append(p);
  }
  updateBulk();
}

function updateBulk() { $("#bulk").hidden = $$(".job").length === 0; }

function poll(id) {
  if (polling.has(id)) return;
  const t = setInterval(async () => {
    try {
      const job = await api(`/api/jobs/${id}`);
      saveHist(job); renderJob(job);
      if (job.state !== "running") { clearInterval(t); polling.delete(id); }
    } catch (e) {
      clearInterval(t); polling.delete(id);
      const h = histGet(id);
      if (h && e.status === 404) {
        if (h.state === "running") { h.state = "error"; h.error = "Abgebrochen"; saveHist(h); }
        renderJob(h, false);
      }
    }
  }, 1200);
  polling.set(id, t);
}

// ---------- Eingabe, Erkennung, Vorschau ----------
function updateDetect() {
  const url = $("#url").value.trim(), box = $("#detect");
  box.textContent = "";
  if (!/^https?:\/\//i.test(url)) return;
  const sid = serviceOf(url);
  const chip = Object.assign(document.createElement("span"), { className: "badge", textContent: label(sid) });
  box.append(chip);
  if (sid !== "web") {
    const li = loginInfo(sid);
    if (li.state === "ok") box.append(Object.assign(document.createElement("span"), { className: "ok", textContent: " ✓ eingeloggt" }));
    else {
      const s = SERVICES[sid];
      const t = document.createElement("span");
      t.className = s.needs_login ? "warn" : "mute";
      t.textContent = store.get(EXPIRED, {})[sid] ? ` Login abgelaufen. ` : s.needs_login ? ` Ohne Login klappt ${s.label} meist nicht. ` : " Kein Login (oft nicht nötig). ";
      const a = Object.assign(document.createElement("a"), { href: "#", textContent: "Einloggen" });
      a.onclick = (e) => { e.preventDefault(); openLogin(sid); };
      t.append(a); box.append(t);
    }
  }
}

let current = null; // aktuelle Vorschau {url, info}

let afterLogin = null;  // was nach dem Login-Fenster weiterlaufen soll

async function showPreview(url, skipLoginCheck) {
  const sid = serviceOf(url);
  if (!skipLoginCheck && SERVICES[sid]?.needs_login && loginInfo(sid).state !== "ok") {
    // Dienst braucht Login und auf diesem Gerät ist keiner (mehr) gültig: Login-Fenster gezielt öffnen, danach geht es weiter
    afterLogin = () => showPreview(url, true);
    openLogin(sid, store.get(EXPIRED, {})[sid] ? `Dein ${SERVICES[sid].label}-Login ist abgelaufen. Bitte neu einloggen.` : `Für ${SERVICES[sid].label} brauchst du einen Login.`);
    return;
  }
  $("#msg").textContent = "";
  $("#go").disabled = true; $("#go").innerHTML = '<span class="spin"></span>Vorschau lädt …';
  try {
    const info = await api("/api/preview", { method: "POST", body: JSON.stringify({ url, cookies: cookiesFor(url) }) });
    current = { url, info };
    $("#preview").hidden = false;
    $("#pvservice").textContent = label(info.service);
    $("#pvauthor").textContent = info.author ? "@" + info.author.replace(/^@/, "") : "";
    $("#pvtitle").textContent = info.found ? (info.title || "") : "Keine Vorschau möglich. Du kannst es trotzdem versuchen.";
    $("#pvthumb").hidden = !info.thumb; $("#pvph").hidden = !!info.thumb;
    if (info.thumb) $("#pvthumb").src = info.thumb;
    const badge = [];
    if (info.count > 1) badge.push(`${info.count} Dateien`);
    if (info.has_video) badge.push(info.duration ? `▶ ${Math.floor(info.duration / 60)}:${String(Math.round(info.duration % 60)).padStart(2, "0")}` : "▶ Video");
    $("#pvbadge").textContent = badge.join(" · "); $("#pvbadge").hidden = !badge.length;
    $("#pvmode").hidden = !info.is_clip;
    $("#pvmode input[value=av]").checked = true;
    $("#pvload").focus();
  } catch (e) { $("#msg").textContent = e.message; }
  finally { $("#go").disabled = false; $("#go").textContent = "Vorschau"; }
}

async function startDownload() {
  if (!current) return;
  const { url, info } = current;
  const mode = info.is_clip && $("#pvmode input[value=audio]").checked ? "audio" : "av";
  $("#pvload").disabled = true;
  try {
    const job = await api("/api/download", { method: "POST", body: JSON.stringify({ url, cookies: cookiesFor(url), mode }) });
    job.thumb = info.thumb; job.title = info.author ? "@" + info.author.replace(/^@/, "") : "";
    saveHist(job); renderJob(job); poll(job.id);
    closePreview(); $("#url").value = ""; updateDetect();
  } catch (e) { $("#msg").textContent = e.message; }
  finally { $("#pvload").disabled = false; }
}
function closePreview() { $("#preview").hidden = true; current = null; }

$("#form").addEventListener("submit", (e) => { e.preventDefault(); showPreview($("#url").value.trim()); });
let autoPv = null, lastPv = "";
$("#url").addEventListener("input", () => {
  updateDetect(); closePreview();
  clearTimeout(autoPv);
  const u = $("#url").value.trim();
  if (/^https?:\/\/\S+\.\S+/i.test(u) && u !== lastPv) autoPv = setTimeout(() => { lastPv = u; showPreview(u); }, 400);
});
$("#pvload").onclick = startDownload;
$("#pvcancel").onclick = closePreview;

$("#saveall").onclick = async () => {
  // Alle fertigen Aufträge in EINEM Teilen-Vorgang
  const jobs = store.get(HIST, []).filter((j) => j.state === "done" && document.querySelector(`#job-${j.id}[data-alive="1"]`));
  const files = [], parts = [];
  for (const j of jobs) {
    const ns = j.files.map((_, n) => n).filter((n) => !(j.saved || []).includes(n) && BLOBS.has(`${j.id}:${n}`));
    ns.forEach((n) => files.push(BLOBS.get(`${j.id}:${n}`))); if (ns.length) parts.push([j, ns]);
  }
  if (!files.length) return toast("Nichts mehr zu speichern.");
  try {
    if (canShareFiles() && navigator.canShare({ files })) await navigator.share({ files });
    else for (const f of files) { const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(f), download: f.name }); document.body.append(a); a.click(); a.remove(); await new Promise((r) => setTimeout(r, 300)); }
    for (const [j, ns] of parts) await afterSaved(j, ns);
    toast(`✓ ${files.length} Datei(en) gespeichert`);
  } catch (e) { if (e.name !== "AbortError") toast(e.message); }
};
$("#clearall").onclick = async () => {
  for (const el of $$(".job")) {
    const id = el.id.slice(4); histDel(id); el.remove();
    try { await api(`/api/jobs/${id}`, { method: "DELETE" }); } catch {}
  }
  updateBulk();
};

if (navigator.clipboard?.readText && window.isSecureContext) {
  $("#paste").hidden = false;
  $("#paste").onclick = async () => {
    try { $("#url").value = (await navigator.clipboard.readText()).trim(); $("#url").dispatchEvent(new Event("input")); } catch {}
  };
}

$("#keyform").addEventListener("submit", (e) => {
  e.preventDefault();
  location.href = "/?key=" + encodeURIComponent($("#keyinput").value.trim());
});

function showTab(name) {
  $$(".tab").forEach((x) => x.classList.toggle("active", x.dataset.tab === name));
  $$(".panel").forEach((p) => p.hidden = p.id !== name);
  if (name === "accounts") renderAccounts();
  if (name === "faqpanel" && !showTab.faq) {
    showTab.faq = fetch("/faq.md").then((r) => r.text()).then((md) => { $("#faqbody").innerHTML = window.renderMarkdown(md); })
      .catch(() => { showTab.faq = null; $("#faqbody").textContent = "FAQ konnte nicht geladen werden."; });
  }
}
$$(".tab").forEach((b) => b.onclick = () => showTab(b.dataset.tab));

// ---------- Konten ----------
function fmtDate(t) { return new Date(t).toLocaleDateString("de-DE"); }

function stateText(sid) {
  const li = loginInfo(sid), meta = store.get(ACCMETA, {});
  if (li.state === "ok") return ["ok", `✓ Eingeloggt seit ${fmtDate(meta[sid])}` + (li.expires ? `, gültig bis ${fmtDate(li.expires * 1000)}` : "")];
  if (li.state === "expired") return ["warn", "⚠ Login abgelaufen"];
  if (li.state === "incomplete") return ["warn", "⚠ Daten vorhanden, aber kein gültiger Login"];
  return ["mute", "Nicht eingeloggt"];
}

function clearServiceCache(sid) {
  // Verlauf und Vorschauen dieses Dienstes, plus "Nur Neues"-Listen des Profil-Moduls
  store.set(HIST, store.get(HIST, []).filter((j) => j.platform !== sid));
  $$(`.job[data-service="${sid}"]`).forEach((el) => { if (!el.dataset.alive) el.remove(); });
  for (const k of Object.keys(localStorage)) {
    if (k.startsWith(`ml.profile.known.${sid}:`)) localStorage.removeItem(k);
  }
  const ph = store.get("ml.profile.history", null);
  if (Array.isArray(ph)) store.set("ml.profile.history", ph.filter((j) => (j.site || j.platform) !== sid));
  updateBulk();
}

function renderAccounts() {
  const box = $("#acclist"); box.textContent = "";
  const used = store.get(USED, []);
  const score = (sid) => (used.includes(sid) ? 2 : 0) + (loginInfo(sid).state === "ok" ? 1 : 0);
  const ids = Object.keys(SERVICES).sort((a, b) => score(b) - score(a));
  // Nur 3 Favoriten offen, der Rest im Aufklapper (damit die Infos darunter nicht untergehen)
  let more = null;
  ids.forEach((sid, i) => {
    if (i === 3) {
      more = document.createElement("details"); more.className = "card more";
      more.open = !!renderAccounts.moreOpen; more.ontoggle = () => { renderAccounts.moreOpen = more.open; };
      more.innerHTML = `<summary>Weitere Dienste (${ids.length - 3})</summary>`;
      box.append(more);
    }
    renderAccount(sid, i < 3 ? box : more);
  });
}

function renderAccount(sid, box) {
  const used = store.get(USED, []);
  {
    const s = SERVICES[sid], li = loginInfo(sid);
    const card = document.createElement("div"); card.className = "card acc" + (used.includes(sid) ? " used" : "");
    const [cls, txt] = stateText(sid);
    card.innerHTML = `<div class="acchead"><strong></strong><span class="accstate ${cls}"></span></div><div class="row split"></div>`;
    card.querySelector("strong").textContent = s.label;
    card.querySelector(".accstate").textContent = txt;
    const row = card.querySelector(".row");
    const btn = (t, fn, primary) => { const b = Object.assign(document.createElement("button"), { type: "button", textContent: t }); if (primary) b.className = "primary"; b.onclick = fn; row.append(b); };
    if (li.state === "ok") {
      btn("Logout", () => { setAccount(sid, null); renderAccounts(); toast(`${s.label}: Login von diesem Gerät entfernt. Auf der Plattform selbst bleibst du eingeloggt, bis du dich dort abmeldest.`); });
      btn("Cache leeren", () => { clearServiceCache(sid); toast(`${s.label}: Verlauf und Vorschauen geleert.`); });
    } else {
      btn("Login", () => openLogin(sid), true);
      btn("Daten löschen", () => { setAccount(sid, null); clearServiceCache(sid); renderAccounts(); toast(`${s.label}: Alle Daten auf diesem Gerät gelöscht.`); });
    }
    box.append(card);
  }
}

$("#cookiefile").addEventListener("change", async (e) => {
  const f = e.target.files[0]; if (!f) return;
  const { took, noLogin } = importCookies(await f.text());
  const m = $("#uploadmsg");
  m.className = took.length ? "msg ok" : "msg";
  m.textContent = took.length ? "Eingeloggt: " + took.join(", ") + (noLogin.length ? ` (ohne gültigen Login: ${noLogin.join(", ")})` : "")
                              : "Keine gültigen Logins gefunden. Vorher im Browser einloggen, dann exportieren.";
  renderAccounts(); e.target.value = "";
});

$("#clearhist").onclick = () => {
  store.set(HIST, []);
  $$(".job").forEach((el) => { if (!el.dataset.alive) el.remove(); });
  updateBulk(); toast("Verlauf gelöscht.");
};
$("#rewizard").onclick = () => openWizard();
$("#fwizard").onclick = (e) => { e.preventDefault(); openWizard(); };

// ---------- Login-Dialog (Login-Fenster über den Host) ----------
let loginSid = null, rl = null;
const isMobile = /Android|iPhone|iPad|iPod/.test(navigator.userAgent);

// Die Sitzung im Host überlebt Verbindungsabbrüche (App-Wechsel für den 2FA-Code, Neuladen).
// Das Token liegt nur in sessionStorage dieses Tabs.
const RLKEY = "ml.login.session";
const rlSaved = () => { try { return JSON.parse(sessionStorage.getItem(RLKEY)); } catch { return null; } };
const rlSave = (v) => { if (v) sessionStorage.setItem(RLKEY, JSON.stringify(v)); else sessionStorage.removeItem(RLKEY); };

function closeLogin() {
  if ($("#logindlg").open) $("#logindlg").close();
}
$("#lgx").onclick = closeLogin; $("#lgclose").onclick = closeLogin;
$("#logindlg").addEventListener("close", () => {
  if (rl) {
    rl.closing = true; rlSend({ type: rl.finished ? "ack" : "cancel" });
    try { rl.ws.close(); } catch {}
    clearTimeout(rl.timer); clearTimeout(rl.retry);
  }
  rl = null; loginSid = null; rlSave(null);
  // Auch ohne Login weiter (z. B. „Später“): die Vorschau trotzdem versuchen
  const next = afterLogin; afterLogin = null; if (next) setTimeout(next, 50);
});

function rlStatus(text) {
  // Statuszeile (Seite versteckt) und Overlay (Seite sichtbar)
  $("#rlstate").textContent = text || "";
  $("#rlstate").hidden = !text;
  $("#rlstatus").hidden = !text || $("#rlscreen").hidden; $("#rlstatustext").textContent = text || "";
}
function rlShowPage(show, manual) {
  $("#rlscreen").hidden = !show; $("#rlkeys").hidden = !show;
  $("#rltoggle").textContent = show ? "Seite verbergen" : "Seite anzeigen";
  if (manual !== undefined && rl) rl.manual = manual ? show : null;
  if (show) $("#rlstatus").hidden = true;
}
$("#rltoggle").onclick = () => rlShowPage($("#rlscreen").hidden, true);

function rlConnect() {
  const sid = rl.sid;
  const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/login/ws`);
  rl.ws = ws;
  ws.onopen = () => {
    rl.tries = 0;
    ws.send(JSON.stringify({ sid, w: rl.w, h: rl.h, mobile: isMobile, resume: rl.token || "", cookies: store.get(ACC, {})[sid] || "" }));
  };
  ws.onmessage = (ev) => {
    if (!rl || rl.ws !== ws) return;
    const m = JSON.parse(ev.data);
    if (m.type === "session") { rl.token = m.token; rlSave({ token: m.token, sid }); }
    else if (m.type === "frame") {
      $("#rlimg").src = "data:image/jpeg;base64," + m.data;
      try { const u = new URL(m.url); $("#rlurl").textContent = u.host + u.pathname; } catch {}
      if (!rl.loaded) { rl.loaded = true; if (/^(Starte|Öffne|Verbinde)/.test($("#rlstate").textContent)) rlStatus(""); }
    } else if (m.type === "fields") rlFields(m.fields);
    else if (m.type === "status") rlStatus(m.text);
    else if (m.type === "error") { rlStatus(""); lgFail(m.text); rlShowPage(true); }
    else if (m.type === "done") {
      rl.finished = true;
      setAccount(sid, m.cookies);
      if (loginInfo(sid).state === "ok") lgDone(m.returning ? "Login war noch gültig" : "");
      else { lgFail("Login erkannt, aber unvollständig. Bitte noch einmal versuchen."); rlSend({ type: "ack" }); }
    }
  };
  ws.onclose = (e) => {
    if (!rl || rl.ws !== ws || rl.closing || rl.finished) return;
    if (e.code === 4401) { lgFail("Zugriffsschlüssel fehlt."); return; }
    // Verbindung weg (z. B. kurz in die SMS- oder Authenticator-App gewechselt): wieder anhängen
    rlStatus("Verbindung unterbrochen, verbinde neu …");
    rl.tries = (rl.tries || 0) + 1;
    if (rl.tries > 20) { lgFail("Keine Verbindung zum Host. Bitte das Fenster schließen und neu versuchen."); return; }
    clearTimeout(rl.retry);
    rl.retry = setTimeout(() => { if (rl && !document.hidden) rlConnect(); }, Math.min(500 * rl.tries, 4000));
  };
}
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && rl && !rl.closing && !rl.finished && (!rl.ws || rl.ws.readyState > 1)) { rl.tries = 0; rlConnect(); }
});

function startRemoteLogin(sid, token) {
  const scr = $("#rlscreen");
  const w = Math.round(Math.min(($("#logindlg .dlg").clientWidth || 388) - 28, 480));
  const h = Math.round(Math.min(Math.max(window.innerHeight * 0.58, 420), 760));
  scr.style.aspectRatio = `${w} / ${h}`;
  $("#rlimg").removeAttribute("src"); $("#rlurl").textContent = ""; rlFields(null);
  rl = { sid, w, h, token: token || "", manual: null };
  rlShowPage(false);
  rlStatus(token ? "Verbinde wieder mit deinem Login …" : "Starte Login-Fenster …");
  rlConnect();
}

function rlSend(obj) { if (rl?.ws?.readyState === 1) rl.ws.send(JSON.stringify(obj)); }

// Natives Formular aus den Feldern der Login-Seite (Passwort-Manager, iOS-Tastatur)
function fieldKind(f) {
  const txt = `${f.name} ${f.ac} ${f.label}`.toLowerCase();
  if (f.type === "password") return "password";
  if (/one-time-code|otp|2fa|two.?factor|verif|security.?code|sicherheitscode|best[äa]tigungscode|\bcode\b/.test(txt)) return "otp";
  return "user";
}
function rlFields(fields) {
  const form = $("#rlform"), box = $("#rlfields"); box.textContent = "";
  fields = fields || [];
  form.hidden = !fields.length;
  if (!rl) return;
  clearTimeout(rl.timer);
  if (!fields.length) {
    // Keine Eingabefelder: evtl. muss etwas angetippt werden. Nach kurzer Zeit die Seite zeigen.
    rl.timer = setTimeout(() => {
      if (rl && !rl.finished && rl.manual === null && rl.loaded) { rlShowPage(true); rlStatus(""); }
    }, 4000);
    return;
  }
  $("#lgmsg").textContent = rl.note || "";
  if (rl.manual === null) rlShowPage(false);
  const hasPw = fields.some((f) => f.type === "password");
  const otp = fields.some((f) => fieldKind(f) === "otp");
  rlStatus(otp ? "Code eingeben (SMS oder Authenticator-App). Du kannst dafür kurz die App wechseln." : "");
  for (const f of fields) {
    const kind = fieldKind(f);
    const lab = document.createElement("label");
    lab.textContent = f.label || (kind === "password" ? "Passwort" : kind === "otp" ? "Code" : "Benutzername / E-Mail / Telefon");
    const inp = document.createElement("input");
    inp.dataset.fid = f.id; inp.spellcheck = false;
    inp.setAttribute("autocapitalize", "off"); inp.setAttribute("autocorrect", "off");
    if (kind === "password") { inp.type = "password"; inp.autocomplete = "current-password"; inp.name = "password"; }
    else if (kind === "otp") { inp.type = "text"; inp.autocomplete = "one-time-code"; inp.inputMode = "numeric"; inp.name = "otp"; }
    else { inp.type = f.type === "email" ? "email" : "text"; inp.autocomplete = "username"; inp.name = "username"; }
    lab.append(inp); box.append(lab);
  }
  $("#rlsubmit").textContent = hasPw ? "Einloggen" : otp ? "Bestätigen" : "Weiter";
}
$("#rlform").addEventListener("submit", (e) => {
  e.preventDefault();
  const values = {};
  for (const inp of $$("#rlfields input")) if (inp.value) values[inp.dataset.fid] = inp.value;
  if (!Object.keys(values).length || !rl) return;
  rlSend({ type: "fill", values });
  for (const inp of $$("#rlfields input")) if (inp.type === "password" || inp.autocomplete === "one-time-code") inp.value = "";
  // Formular weg, Sicht frei. Kommt nichts Neues (z. B. falsches Passwort), Seite und Formular wieder zeigen.
  $("#rlform").hidden = true; document.activeElement?.blur?.();
  rlStatus("Wird geprüft …");
  clearTimeout(rl.timer);
  rl.timer = setTimeout(() => {
    if (!rl || rl.finished) return;
    $("#rlform").hidden = !$("#rlfields input"); rlShowPage(true); rlStatus("");
    lgFail("Noch nicht eingeloggt. Sieh dir die Seite an, ob eine Meldung kommt oder etwas anzutippen ist.");
  }, 8000);
});

// Tippen und Wischen im Bild: Tippen über "click" (geht zuverlässig auch am iPhone), Wischen über Pointer
(() => {
  const img = $("#rlimg"); let start = null, last = null, moved = false;
  const rel = (e) => { const r = img.getBoundingClientRect(); return { x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height, r }; };
  img.addEventListener("pointerdown", (e) => { start = last = rel(e); moved = false; });
  img.addEventListener("pointermove", (e) => {
    if (!start) return; const p = rel(e);
    if (Math.abs(p.y - start.y) * p.r.height > 10) moved = true;
    if (moved && Math.abs(p.y - last.y) > 0.02) { rlSend({ type: "scroll", x: p.x, y: p.y, dy: (last.y - p.y) }); last = p; }
  });
  const end = () => { setTimeout(() => { start = null; }, 0); };
  img.addEventListener("pointerup", end); img.addEventListener("pointercancel", end);
  img.addEventListener("click", (e) => {
    if (moved) { moved = false; return; }
    const p = rel(e); rlSend({ type: "tap", x: p.x, y: p.y });
  });
  img.addEventListener("wheel", (e) => { e.preventDefault(); const p = rel(e); rlSend({ type: "scroll", x: p.x, y: p.y, dy: e.deltaY / p.r.height }); }, { passive: false });
  const kbd = $("#rlkbd");
  kbd.addEventListener("input", () => { if (kbd.value) { rlSend({ type: "text", text: kbd.value }); kbd.value = ""; } });
  kbd.addEventListener("keydown", (e) => {
    if (["Backspace", "Enter", "Tab"].includes(e.key) && !kbd.value) { e.preventDefault(); rlSend({ type: "key", key: e.key }); }
  });
  $("#rlbs").onclick = () => rlSend({ type: "key", key: "Backspace" });
  $("#rlenter").onclick = () => rlSend({ type: "key", key: "Enter" });
  $("#rlback").onclick = () => rlSend({ type: "back" });
  $("#rlreload").onclick = () => rlSend({ type: "reload" });
})();

async function openLogin(sid, note, token) {
  loginSid = sid;
  const s = SERVICES[sid];
  $("#lgtitle").textContent = `Bei ${s.label} einloggen`;
  $("#lgmsg").textContent = note || ""; $("#lgmsg").className = note ? "msg warn" : "msg";
  if (rl) { rl.closing = true; rlSend({ type: "cancel" }); try { rl.ws.close(); } catch {} rl = null; }
  $("#lgother").open = false;
  const f = $("#lgfields"); f.textContent = "";
  if (s.fields.length) {
    const d = document.createElement("details");
    d.innerHTML = `<summary>Werte von Hand einfügen</summary><p class="hint">Eingeloggt im Browser: Entwicklerwerkzeuge → Web-Speicher → Cookies → ${s.domains[0]}. Werte kopieren:</p>`;
    for (const name of s.fields) d.append(Object.assign(document.createElement("input"), { name, placeholder: `Cookie „${name}“`, autocomplete: "off", spellcheck: false }));
    const b = Object.assign(document.createElement("button"), { type: "button", textContent: "Übernehmen", className: "primary wide" });
    b.onclick = () => {
      const exp = Math.floor(Date.now() / 1000) + 180 * 86400, lines = [];
      for (const inp of d.querySelectorAll("input")) {
        const v = inp.value.trim().replace(/^["']|["']$/g, "");
        if (!v) return lgFail(`Es fehlt: ${inp.name}`);
        if (/[\s;]/.test(v)) return lgFail(`„${inp.name}“ enthält ungültige Zeichen. Nur den Wert einfügen.`);
        for (const dom of s.domains.slice(0, 2)) lines.push(["." + dom, "TRUE", "/", "TRUE", exp, inp.name, v].join("\t"));
      }
      setAccount(sid, lines.join("\n")); lgDone();
    };
    d.append(b); f.append(d);
  }
  if (!$("#logindlg").open) $("#logindlg").showModal();
  startRemoteLogin(sid, token);
  if (rl) rl.note = note || "";
}

function lgFail(t) { $("#lgmsg").className = "msg"; $("#lgmsg").textContent = t; }
function lgDone(note) {
  const label = SERVICES[loginSid]?.label || "";
  toast(`✓ Eingeloggt bei ${label}` + (note ? ` (${note})` : ""));
  closeLogin(); renderAccounts(); renderWizardLogins(); updateDetect();
}
$("#lgfile").addEventListener("change", async (e) => {
  const f = e.target.files[0]; if (!f) return;
  const { took } = importCookies(await f.text(), loginSid);
  e.target.value = "";
  if (took.length) lgDone();
  else lgFail(`In der Datei ist kein gültiger ${SERVICES[loginSid].label}-Login. Erst im Browser einloggen, dann neu exportieren.`);
});

// ---------- Einrichtungsassistent ----------
let wzStep = 1;
function openWizard() {
  wzStep = 1; showWz();
  const chips = $("#wzservices"); chips.textContent = "";
  const used = store.get(USED, []);
  for (const [sid, s] of Object.entries(SERVICES)) {
    const l = document.createElement("label"); l.className = "chip";
    l.innerHTML = `<input type="checkbox" value="${sid}"><span></span>`;
    l.querySelector("span").textContent = s.label;
    l.querySelector("input").checked = used.includes(sid);
    chips.append(l);
  }
  $("#wizard").showModal();
}
function showWz() {
  $$(".wzstep").forEach((s) => s.hidden = +s.dataset.step !== wzStep);
  $("#wznext").textContent = wzStep === 4 ? "Los geht’s" : "Weiter";
  $("#wzskip").textContent = wzStep === 3 ? "Später einloggen" : "Überspringen";
  $("#wzskip").hidden = wzStep === 4;
  if (wzStep === 3) renderWizardLogins();
}
function renderWizardLogins() {
  const box = $("#wzlogins"); if (!box) return; box.textContent = "";
  const used = store.get(USED, []);
  if (!used.length) { box.innerHTML = '<p class="hint">Keine Dienste gewählt.</p>'; return; }
  for (const sid of used) {
    const row = document.createElement("div"); row.className = "wzlogin";
    const [cls, txt] = stateText(sid);
    row.innerHTML = `<strong></strong><span class="accstate ${cls}"></span>`;
    row.querySelector("strong").textContent = SERVICES[sid].label;
    row.querySelector("span").textContent = txt;
    if (loginInfo(sid).state !== "ok") {
      const b = Object.assign(document.createElement("button"), { type: "button", textContent: "Login" });
      b.onclick = () => openLogin(sid); row.append(b);
    }
    box.append(row);
  }
}
function finishWizard() { store.set(ONB, Date.now()); $("#wizard").close(); renderAccounts(); }
$("#wznext").onclick = () => {
  if (wzStep === 2) store.set(USED, $$("#wzservices input:checked").map((i) => i.value));
  if (wzStep === 4) return finishWizard();
  wzStep++; showWz();
};
$("#wzskip").onclick = () => {
  if (wzStep === 3) { wzStep = 4; return showWz(); }
  if (wzStep === 2) store.set(USED, $$("#wzservices input:checked").map((i) => i.value));
  finishWizard();
};

// ---------- Zertifikat und Updates ----------
async function checkCert() {
  // Über unsicheres HTTPS (Warnung weggeklickt) verweigern Browser den Service Worker. Daran erkennen wir es.
  let trusted = window.isSecureContext;
  if (trusted && "serviceWorker" in navigator) {
    try { await navigator.serviceWorker.register("/sw.js"); } catch { trusted = false; }
  } else if (!("serviceWorker" in navigator)) trusted = window.isSecureContext;
  if (!trusted && INFO.setup_url) {
    $("#certbar").hidden = false; $("#certlink").href = INFO.setup_url;
    $("#wzcert").hidden = false; $("#wzcertlink").href = INFO.setup_url;
  }
}

function renderUpdate() {
  const u = INFO.update || {};
  if (u.update_available) {
    $("#updbar").hidden = false;
    $("#updtext").textContent = `⬆ Neue Version v${u.latest} verfügbar (du hast v${INFO.version}).`;
    $("#updhow").textContent = u.how;
  }
}

// ---------- Teilen an Media-Leecher ----------
(() => {
  const os = /iPhone|iPad|iPod/.test(navigator.userAgent) ? "ios" : /Android/.test(navigator.userAgent) ? "android" : "desktop";
  $$("#sharehelp .os").forEach((d) => d.hidden = d.dataset.os !== os);
  const base = `${location.origin}/share?url=`;
  $("#shareurl").textContent = base;
  $("#sharecopy").onclick = async () => { try { await navigator.clipboard.writeText(base); toast("Kopiert."); } catch { toast(base); } };
  $$(".shareurl2").forEach((e) => e.textContent = base);
  $("#sharecopy2").onclick = $("#sharecopy").onclick;
  $("#sharehelp").hidden = !!store.get(SHAREDONE, null);
  $("#sharehide").onclick = (e) => { e.preventDefault(); e.stopPropagation(); store.set(SHAREDONE, Date.now()); $("#sharehelp").hidden = true;
    toast("Ausgeblendet. Wieder zu finden unter Konten → „Teilen einrichten“."); };
  $("#shareshow").onclick = () => { localStorage.removeItem(SHAREDONE); $("#sharehelp").hidden = false; $("#sharehelp").open = true; showTab("single");
    $("#sharehelp").scrollIntoView({ behavior: "smooth" }); };
})();

// ---------- Android: als App installieren (dann im Teilen-Menü) ----------
let pwaPrompt = null;
window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault(); pwaPrompt = e; $("#pwainstall").hidden = false; $("#pwamanual").hidden = true;
});
$("#pwainstall").onclick = async () => {
  if (!pwaPrompt) return;
  pwaPrompt.prompt();
  const { outcome } = await pwaPrompt.userChoice; pwaPrompt = null; $("#pwainstall").hidden = true;
  if (outcome === "accepted") { store.set(SHAREDONE, Date.now()); toast("✓ Installiert. Media-Leecher steht jetzt im Teilen-Menü."); }
};
window.addEventListener("appinstalled", () => { store.set(SHAREDONE, Date.now()); $("#sharehelp").hidden = true; });

// ---------- Login-Brücke (Browser-Erweiterung auf DIESEM Gerät) ----------
window.addEventListener("message", (e) => {
  if (e.source !== window || e.origin !== location.origin || e.data?.type !== "ml-ext-cookies") return;
  const { took, noLogin } = importCookies(String(e.data.cookies || ""));
  renderAccounts(); renderWizardLogins(); updateDetect();
  toast(took.length ? `✓ Aus diesem Browser übernommen: ${took.join(", ")}` + (noLogin.length ? ` (ungültig: ${noLogin.join(", ")})` : "")
                    : "Keine gültigen Logins erhalten.");
});
(() => {
  const ua = navigator.userAgent;
  const kind = /Firefox|Waterfox|LibreWolf/.test(ua) ? "ff" : "chrome";
  $$("#exthelp .os").forEach((d) => d.hidden = d.dataset.os !== kind);
  if (/iPhone|iPad|iPod/.test(ua) || (/Android/.test(ua) && !/Firefox/.test(ua))) $("#exthelp").hidden = true;
})();

// ---------- Start ----------
(async function init() {
  try {
    [INFO, SERVICES] = await Promise.all([api("/api/info"), api("/api/services")]);
  } catch { return; }
  $("#ver").textContent = "v" + INFO.version;
  $("#fver").textContent = `Media-Leecher v${INFO.version}`;
  $("#where").textContent = `Daten verweilen auf dem Host nur im RAM, Aufenthalt max. ${INFO.ttl_minutes} Min.`;
  if (INFO.ios_shortcut) { $("#iosquick").hidden = false; $("#iosbuild").hidden = true; $("#iosshortcut").href = INFO.ios_shortcut; }
  renderUpdate(); setInterval(async () => { try { INFO = await api("/api/info"); renderUpdate(); } catch {} }, 30 * 60 * 1000);
  setTimeout(async () => { try { INFO = await api("/api/info"); renderUpdate(); } catch {} }, 60 * 1000);
  checkCert();
  dropExpired();
  updateDetect();
  if (INFO.profile_module) {
    $("#profiletab").hidden = false;
    const s = document.createElement("script"); s.src = "/profile/tab.js"; document.body.append(s);
  }
  try {
    const live = new Map((await api("/api/jobs")).map((j) => [j.id, j]));
    for (const h of store.get(HIST, []).slice().reverse()) {
      const j = live.get(h.id);
      if (j) { renderJob(j); if (j.state === "running") poll(j.id); }
      else renderJob(h, false);
    }
  } catch {}
  const pending = rlSaved();
  if (pending && SERVICES[pending.sid]) openLogin(pending.sid, "", pending.token);  // nach Neuladen weitermachen
  else if (!store.get(ONB, null)) openWizard();
  // Link aus dem „Teilen“-Menü des Handys
  const shared = new URLSearchParams(location.search).get("link");
  if (shared) { store.set(SHAREDONE, Date.now()); $("#sharehelp").hidden = true; history.replaceState(null, "", "/"); $("#url").value = shared; updateDetect(); showPreview(shared); }
})();
