// Media-Leecher Login-Brücke
// Liest auf Knopfdruck nur die Login-Cookies der unten gelisteten Dienste aus DIESEM Browser
// und übergibt sie per postMessage an die gerade offene Media-Leecher-Seite (Tab, in dem du das Popup geöffnet hast).
// Die App speichert sie dort im localStorage. Die Erweiterung selbst speichert nichts und sendet nichts ins Netz.
const api = globalThis.browser ?? globalThis.chrome;
const IS_FF = typeof globalThis.browser !== "undefined" && !!api.runtime.getBrowserInfo;

const SERVICES = {
  instagram: { label: "Instagram", domains: ["instagram.com"], login: ["sessionid"] },
  facebook: { label: "Facebook", domains: ["facebook.com"], login: ["c_user"] },
  x: { label: "X / Twitter", domains: ["x.com", "twitter.com"], login: ["auth_token"] },
  tiktok: { label: "TikTok", domains: ["tiktok.com"], login: ["sessionid"] },
  youtube: { label: "YouTube", domains: ["youtube.com"], login: ["SAPISID", "__Secure-3PAPISID"] },
  reddit: { label: "Reddit", domains: ["reddit.com"], login: ["reddit_session", "token_v2"] },
  threads: { label: "Threads", domains: ["threads.net", "threads.com"], login: ["sessionid"] },
  pinterest: { label: "Pinterest", domains: ["pinterest.com", "pinterest.de"], login: ["_pinterest_sess"] },
  vimeo: { label: "Vimeo", domains: ["vimeo.com"], login: ["vimeo"] },
};

const $ = (s) => document.querySelector(s);
let tab = null;
const found = {};  // sid -> Cookie-Liste

async function cookiesOf(domain) {
  const q = { domain };
  if (IS_FF) q.firstPartyDomain = null;  // auch bei First-Party-Isolation (LibreWolf u. a.)
  try { return await api.cookies.getAll(q); } catch { delete q.firstPartyDomain; return api.cookies.getAll(q); }
}

function netscape(c) {
  const dom = c.hostOnly ? c.domain : (c.domain.startsWith(".") ? c.domain : "." + c.domain);
  return [dom, c.hostOnly ? "FALSE" : "TRUE", c.path || "/", c.secure ? "TRUE" : "FALSE",
          String(Math.floor(c.expirationDate || 0)), c.name, c.value].join("\t");
}

async function isMediaLeecher(tabId) {
  // Prüft im Tab, ob es wirklich die Media-Leecher-App ist (activeTab: nur dieser Tab, nur nach deinem Tippen)
  const [r] = await api.scripting.executeScript({ target: { tabId },
    func: () => document.querySelector('meta[name="application-name"]')?.content === "Media-Leecher" && location.protocol === "https:" });
  return !!r?.result;
}

async function ensureHostAccess() {
  // Firefox (MV3) kann den Zugriff auf die Dienst-Domains erst nachträglich erteilen lassen
  const origins = api.runtime.getManifest().optional_host_permissions;
  try { if (await api.permissions.contains({ origins })) return true; } catch { return true; }
  $("#where").className = "hint err";
  $("#where").textContent = "Einmal erlauben, die Login-Cookies der aufgeführten Dienste zu lesen. Die Erlaubnis wird nach dem Übergeben sofort wieder entzogen.";
  const b = $("#send"); b.disabled = false; b.textContent = "Erlauben";
  await new Promise((res) => { b.onclick = async () => { if (await api.permissions.request({ origins })) res(); }; });
  b.textContent = "Ausgewählte übergeben"; b.onclick = send; return true;
}

async function init() {
  [tab] = await api.tabs.query({ active: true, currentWindow: true });
  await ensureHostAccess();
  let ok = false;
  try { ok = tab && await isMediaLeecher(tab.id); } catch {}
  let origin = ""; try { origin = new URL(tab.url).origin; } catch {}
  if (!ok) {
    $("#where").innerHTML = "Öffne zuerst <b>Media-Leecher</b> in diesem Browser und tippe dann dort auf diese Erweiterung.";
    $("#where").className = "hint err";
  } else {
    $("#where").innerHTML = "";
    $("#where").append("Ziel: ", Object.assign(document.createElement("code"), { textContent: origin || "Media-Leecher" }));
  }
  const list = $("#list");
  for (const [sid, s] of Object.entries(SERVICES)) {
    const all = (await Promise.all(s.domains.map(cookiesOf))).flat();
    const now = Date.now() / 1000;
    const logged = all.some((c) => s.login.includes(c.name) && c.value && (!c.expirationDate || c.expirationDate > now));
    const row = document.createElement("div"); row.className = "row";
    row.innerHTML = `<label><input type="checkbox"><span></span></label><span class="st"></span>`;
    row.querySelector("span").textContent = s.label;
    const cb = row.querySelector("input"); cb.value = sid; cb.checked = logged; cb.disabled = !logged || !ok;
    row.querySelector(".st").textContent = logged ? "eingeloggt" : "nicht eingeloggt";
    row.querySelector(".st").className = "st" + (logged ? " ok" : "");
    if (logged) found[sid] = all;
    list.append(row);
  }
  $("#send").disabled = !ok || !Object.keys(found).length;
  if (ok && !Object.keys(found).length) $("#msg").textContent = "In diesem Browser bist du bei keinem der Dienste eingeloggt.";
}

async function send() {
  const sids = [...document.querySelectorAll("#list input:checked")].map((i) => i.value);
  const text = sids.flatMap((sid) => found[sid].map(netscape)).join("\n");
  if (!text) return;
  $("#send").disabled = true;
  try {
    const [r] = await api.scripting.executeScript({ target: { tabId: tab.id }, args: [text],
      func: (t) => {
        if (document.querySelector('meta[name="application-name"]')?.content !== "Media-Leecher") return false;
        window.postMessage({ type: "ml-ext-cookies", cookies: t }, location.origin);
        return true;
      } });
    if (!r?.result) throw new Error("Seite ist nicht Media-Leecher");
    // Lese-Erlaubnis sofort wieder abgeben: keine Dauerrechte
    try { await api.permissions.remove({ origins: api.runtime.getManifest().optional_host_permissions }); } catch {}
    $("#msg").className = "hint ok";
    $("#msg").textContent = `✓ Übergeben: ${sids.map((s) => SERVICES[s].label).join(", ")}. Lese-Erlaubnis wieder entzogen.`;
    $("#list").hidden = true;
    const b = $("#send"); b.disabled = false; b.textContent = "Erweiterung jetzt entfernen";
    b.onclick = () => api.management.uninstallSelf({ showConfirmDialog: true }).catch(() => {});
  } catch (e) {
    $("#msg").className = "hint err"; $("#msg").textContent = "Fehler: " + e.message; $("#send").disabled = false;
  }
}
$("#send").onclick = send;

init();
