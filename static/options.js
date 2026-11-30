const $ = (sel) => document.querySelector(sel);

function toast(message, kind = "") {
  const el = document.createElement("div");
  el.className = "toast " + kind;
  el.textContent = message;
  $("#toasts").appendChild(el);
  setTimeout(() => el.remove(), 4000);
}

async function api(path, options = {}) {
  const resp = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  if (!resp.ok) {
    let detail = resp.statusText;
    try { detail = (await resp.json()).detail || detail; } catch (e) {}
    throw new Error(Array.isArray(detail) ? detail.map((d) => d.msg || d).join("; ") : detail);
  }
  return resp.json();
}

function applyTheme(values) {
  const theme = values.theme || "dark";
  const effective = theme === "auto" ? (window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark") : theme;
  document.documentElement.dataset.theme = effective;
  document.body.classList.toggle("compact", values.density === "compact");
}

function buildControl(opt, values, onSave) {
  const row = document.createElement("div");
  row.className = "opt-row";
  const label = document.createElement("label");
  label.className = "opt-label";
  label.textContent = opt.label;
  const desc = document.createElement("div");
  desc.className = "opt-desc";
  desc.textContent = opt.desc || "";
  row.appendChild(label);
  row.appendChild(desc);

  let input;
  if (opt.type === "bool") {
    input = document.createElement("input");
    input.type = "checkbox";
    input.checked = !!values[opt.key];
    input.onchange = () => onSave(opt.key, input.checked);
  } else if (opt.type === "select") {
    input = document.createElement("select");
    for (const c of opt.choices) {
      const o = document.createElement("option");
      o.value = c;
      o.textContent = c;
      if (c === values[opt.key]) o.selected = true;
      input.appendChild(o);
    }
    input.onchange = () => onSave(opt.key, input.value);
  } else if (opt.type === "int") {
    input = document.createElement("input");
    input.type = "number";
    input.min = opt.min;
    input.max = opt.max;
    input.value = values[opt.key];
    input.onchange = () => onSave(opt.key, parseInt(input.value, 10));
  } else if (opt.type === "list") {
    input = document.createElement("input");
    input.type = "text";
    input.value = (values[opt.key] || []).join(", ");
    input.placeholder = "id1, id2, …";
    input.onchange = () => onSave(opt.key, input.value);
  } else {
    input = document.createElement("input");
    input.type = "text";
    input.value = values[opt.key] || "";
    input.onchange = () => onSave(opt.key, input.value);
  }
  input.className = "opt-input";
  input.id = "opt-" + opt.key;
  row.appendChild(input);
  return row;
}

async function save(key, value) {
  try {
    const res = await api("/api/settings", { method: "PUT", body: JSON.stringify({ [key]: value }) });
    applyTheme(res.values);
    toast("Enregistré : " + key, "ok");
  } catch (e) {
    toast("Erreur: " + e.message, "err");
  }
}

async function loadAndRender() {
  const data = await api("/api/settings");
  const values = data.values;
  applyTheme(values);
  const host = $("#optSections");
  host.innerHTML = "";
  for (const cat of data.schema) {
    const sec = document.createElement("section");
    sec.className = "opt-section";
    const h = document.createElement("h3");
    h.textContent = cat.name;
    sec.appendChild(h);
    for (const opt of cat.options) {
      sec.appendChild(buildControl(opt, values, save));
    }
    host.appendChild(sec);
  }
}

async function reset(scope, label, confirmMsg) {
  if (!confirm(confirmMsg)) return;
  try {
    await api("/api/admin/reset", { method: "POST", body: JSON.stringify({ scope }) });
    toast(label + " effectué.", "ok");
    if (scope === "settings") await loadAndRender();
  } catch (e) {
    toast("Erreur: " + e.message, "err");
  }
}

document.addEventListener("DOMContentLoaded", () => {
  loadAndRender().catch((e) => toast("Chargement impossible: " + e.message, "err"));
  $("#resetProjects").onclick = () => reset("projects", "Désinstallation totale", "Vraiment désinstaller TOUS les projets (fichiers supprimés) ?");
  $("#resetLogs").onclick = () => reset("logs", "Logs vidés", "Vider tous les logs (mémoire + app.log) ?");
  $("#resetSettings").onclick = () => reset("settings", "Réglages réinitialisés", "Revenir aux réglages par défaut ?");
});
