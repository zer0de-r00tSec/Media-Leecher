// Kleiner Markdown-Renderer nur für unsere eigene FAQ.md (Überschriften, Listen, Fett, Code, Links, Tabellen, details).
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const slug = (t) => t.toLowerCase().replace(/[^\p{L}\p{N}\p{M}\s_-]/gu, "").replace(/\s/g, "-");  // wie GitHub
function inline(s) {
  const code = [];
  s = s.replace(/`([^`]+)`/g, (_, c) => { code.push(c); return `\u0000${code.length - 1}\u0000`; });
  s = esc(s)
    .replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>")
    .replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<i>$2</i>")
    .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, t, u) => {
      const ext = /^https?:/.test(u);
      return `<a href="${u.replace(/"/g, "")}"${ext ? ' target="_blank" rel="noreferrer"' : ""}>${t}</a>`;
    });
  return s.replace(/\u0000(\d+)\u0000/g, (_, i) => `<code>${esc(code[+i])}</code>`);
}
function render(md) {
  const out = []; const lines = md.split("\n"); let list = null, para = [];
  const flush = () => { if (para.length) { out.push(`<p>${para.map(inline).join("<br>")}</p>`); para = []; }
                        if (list) { out.push(`</${list}>`); list = null; } };
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i];
    if (l.startsWith("```")) { flush(); const buf = []; while (++i < lines.length && !lines[i].startsWith("```")) buf.push(lines[i]);
      out.push(`<pre>${esc(buf.join("\n"))}</pre>`); continue; }
    if (/^<\/?details>$/.test(l.trim())) { flush(); out.push(l.trim()); continue; }
    const sm = l.trim().match(/^<summary>(.*)<\/summary>$/);
    if (sm) { flush(); out.push(`<summary>${inline(sm[1].replace(/<\/?b>/g, "**"))}</summary>`); continue; }
    const h = l.match(/^(#{1,4})\s+(.*)/);
    if (h) { flush(); const n = Math.min(h[1].length + 1, 4); out.push(`<h${n} id="${slug(h[2])}">${inline(h[2])}</h${n}>`); continue; }
    if (/^---+\s*$/.test(l)) { flush(); out.push("<hr>"); continue; }
    if (l.startsWith("|")) { flush(); const rows = [];
      for (; i < lines.length && lines[i].startsWith("|"); i++) rows.push(lines[i]);
      i--; const cells = (r) => r.replace(/^\||\|$/g, "").split("|").map((c) => inline(c.trim()));
      let t = "<div class='tbl'><table><tr>" + cells(rows[0]).map((c) => `<th>${c}</th>`).join("") + "</tr>";
      for (const r of rows.slice(2)) t += "<tr>" + cells(r).map((c) => `<td>${c}</td>`).join("") + "</tr>";
      out.push(t + "</table></div>"); continue; }
    const li = l.match(/^(\s*)([-*]|\d+\.)\s+(.*)/);
    if (li) { if (para.length) { out.push(`<p>${para.map(inline).join("<br>")}</p>`); para = []; }
      const kind = /\d/.test(li[2]) ? "ol" : "ul";
      if (list !== kind) { if (list) out.push(`</${list}>`); out.push(`<${kind}>`); list = kind; }
      out.push(`<li>${inline(li[3])}</li>`); continue; }
    if (list && /^\s{2,}\S/.test(l)) { out[out.length - 1] = out[out.length - 1].replace(/<\/li>$/, " " + inline(l.trim()) + "</li>"); continue; }
    if (!l.trim()) { flush(); continue; }
    if (list) { out.push(`</${list}>`); list = null; }
    para.push(l.trim());
  }
  flush();
  return out.join("\n");
}
window.renderMarkdown = render;
