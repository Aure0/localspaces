const state = {
  projects: [],
  categories: [],
  system: null,
  category: "all",
  search: "",
  logSource: "all",
  autoScroll: true,
  installing: new Set(),
};

const $ = (sel) => document.querySelector(sel);

function toast(message, kind = "") {
  const el = document.createElement("div");
  el.className = "toast " + kind;
  el.textContent = message;
  $("#toasts").appendChild(el);
  setTimeout(() => el.remove(), 5000);
}

async function api(path, options = {}) {
  const resp = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!resp.ok) {
    let detail = resp.statusText;
    try { detail = (await resp.json()).detail || detail; } catch (e) {}
    throw new Error(detail);
  }
  return resp.json();
}

function fmtBytesGb(gb) {
  return gb == null ? "?" : gb >= 1 ? `${gb} Go` : `${Math.round(gb * 1024)} Mo`;
}

async function applySettings() {
  try {
    const data = await api("/api/settings");
    const v = data.values;
    const theme = v.theme || "dark";
    const effective = theme === "auto" ? (window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark") : theme;
    document.documentElement.dataset.theme = effective;
    document.body.classList.toggle("compact", v.density === "compact");
    document.documentElement.style.setProperty("--term-h", (v.terminal_height || 260) + "px");
    document.body.classList.toggle("no-ts", v.log_timestamps === false);
    const auto = $("#autoScroll");
    if (auto) auto.checked = v.autoscroll_logs !== false;
    state.autoScroll = v.autoscroll_logs !== false;
  } catch (e) {}
}

async function loadSystem(refresh = false) {
  try {
    state.system = await api("/api/system" + (refresh ? "?refresh=true" : ""));
    const s = state.system;
    const os = s.os.edition || s.os.distro || `${s.os.system} ${s.os.release}`;
    const cpu = `${s.cpu.model} · ${s.cpu.cores} cœurs`;
    const ram = `${fmtBytesGb(s.ram.available_gb)} / ${fmtBytesGb(s.ram.total_gb)} RAM`;
    const gpu = s.gpus.gpus.length ? s.gpus.gpus[0].name + (s.gpus.cuda_available ? ` (CUDA ${s.gpus.gpus[0].cuda || "?"})` : "") : "Aucun GPU";
    const disk = `${fmtBytesGb(s.disk.free_gb)} libres`;
    const py = `Python ${s.python.version}`;
    $("#sysChips").innerHTML = [os, cpu, ram, gpu, disk, py]
      .map((c) => `<span class="chip"><b>${escapeHtml(c)}</b></span>`)
      .join("");
  } catch (e) {
    $("#sysChips").innerHTML = `<span class="chip">Erreur de détection: ${escapeHtml(e.message)}</span>`;
  }
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = String(text);
  return div.innerHTML;
}

function renderSidebar() {
  const nav = $("#categories");
  const counts = {};
  for (const p of state.projects) counts[p.category] = (counts[p.category] || 0) + 1;
  const names = ["all", ...Object.keys(counts).sort()];
  nav.innerHTML = "";
  for (const name of names) {
    const btn = document.createElement("button");
    btn.className = "cat-btn" + (state.category === name ? " active" : "");
    const label = name === "all" ? "Tous les projets" : name;
    const n = name === "all" ? state.projects.length : counts[name] || 0;
    btn.innerHTML = `<span>${escapeHtml(label)}</span><span class="n">${n}</span>`;
    btn.onclick = () => { state.category = name; renderSidebar(); renderGrid(); };
    nav.appendChild(btn);
  }
}

function statusBadge(p) {
  const st = p.status || {};
  const parts = [];
  if (p.update_available) parts.push(`<span class="badge-status update">⟳ MAJ dispo</span>`);
  if (st.running) parts.push(`<span class="badge-status running">● en cours</span>`);
  else if (st.status === "starting") parts.push(`<span class="badge-status starting">démarrage…</span>`);
  else if (st.status === "error") parts.push(`<span class="badge-status error">erreur</span>`);
  else if (st.installed) parts.push(`<span class="badge-status installed">installé</span>`);
  else parts.push(`<span class="badge-status">non installé</span>`);
  return parts.join(" ");
}

function requirementWarnings(p) {
  const s = state.system;
  if (!s) return "";
  const warns = [];
  if (p.min_ram_gb && s.ram.total_gb != null && s.ram.total_gb < p.min_ram_gb)
    warns.push(`RAM insuffisante (${fmtBytesGb(s.ram.total_gb)} < ${p.min_ram_gb} Go requis)`);
  if (p.min_disk_gb && s.disk.free_gb != null && s.disk.free_gb < p.min_disk_gb)
    warns.push(`Disque insuffisant (${fmtBytesGb(s.disk.free_gb)} libres < ${p.min_disk_gb} Go requis)`);
  if (p.gpu_recommended && !s.gpus.gpu_recommended_ok)
    warns.push("GPU recommandé : fonctionnement CPU possible mais lent");
  return warns.map((w) => `<div class="warn-req">⚠ ${escapeHtml(w)}</div>`).join("");
}

function cardHtml(p) {
  const st = p.status || {};
  const installing = state.installing.has(p.id);
  const tags = (p.tags || []).map((t) => `<span class="tag">${escapeHtml(t)}</span>`).join("");
  const upstream = p.upstream ? `<a class="tag" href="${escapeHtml(p.upstream)}" target="_blank" rel="noopener">↗ source</a>` : "";
  return `
  <article class="card" data-id="${escapeHtml(p.id)}">
    <div class="card-top">
      <div class="card-icon">${p.icon || "🧩"}</div>
      <div class="card-title">
        <h3>${escapeHtml(p.name)}</h3>
        <span class="card-cat">${escapeHtml(p.category)}</span>
      </div>
      ${statusBadge(p)}
    </div>
    <p class="card-desc">${escapeHtml(p.description)}</p>
    ${requirementWarnings(p)}
    <div class="tags">${tags}${upstream}</div>
    <div class="card-actions">
      ${installing
        ? `<button class="btn" disabled>Installation…</button>`
        : st.installed
          ? `<button class="btn" data-act="install" data-id="${p.id}">Réinstaller</button>`
          : `<button class="btn primary" data-act="install" data-id="${p.id}">Installer</button>`}
      ${st.installed && !st.running ? `<button class="btn go" data-act="start" data-id="${p.id}">▶ Lancer</button>` : ""}
      ${st.running ? `<button class="btn danger" data-act="stop" data-id="${p.id}">■ Arrêter</button>` : ""}
      ${st.running && st.url ? `<button class="btn" data-act="open" data-id="${p.id}">Ouvrir ↗</button>` : ""}
      ${st.installed ? `<button class="btn" data-act="update" data-id="${p.id}">⟳ Mettre à jour</button>` : ""}
      <button class="btn" data-act="logs" data-id="${p.id}">Journal</button>
      ${st.installed ? `<button class="btn danger" data-act="uninstall" data-id="${p.id}">Désinstaller</button>` : ""}
    </div>
  </article>`;
}

function filteredProjects() {
  const q = state.search.trim().toLowerCase();
  return state.projects.filter((p) => {
    if (state.category !== "all" && p.category !== state.category) return false;
    if (!q) return true;
    const hay = `${p.name} ${p.description} ${(p.tags || []).join(" ")} ${p.category}`.toLowerCase();
    return hay.includes(q);
  });
}

function renderGrid() {
  const list = filteredProjects();
  $("#grid").innerHTML = list.length
    ? list.map(cardHtml).join("")
    : `<div class="empty">Aucun projet ne correspond à la recherche.</div>`;
  $("#count").textContent = `${list.length} projet${list.length > 1 ? "s" : ""}`;
  $("#sectionTitle").textContent = state.category === "all" ? "Catalogue" : state.category;
}

async function loadCatalog() {
  const data = await api("/api/catalog");
  state.projects = data.projects;
  state.categories = data.categories;
  renderSidebar();
  renderGrid();
  renderTermFilter();
}

async function refreshStatuses() {
  try {
    const data = await api("/api/catalog");
    state.projects = data.projects;
    renderGrid();
  } catch (e) {}
}

async function onAction(act, id) {
  const p = state.projects.find((x) => x.id === id);
  try {
    if (act === "install") {
      state.installing.add(id);
      renderGrid();
      const res = await api(`/api/projects/${id}/install`, { method: "POST" });
      if (res.job_id) pollJob(res.job_id, id);
      else { toast(`${p.name} est déjà installé.`, "ok"); state.installing.delete(id); renderGrid(); }
    } else if (act === "update") {
      const res = await api(`/api/projects/${id}/update`, { method: "POST" });
      if (res.job_id) pollJob(res.job_id, id);
      toast(`Mise à jour de ${p.name} lancée (le projet est arrêté puis redémarré si nécessaire).`);
    } else if (act === "start") {
      await api(`/api/projects/${id}/start`, { method: "POST" });
      toast(`${p.name} démarré.`, "ok");
      await loadCatalog();
    } else if (act === "stop") {
      await api(`/api/projects/${id}/stop`, { method: "POST" });
      toast(`${p.name} arrêté.`);
      await loadCatalog();
    } else if (act === "open") {
      const url = (p.status || {}).url;
      if (url) window.open(url, "_blank");
    } else if (act === "uninstall") {
      if (!confirm(`Désinstaller ${p.name} ? Les fichiers téléchargés seront supprimés.`)) return;
      await api(`/api/projects/${id}`, { method: "DELETE" });
      toast(`${p.name} désinstallé.`);
      await loadCatalog();
    } else if (act === "logs") {
      state.logSource = `project:${id}`;
      $("#termFilter").value = state.logSource;
      connectLogs();
      $("#terminal").classList.remove("collapsed");
    }
  } catch (e) {
    toast(`${p ? p.name : id} — ${e.message}`, "err");
    if (act === "install") { state.installing.delete(id); renderGrid(); }
  }
}

async function pollJob(jobId, projectId) {
  const timer = setInterval(async () => {
    try {
      const job = await api(`/api/jobs/${jobId}`);
      if (job.status === "success" || job.status === "failed") {
        clearInterval(timer);
        state.installing.delete(projectId);
        const p = state.projects.find((x) => x.id === projectId);
        const action = job.kind === "update" ? "mise à jour" : "installation";
        const okMsg = job.kind === "update" ? "mis à jour avec succès" : "installé avec succès";
        toast(job.status === "success" ? `${p ? p.name : projectId} ${okMsg}.` : `Échec de la ${action} de ${p ? p.name : projectId} — voir le terminal.`, job.status === "success" ? "ok" : "err");
        await loadCatalog();
      }
    } catch (e) {
      clearInterval(timer);
      state.installing.delete(projectId);
      renderGrid();
    }
  }, 1500);
}

async function checkUpdates() {
  for (const p of state.projects) {
    if (!p.status || !p.status.installed) continue;
    try {
      const res = await api(`/api/projects/${p.id}/update/check`);
      p.update_available = res.update_available === true;
    } catch (e) {
      p.update_available = false;
    }
  }
  renderGrid();
}

function renderTermFilter() {
  const sel = $("#termFilter");
  const current = sel.value || state.logSource;
  const options = [
    `<option value="all">Tous les logs</option>`,
    `<option value="app">Application</option>`,
    ...state.projects.map((p) => `<option value="project:${p.id}">${escapeHtml(p.name)}</option>`),
  ];
  sel.innerHTML = options.join("");
  sel.value = [...sel.options].some((o) => o.value === current) ? current : "all";
  state.logSource = sel.value;
}

let eventSource = null;

function connectLogs() {
  if (eventSource) eventSource.close();
  const url = `/api/logs/stream?source=${encodeURIComponent(state.logSource)}&tail=300`;
  eventSource = new EventSource(url);
  eventSource.onmessage = (ev) => {
    try {
      appendLog(JSON.parse(ev.data));
    } catch (e) {}
  };
  eventSource.onerror = () => {};
}

function appendLog(rec) {
  const body = $("#termBody");
  const line = document.createElement("div");
  line.className = `term-line ${rec.level}`;
  const t = new Date(rec.ts * 1000);
  const hh = String(t.getHours()).padStart(2, "0");
  const mm = String(t.getMinutes()).padStart(2, "0");
  const ss = String(t.getSeconds()).padStart(2, "0");
  line.innerHTML = `<span class="t">${hh}:${mm}:${ss}</span><span class="s">${escapeHtml(rec.source)}</span><span class="m"></span>`;
  line.querySelector(".m").textContent = rec.message;
  body.appendChild(line);
  while (body.children.length > 3000) body.firstChild.remove();
  if (state.autoScroll) body.scrollTop = body.scrollHeight;
}

function initTerminal() {
  $("#autoScroll").onchange = (e) => { state.autoScroll = e.target.checked; };
  $("#clearTerm").onclick = () => { $("#termBody").innerHTML = ""; };
  $("#toggleTerm").onclick = () => $("#terminal").classList.toggle("collapsed");
  $("#termFilter").onchange = (e) => { state.logSource = e.target.value; connectLogs(); };

  const term = $("#terminal");
  const drag = $("#termDrag");
  let dragging = false;
  drag.addEventListener("pointerdown", (e) => {
    if (e.target.closest("select,button,label,input")) return;
    dragging = true;
    drag.setPointerCapture(e.pointerId);
  });
  drag.addEventListener("pointermove", (e) => {
    if (!dragging) return;
    const h = Math.min(Math.max(window.innerHeight - e.clientY, 38), window.innerHeight - 120);
    document.documentElement.style.setProperty("--term-h", h + "px");
  });
  drag.addEventListener("pointerup", () => { dragging = false; });
}

document.addEventListener("DOMContentLoaded", async () => {
  $("#search").addEventListener("input", (e) => { state.search = e.target.value; renderGrid(); });
  $("#refreshSys").onclick = async () => { await loadSystem(true); renderGrid(); };
  $("#grid").addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-act]");
    if (btn) onAction(btn.dataset.act, btn.dataset.id);
  });
  initTerminal();
  await applySettings();
  await loadSystem();
  await loadCatalog();
  checkUpdates();
  connectLogs();
  setInterval(refreshStatuses, 5000);
  setInterval(checkUpdates, 60000);
});
