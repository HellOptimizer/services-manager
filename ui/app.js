/* Services Manager — logique de l'interface. Toutes les actions passent par window.pywebview.api (moteur Python). */
"use strict";

const $ = (s, root = document) => root.querySelector(s);
const api = () => window.pywebview.api;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" } [c]));
const nb = (s) => String(s ?? "").replace(/ ([:;!?»])/g, " $1").replace(/« /g, "« ");
const plural = (n, s = "s") => (n > 1 ? s : "");
const icon = (id, cls = "") => `<svg class="${cls}"><use href="#${id}"/></svg>`;
const DISABLED = 4;
const PAGE_SIZE = 80;

const S = {
  ready: false,
  page: "home",
  admin: true,
  cats: [],
  entries: [],
  byName: {},
  services: {},
  list: [],
  backup: { entries: [] },
  history: [],
  lastSeq: 0,
  busy: new Set(),
  errors: {},
  notes: {},
  openDetails: new Set(),
  openSvc: null,
  query: "",
  filter: "all",
  shown: PAGE_SIZE,
  working: false,
};

/* ================================================================ démarrage */
window.addEventListener("pywebviewready", boot);

async function boot() {
  const st = await api().init();
  document.documentElement.dataset.theme = st.theme;
  S.admin = st.admin;
  S.cats = st.categories;
  S.entries = st.entries;
  S.backup = st.backup;
  S.entries.forEach((e) => (S.byName[e.name.toLowerCase()] = e));
  S.history = st.history || [];
  S.lastSeq = S.history.reduce((m, e) => Math.max(m, e.seq || 0), 0);
  S.app = st.app;
  S.windows = `${st.windows} · build ${st.build}`;
  document.title = `${st.app.name} ${st.app.version}`;
  $("#brandSub").textContent = `${st.windows} · v${st.app.version}`;
  const pill = $("#adminPill");
  if (!S.admin) {
    pill.classList.add("limited");
    pill.querySelector("span").textContent = "Mode limité";
    pill.title = "Relancer en administrateur";
    pill.onclick = elevate;
  }
  $("#btnSite").onclick = () => api().open_site();
  $("#btnSupport").onclick = () => api().open_support();
  $("#nav").addEventListener("click", (ev) => {
    const item = ev.target.closest("[data-page]");
    if (item) go(item.dataset.page);
  });
  $("#page").addEventListener("click", onPageClick);
  $("#page").addEventListener("input", onInput);
  render();
  poll();
  setInterval(() => { if (S.ready && !S.working && !document.hidden) api().refresh(); }, 8000);
}

function poll() {
  api().poll().then((events) => events.forEach(onEvent)).catch(() => {}).finally(() => setTimeout(poll, 120));
}

function onEvent(e) {
  switch (e.kind) {
    case "ready":
      S.ready = true;
      setTimeout(() => $("#splash").classList.add("done"), 200);
      render();
      break;
    case "services":
      S.services = {};
      e.items.forEach((s) => (S.services[s.name.toLowerCase()] = s));
      S.list = e.items;
      render(true);
      break;
    case "service": {
      const key = e.item.name.toLowerCase();
      S.services[key] = e.item;
      const index = S.list.findIndex((s) => s.name.toLowerCase() === key);
      if (index >= 0) S.list[index] = e.item;
      render(true);
      break;
    }
    case "done": {
      const key = (e.name || "").toLowerCase();
      S.busy.delete(key);
      if (e.error) {
        S.errors[key] = e.error;
        toast(e.error, "error");
      } else {
        delete S.errors[key];
        if (e.note) S.notes[key] = e.note;
        else delete S.notes[key];
      }
      render(true);
      break;
    }
    case "backup":
      S.backup = e;
      render(true);
      break;
    case "job":
      onJob(e);
      break;
    case "result":
      onResult(e);
      break;
    case "log":
      if (e.seq && e.seq <= S.lastSeq) break;
      S.lastSeq = Math.max(S.lastSeq, e.seq || 0);
      S.history.push(e);
      if (S.history.length > 300) S.history.shift();
      if (S.page === "backup") render(true);
      break;
    case "toast":
      toast(e.text, e.level === "error" ? "error" : "info");
      break;
  }
}

/* ================================================================ navigation et rendu */
const svcOf = (entry) => S.services[entry.name.toLowerCase()];
const isDisabled = (s) => s && s.start === DISABLED;
const present = (list) => list.filter((e) => svcOf(e));

function go(page) {
  S.page = page;
  S.openSvc = null;
  const el = $("#page");
  el.style.animation = "none";
  el.offsetHeight;
  el.style.animation = "";
  $("#content").scrollTop = 0;
  render();
  if (S.ready) api().refresh();
}

/* soft = mise à jour sans reconstruire le champ de recherche (garde le curseur et la saisie) */
function render(soft = false) {
  renderNav();
  if (soft && S.page === "all" && $("#svcList")) {
    updateAllList();
    return;
  }
  const cat = S.cats.find((c) => c.id === S.page);
  const body = cat ? pageCategory(cat) :
    S.page === "all" ? pageAll() :
    S.page === "backup" ? pageBackup() :
    S.page === "about" ? pageAbout() :
    pageHome();
  const scroll = $("#content").scrollTop;
  $("#page").innerHTML = banners() + body;
  if (soft) $("#content").scrollTop = scroll;
  if (S.page === "all") updateAllList();
}

function renderNav() {
  const items = [
    ["home", "Accueil", "i-home"],
    ["§", "Services expliqués"]
  ];
  for (const c of S.cats) items.push([c.id, c.short || c.name, c.icon]);
  items.push(["§", "Outils"], ["all", "Tous les services", "i-list"], ["backup", "Sauvegarde", "i-shield"], ["about", "À propos", "i-info"]);
  $("#nav").innerHTML = items.map(([id, name, ic]) => {
    if (id === "§") return `<div class="nav-section">${esc(name)}</div>`;
    let count = "";
    const cat = S.cats.find((c) => c.id === id);
    if (cat && S.ready) {
      const n = present(S.entries.filter((e) => e.category === id)).filter((e) => isDisabled(svcOf(e))).length;
      if (n) count = `<span class="count" title="${n} désactivé${plural(n)}">${n}</span>`;
    }
    if (id === "backup" && S.backup.entries.length) count = `<span class="count">${S.backup.entries.length}</span>`;
    return `<button class="nav-item${S.page === id ? " active" : ""}" data-page="${id}">${icon(ic)}<span class="label">${esc(name)}</span>${count}</button>`;
  }).join("");
}

/* services désactivés avec Services Manager, puis remis en marche par Windows ou par un autre logiciel */
function reactivated() {
  if (!S.ready) return [];
  return S.backup.entries.filter((b) => {
    const s = S.services[b.name.toLowerCase()];
    return s && !isDisabled(s);
  });
}

function reactivatedBanner() {
  const list = reactivated();
  if (!list.length || !["home", "backup"].includes(S.page)) return "";
  const n = list.length;
  const names = list.slice(0, 4).map((b) => b.display).join(", ") + (n > 4 ? "…" : "");
  return `<div class="banner warn">${icon("i-warning")}<div class="text"><b>${n} service${plural(n)} réactivé${plural(n)} sans vous</b>
    <span>${esc(nb(`Vous ${n > 1 ? "les" : "l'"}aviez désactivé${plural(n)} ici ; une mise à jour de Windows ou un autre logiciel ${n > 1 ? "les a" : "l'a"} remis en service : ${names}.`))}</span></div>
    <div class="actions"><button class="btn small primary" data-action="redisable" ${S.admin ? "" : "disabled"}>Désactiver de nouveau</button></div></div>`;
}

function banners() {
  if (S.admin) return reactivatedBanner();
  return reactivatedBanner() + `<div class="banner danger">${icon("i-lock")}<div class="text"><b>Mode limité</b><span>Sans droits administrateur, vous pouvez consulter les services mais pas les modifier.</span></div>
    <div class="actions"><button class="btn small primary" data-action="elevate">Relancer en administrateur</button></div></div>`;
}

function stateHtml(s) {
  if (!s) return `<span class="state">Absent de ce PC</span>`;
  const labels = { running: "En cours", stopped: "Arrêté", starting: "Démarrage…", stopping: "Arrêt…",
    paused: "En pause" };
  return `<span class="state ${esc(s.state)}"><i></i>${labels[s.state] || "Inconnu"}</span>`;
}

/* ---------------------------------------------------------------- accueil */
function pageHome() {
  const here = present(S.entries);
  const off = here.filter((e) => isDisabled(svcOf(e))).length;
  const total = S.list.length;
  const running = S.list.filter((s) => s.state === "running").length;
  const saved = S.backup.entries.length;
  const stats = S.ready ?
    `<div class="stats"><span><b>${here.length}</b>services expliqués présents sur ce PC</span><span><b>${off}</b>désactivé${plural(off)}</span>
       <span><b>${saved}</b>modifié${plural(saved)} par Services Manager</span></div>` :
    `<div class="stats"><span>Lecture des services…</span></div>`;
  const cats = S.cats.map((c) => {
    const list = present(S.entries.filter((e) => e.category === c.id));
    const n = list.filter((e) => isDisabled(svcOf(e))).length;
    const side = !S.ready ? "" : n ? `${n} désactivé${plural(n)} sur ${list.length}` :
      `${list.length} service${plural(list.length)}`;
    return `<div class="row clickable" data-go="${c.id}"><div class="row-icon">${icon(c.icon)}</div>
      <div class="row-main"><div class="row-title">${esc(c.name)}</div><div class="row-desc">${esc(nb(c.subtitle))}</div></div>
      <div class="row-side"><span class="size">${side}</span>${icon("i-chevron", "go")}</div></div>`;
  }).join("");
  const tiles = [
    ["all", "i-list", "Tous les services", S.ready ? `${running} en cours sur ${total}` : "Lecture…", "Rechercher"],
    ["backup", "i-shield", "Sauvegarde", saved ? `${saved} modification${plural(saved)} à rétablir si besoin` :
      "Aucune modification", "Voir"
    ],
    ["console", "i-gear", "Console Windows", "La console Services de Windows", "Ouvrir"],
  ];
  return `<div class="page-head"><h1>Bienvenue</h1><p>Chaque service est expliqué : à quoi il sert, ce que vous perdez si vous le désactivez, et dans quel cas c'est sans regret.</p></div>
    <section class="hero"><div class="hero-mark"><img src="logo.png" alt=""></div>
      <div><h2>Désactivez seulement ce dont vous n'avez pas besoin</h2>${stats}
      <p>Pas de profil tout fait : vous décidez service par service. Le réglage d'origine est sauvegardé avant chaque modification et se rétablit en un clic.</p></div>
    </section>
    <div class="tiles">${tiles.map(([page, ic, title, value, cta]) => `<button class="tile" ${page === "console" ? `data-action="console"` : `data-go="${page}"`}>
      <span class="tile-icon">${icon(ic)}</span><span class="tile-title">${title}</span><span class="tile-value">${esc(value)}</span>
      <span class="tile-go">${cta}${icon(page === "console" ? "i-ext" : "i-chevron")}</span></button>`).join("")}</div>
    <div class="section-title">Services expliqués</div><div class="group">${cats}</div>`;
}

/* ---------------------------------------------------------------- catégories */
function pageCategory(cat) {
  const all = S.entries.filter((e) => e.category === cat.id);
  const list = S.ready ? present(all) : all;
  const missing = all.length - list.length;
  let html = `<div class="page-head"><h1>${esc(cat.name)}</h1><p>${esc(nb(cat.subtitle))}</p></div>
    <div class="legend"><span><span class="tag safe">Sans risque</span>aucun effet si vous n'utilisez pas la fonction</span>
      <span><span class="tag careful">À vérifier</span>lisez ce que vous perdez avant de désactiver</span></div>`;
  html +=
    `<div class="group">${list.map(rowEntry).join("") || `<div class="empty">Aucun de ces services n'existe sur ce PC.</div>`}</div>`;
  if (S.ready && missing) html +=
    `<p class="hint">${missing} service${plural(missing)} de cette catégorie n'existe${missing > 1 ? "nt" : ""} pas sur ce PC.</p>`;
  html +=
    `<p class="hint">Interrupteur activé : le service fonctionne normalement. Désactivé : il ne démarre plus, même au démarrage de Windows. Le réglage d'origine est sauvegardé et se rétablit en réactivant l'interrupteur.</p>`;
  return html;
}

function rowEntry(e) {
  const s = svcOf(e);
  const key = e.name.toLowerCase();
  const on = s ? !isDisabled(s) : false;
  const busy = S.busy.has(key);
  const lock = !S.admin;
  const meta = [stateHtml(s), s ?
    `<span${isDisabled(s) ? ` class="off"` : ""}>Démarrage : ${esc(s.startLabel)}</span>` : ""
  ];
  if (s && s.saved) meta.push(`<span class="tag saved">${icon("i-undo")}Modifié par Services Manager</span>`);
  if (S.notes[key]) meta.push(`<span class="partial">${icon("i-info")}${esc(nb(S.notes[key]))}</span>`);
  if (S.errors[key]) meta.push(`<span class="error">${icon("i-warning")}${esc(nb(S.errors[key]))}</span>`);
  meta.push(
    `<button class="linkish" data-details="${esc(key)}">${S.openDetails.has(key) ? "Masquer les détails" : "Détails"}</button>`
    );
  const saved = S.backup.entries.find((b) => b.name.toLowerCase() === key);
  const details = S.openDetails.has(key) && s ? `<div class="details"><dl class="facts">
      <dt>Nom Windows</dt><dd><code>${esc(s.name)}</code> · ${esc(s.display)}</dd>
      ${s.description ? `<dt>Description</dt><dd>${esc(s.description)}</dd>` : ""}
      <dt>Par défaut</dt><dd>${esc(S_START(e.default, e.defaultDelayed))} (réglage de Windows)</dd>
      ${saved ? `<dt>Réglage d'origine</dt><dd>${esc(saved.label)}${saved.running ? ", en cours d'exécution" : ""}</dd>` : ""}
    </dl></div>` : "";
  return `<div class="item"><div class="row"><div class="row-main">
      <div class="row-title">${esc(nb(e.title))}<span class="tag ${e.level}">${e.level === "safe" ? "Sans risque" : "À vérifier"}</span></div>
      <div class="row-desc">${esc(nb(e.what))}</div>
      <div class="lines"><span><b>Si vous le désactivez :</b> ${esc(nb(e.off))}</span><span><b>Désactivez-le si</b> ${esc(nb(e.when))}</span></div>
      <div class="row-meta">${meta.join("")}</div></div>
    <div class="row-side">${lock ? `<span class="lock" title="Droits administrateur requis">${icon("i-lock")}</span>` : ""}
      <button class="switch${on ? " on" : ""}${busy ? " busy" : ""}" role="switch" aria-checked="${on}" aria-label="${esc(e.title)}"
        data-entry="${esc(key)}" ${lock || !s || !S.ready ? "disabled" : ""} title="${lock ? "Droits administrateur requis" : on ? "Désactiver" : "Réactiver"}"><i></i></button></div></div>
    ${details}</div>`;
}

function S_START(start, delayed) {
  const labels = { 2: "Automatique", 3: "Manuel", 4: "Désactivé" };
  return (labels[start] || String(start)) + (start === 2 && delayed ? " (différé)" : "");
}

/* ---------------------------------------------------------------- tous les services */
function pageAll() {
  return `<div class="page-head"><h1>Tous les services</h1><p>La liste complète des services de ce PC. Démarrez ou arrêtez un service sans changer son type de démarrage.</p></div>
    <div class="toolbar"><label class="search">${icon("i-search")}<input id="q" type="search" placeholder="Rechercher un service (nom, description)…" value="${esc(S.query)}" spellcheck="false" autocomplete="off"></label>
      <div class="chips" id="chips"></div></div>
    <p class="count-line" id="countLine"></p><div class="group svc-list" id="svcList"></div><div id="moreWrap"></div>
    <p class="hint">Les services indispensables à Windows sont verrouillés. Pour désactiver un service, passez par les pages « Services expliqués » : le réglage d'origine y est sauvegardé.</p>`;
}

function filtered() {
  const q = S.query.trim().toLowerCase();
  const words = q ? q.split(/\s+/) : [];
  const test = { all: () => true, running: (s) => s.state === "running", stopped: (s) => s.state !== "running" && !
      isDisabled(s), disabled: isDisabled };
  const base = S.list.filter((s) => !words.length || words.every((w) =>
    (s.display + " " + s.name + " " + s.description).toLowerCase().includes(w)));
  return { base, list: base.filter(test[S.filter] || test.all) };
}

function updateAllList() {
  const { base, list } = filtered();
  const counts = {
    all: base.length,
    running: base.filter((s) => s.state === "running").length,
    stopped: base.filter((s) => s.state !== "running" && !isDisabled(s)).length,
    disabled: base.filter(isDisabled).length,
  };
  $("#chips").innerHTML = [
    ["all", "Tous"],
    ["running", "En cours"],
    ["stopped", "Arrêtés"],
    ["disabled", "Désactivés"]
  ].map(([id, label]) =>
    `<button class="chip${S.filter === id ? " on" : ""}" data-filter="${id}">${label}<small>${S.ready ? counts[id] : ""}</small></button>`
    ).join("");
  $("#countLine").textContent = !S.ready ? "Lecture des services…" :
    `${list.length} service${plural(list.length)}${S.query ? ` pour « ${S.query.trim()} »` : ""}`;
  const shown = list.slice(0, S.shown);
  $("#svcList").innerHTML = shown.map(rowService).join("") ||
    `<div class="empty">${S.ready ? "Aucun service ne correspond." : `<span class="spin"></span>`}</div>`;
  $("#moreWrap").innerHTML = list.length > shown.length ?
    `<button class="btn secondary small more" data-action="more">Afficher ${Math.min(PAGE_SIZE, list.length - shown.length)} de plus (${list.length - shown.length} restants)</button>` :
    "";
}

function rowService(s) {
  const key = s.name.toLowerCase();
  const open = S.openSvc === key;
  const busy = S.busy.has(key);
  let panel = "";
  if (open) {
    const entry = S.byName[key];
    const blocked = s.protected ? "Indispensable à Windows : Services Manager n'y touche pas." :
      !S.admin ? "Droits administrateur requis." : s.user ? "Service lancé pour chaque session : géré par Windows." :
      "";
    const running = s.state === "running";
    const actions = blocked ? `<span class="note">${icon("i-lock")}${esc(blocked)}</span>` :
      `${running ? `<button class="btn secondary small" data-control="stop" data-name="${esc(s.name)}" ${busy || !s.canStop ? "disabled" : ""}>${icon("i-stop")}Arrêter</button>
          <button class="btn secondary small" data-control="restart" data-name="${esc(s.name)}" ${busy || !s.canStop ? "disabled" : ""}>${icon("i-restart")}Redémarrer</button>`
        : `<button class="btn secondary small" data-control="start" data-name="${esc(s.name)}" ${busy || isDisabled(s) ? "disabled" : ""}>${icon("i-play")}Démarrer</button>`}
         ${running && !s.canStop ? `<span class="note">${icon("i-info")}Ce service refuse d'être arrêté.</span>` : ""}
         ${isDisabled(s) ? `<span class="note">${icon("i-info")}Désactivé : réactivez-le avant de le démarrer.</span>` : ""}`;
    panel = `<div class="panel">${s.description ? `<div class="desc">${esc(s.description)}</div>` : ""}
      <dl class="facts"><dt>Nom Windows</dt><dd><code>${esc(s.name)}</code></dd>
        <dt>Démarrage</dt><dd>${esc(s.startLabel)}</dd>
        ${s.account ? `<dt>Compte</dt><dd>${esc(s.account)}</dd>` : ""}
        ${s.dependencies.length ? `<dt>Dépend de</dt><dd>${esc(s.dependencies.join(", "))}</dd>` : ""}
        ${s.path ? `<dt>Programme</dt><dd><code>${esc(s.path)}</code></dd>` : ""}</dl>
      <div class="actions">${actions}
        ${entry ? `<button class="btn ghost small" data-go="${entry.category}">${icon("i-info")}Voir l'explication</button>` : ""}</div>
      ${S.errors[key] ? `<div class="note" style="color:var(--red)">${esc(nb(S.errors[key]))}</div>` : ""}</div>`;
  }
  const tag = s.protected ? `<span class="tag lock">${icon("i-lock")}Indispensable</span>` : S.byName[key] ?
    `<span class="tag saved">Expliqué</span>` : "";
  return `<div class="svc${open ? " open" : ""}"><div class="row clickable" data-svc="${esc(key)}">
      <div class="row-main"><div class="row-title">${esc(s.display)}${tag}</div><div class="row-desc">${esc(s.name)}</div></div>
      <div class="row-side"><span class="start${isDisabled(s) ? " off" : ""}">${esc(s.startLabel)}</span>${busy ? `<span class="spin"></span>` : stateHtml(s)}${icon(open ? "i-chevron" : "i-chevron", "go")}</div></div>${panel}</div>`;
}

/* ---------------------------------------------------------------- sauvegarde */
function pageBackup() {
  const entries = S.backup.entries;
  const n = entries.length;
  let html =
    `<div class="page-head"><h1>Sauvegarde</h1><p>Avant de modifier un service, Services Manager enregistre son type de démarrage d'origine. Rétablissez-le à tout moment.</p></div>
    <div class="status-card"><div class="big-icon">${icon("i-shield")}</div>
      <div class="text"><b>${n ? `${n} service${plural(n)} modifié${plural(n)}` : "Aucune modification en cours"}</b>
        <span>${n ? "Chaque réglage d'origine est conservé jusqu'à son rétablissement." : "Les services que vous désactiverez apparaîtront ici."}</span></div>
      <div class="actions"><button class="btn secondary small" data-action="script" ${n ? "" : "disabled"}>${icon("i-download")}Script de rétablissement</button>
        <button class="btn ghost small" data-action="export">${icon("i-download")}Exporter l'état (.json)</button></div></div>
    <div class="section-title">Réinstallation ou autre PC</div><div class="group"><div class="row"><div class="row-main">
      <div class="row-title">Reprendre un état exporté</div>
      <div class="row-desc">Après une réinstallation de Windows, ou sur un autre PC, importez le fichier « Exporter l'état » : les services expliqués qu'il désactivait le sont de nouveau, avec leur réglage d'origine sauvegardé.</div></div>
      <div class="row-side"><button class="btn small secondary" data-action="import" ${S.admin ? "" : "disabled"}>${icon("i-upload")}Importer</button></div></div></div>`;
  if (n) {
    html += `<div class="section-title">Services modifiés</div><div class="group">${entries.map((b) => {
      const s = S.services[b.name.toLowerCase()];
      const busy = S.busy.has(b.name.toLowerCase());
      return `<div class="row"><div class="row-main"><div class="row-title">${esc(b.display)}</div>
        <div class="row-desc">D'origine : ${esc(b.label)}${b.running ? ", en cours d'exécution" : ""} · aujourd'hui : ${s ? esc(s.startLabel) : "absent"}${s && !isDisabled(s) ? ` <span class="tag-warn">réactivé sans vous</span>` : ""}</div></div>
        <div class="row-side"><button class="btn secondary small" data-restore="${esc(b.name)}" ${busy || !S.admin ? "disabled" : ""}>${icon("i-undo")}Rétablir</button></div></div>`;
    }).join("")}</div>`;
    html +=
      `<div class="section-title">Tout rétablir</div><div class="group"><div class="row"><div class="row-main">
        <div class="row-title">Rétablir tous les réglages d'origine</div>
        <div class="row-desc">Remet chaque service modifié dans l'état où il était avant Services Manager.</div></div>
      <div class="row-side"><button class="btn danger" data-action="restore-all" ${S.admin ? "" : "disabled"}>${icon("i-undo")}Tout rétablir</button></div></div></div>`;
    html +=
      `<p class="hint">Le script de rétablissement (.cmd) fait la même chose sans Services Manager : clic droit, Exécuter en tant qu'administrateur.</p>`;
  }
  const log = S.history.slice().reverse().slice(0, 150);
  html += `<div class="section-title" style="display:flex;justify-content:space-between;align-items:center">Historique
      <button class="btn ghost small" data-action="logs">${icon("i-folder")}Fichiers journaux</button></div>
    <div class="group history">${log.length ? log.map((e) =>
      `<div class="row"><time>${esc(e.time)}</time><span class="${esc(e.level)}">${esc(e.text)}</span></div>`).join("")
      : `<div class="empty">Aucune action pour le moment.</div>`}</div>`;
  return html;
}

/* ---------------------------------------------------------------- à propos, mises à jour, soutien */
function updateBlock() {
  const u = S.update;
  const date = (iso) => iso ? new Date(iso + "T12:00:00").toLocaleDateString("fr-FR", { day: "numeric", month: "long",
    year: "numeric" }) : "";
  let title = "Mises à jour",
    text = "Services Manager ne se connecte à Internet que si vous le demandez : la recherche interroge GitHub, sans rien envoyer sur votre PC.",
    actions = `<button class="btn secondary" data-action="update-check">${icon("i-refresh")}Rechercher une mise à jour</button>`,
    tone = "";
  if (u && u.checking) {
    title = "Recherche en cours…";
    text = "Interrogation de GitHub.";
    actions = `<span class="spin"></span>`;
  } else if (u && !u.ok) {
    title = "Recherche impossible";
    text = u.error;
    tone = " failed";
    actions = `<button class="btn secondary" data-action="update-check">${icon("i-refresh")}Réessayer</button>`;
  } else if (u && u.newer) {
    title = `La version ${u.latest} est disponible`;
    text = `Publiée le ${date(u.date)}. Vous utilisez la version ${S.app.version}. Téléchargez-la sur helloptimizer.fr : votre sauvegarde est conservée.`;
    tone = " newer";
    actions = `<button class="btn primary" data-action="update-get">${icon("i-download")}Télécharger</button>
      ${u.release ? `<button class="btn ghost" data-action="update-notes">Nouveautés${icon("i-ext")}</button>` : ""}`;
  } else if (u && u.ok) {
    title = "Vous avez la dernière version";
    text = u.latest === S.app.version && u.date ? `Services Manager ${S.app.version}, publiée le ${date(u.date)}.` :
      `Services Manager ${S.app.version}. Dernière version publiée sur GitHub : ${u.latest}.`;
    actions = `<button class="btn ghost" data-action="update-check">${icon("i-refresh")}Vérifier à nouveau</button>`;
  }
  return `<div class="update-row${tone}"><div><b>${esc(title)}</b><span>${esc(nb(text))}</span></div><div class="actions">${actions}</div></div>`;
}

function pageAbout() {
  const a = S.app;
  const links = [
    ["Page de Services Manager", "Téléchargement, empreintes SHA-256 et historique des versions.", a.download],
    ["Code source et versions publiées", "Sur GitHub, sous licence MIT : relisez les 44 services expliqués.", `https://github.com/${a.repo}/`],
    ["Quels services désactiver ?", "Le guide de helloptimizer.fr, service par service.", "https://helloptimizer.fr/articles-list/services-windows-11-a-desactiver"],
    ["Assistance", "Une question, un souci après une désactivation : écrivez-nous depuis le site.", "https://helloptimizer.fr/support"],
  ];
  return `<div class="page-head"><h1>À propos</h1><p>Les services de Windows expliqués, désactivés seulement si vous le décidez, toujours rétablissables.</p></div>
    <section class="about-card">
      <div class="about-id"><img src="logo.png" alt=""><div><h2>Services Manager</h2><span>par Hell Optimizer</span></div></div>
      <dl class="about-facts">
        <div><dt>Version</dt><dd>${esc(a.version)}</dd></div>
        <div><dt>Système</dt><dd>${esc(S.windows)}</dd></div>
        <div><dt>Licence</dt><dd>MIT, code ouvert</dd></div>
        <div><dt>Prix</dt><dd>Gratuit, sans publicité</dd></div>
      </dl>
      ${updateBlock()}
    </section>
    <div class="section-title">Soutenir</div>
    <section class="support-card"><div class="support-mark">${icon("i-heart")}</div>
      <div class="support-text"><h2>Services Manager est gratuit et le restera</h2>
        <p>${esc(nb("Pas de publicité, pas de version payante, aucune donnée collectée. Services Manager est développé par une seule personne, comme les guides de helloptimizer.fr. S'il vous a été utile, un don, même petit, aide à continuer."))}</p>
        <div class="actions"><button class="btn primary" data-action="support">${icon("i-heart")}Faire un don</button>
          <span class="support-ways">PayPal, carte bancaire ou soutien mensuel, sur helloptimizer.fr</span></div></div>
    </section>
    <div class="section-title">Liens</div>
    <div class="group">${links.map(([title, desc, url]) => `<button class="row clickable" data-action="link" data-url="${esc(url)}">
      <div class="row-main"><div class="row-title">${esc(title)}</div><div class="row-desc">${esc(nb(desc))}</div></div>
      <div class="row-side">${icon("i-ext", "go")}</div></button>`).join("")}</div>`;
}

/* ================================================================ actions */
function onInput(ev) {
  if (ev.target.id !== "q") return;
  S.query = ev.target.value;
  S.shown = PAGE_SIZE;
  S.openSvc = null;
  updateAllList();
}

function onPageClick(ev) {
  const el = ev.target.closest(
    "[data-entry],[data-svc],[data-control],[data-restore],[data-filter],[data-go],[data-details],[data-action]");
  if (!el || el.disabled) return;
  if (el.dataset.entry) return toggleEntry(el.dataset.entry);
  if (el.dataset.control) return control(el.dataset.name, el.dataset.control);
  if (el.dataset.svc) {
    S.openSvc = S.openSvc === el.dataset.svc ? null : el.dataset.svc;
    return updateAllList();
  }
  if (el.dataset.restore) return restoreOne(el.dataset.restore);
  if (el.dataset.filter) { S.filter = el.dataset.filter;
    S.shown = PAGE_SIZE; return updateAllList(); }
  if (el.dataset.go) return go(el.dataset.go);
  if (el.dataset.details) {
    const id = el.dataset.details;
    S.openDetails.has(id) ? S.openDetails.delete(id) : S.openDetails.add(id);
    return render(true);
  }
  const actions = {
    elevate,
    console: () => api().open_services_console(),
    logs: () => api().open_folder("logs"),
    more: () => { S.shown += PAGE_SIZE;
      updateAllList(); },
    script: exportScript,
    export: exportState,
    "restore-all": restoreAll,
    redisable: redisableServices,
    import: importState,
    "update-check": checkUpdate,
    "update-get": () => api().open_site(S.app.download),
    "update-notes": () => S.update && S.update.release && api().open_site(S.update.release),
    support: () => api().open_support(),
    link: () => api().open_site(el.dataset.url),
  };
  const action = actions[el.dataset.action];
  if (action) action();
}

async function toggleEntry(key) {
  const e = S.byName[key];
  const s = e && svcOf(e);
  if (!s || S.busy.has(key) || !S.admin) return;
  const enable = isDisabled(s);
  if (!enable && e.level === "careful") {
    const choice = await modal({
      icon: "i-warning",
      color: "var(--amber)",
      title: `Désactiver « ${e.title} » ?`,
      body: `<p><b style="color:var(--text)">Si vous le désactivez :</b> ${esc(nb(e.off))}</p><p style="margin-top:8px">Le réglage d'origine est sauvegardé : réactivez l'interrupteur pour revenir en arrière.</p>`,
      actions: [
        ["cancel", "Garder", "ghost"],
        ["ok", "Désactiver", "primary"]
      ]
    });
    if (choice !== "ok") return;
  }
  S.busy.add(key);
  delete S.errors[key];
  delete S.notes[key];
  render(true);
  api().set_enabled(e.name, enable);
}

async function control(name, action) {
  const key = name.toLowerCase();
  if (S.busy.has(key)) return;
  const s = S.services[key];
  if (action !== "start") {
    const verb = action === "stop" ? "Arrêter" : "Redémarrer";
    const choice = await modal({
      icon: action === "stop" ? "i-stop" : "i-restart",
      color: "var(--amber)",
      title: `${verb} « ${s ? s.display : name} » ?`,
      body: `<p>Les applications qui utilisent ce service peuvent cesser de fonctionner jusqu'à son redémarrage. Son type de démarrage ne change pas : il redémarrera avec Windows s'il est automatique.</p>`,
      actions: [
        ["cancel", "Annuler", "ghost"],
        ["ok", verb, "primary"]
      ]
    });
    if (choice !== "ok") return;
  }
  S.busy.add(key);
  delete S.errors[key];
  updateAllList();
  api().control(name, action);
}

function restoreOne(name) {
  S.busy.add(name.toLowerCase());
  render(true);
  api().restore(name);
}

async function restoreAll() {
  const n = S.backup.entries.length;
  const choice = await modal({
    icon: "i-undo",
    color: "var(--red)",
    title: "Tout rétablir ?",
    body: `<p>Les ${n} service${plural(n)} modifié${plural(n)} reviendr${n > 1 ? "ont" : "a"} à leur réglage d'origine.</p>`,
    actions: [
      ["cancel", "Annuler", "ghost"],
      ["ok", "Tout rétablir", "primary"]
    ]
  });
  if (choice === "ok") api().restore_all();
}

async function exportScript() {
  const res = await api().export_script();
  if (res.ok) toast(
    `Script enregistré (${res.count} service${plural(res.count)}). Exécutez-le en administrateur pour tout rétablir, même sans Services Manager.`
    );
  else if (!res.cancelled) toast(res.error, "error");
}

async function exportState() {
  const res = await api().export_state();
  if (res.ok) toast(`État de ${res.count} services exporté.`);
  else if (!res.cancelled) toast(res.error, "error");
}

async function redisableServices() {
  const list = reactivated();
  if (!list.length || !S.admin) return;
  const choice = await modal({
    icon: "i-shield",
    title: `Désactiver de nouveau ${list.length} service${plural(list.length)} ?`,
    body: `<p>Vous les aviez désactivés avec Services Manager :</p><ul>${list.map((b) => `<li>${esc(b.display)}</li>`).join("")}</ul>
      <p class="modal-note">Leur réglage d'origine reste sauvegardé : « Rétablir » le remet à tout moment.</p>`,
    actions: [["cancel", "Annuler", "ghost"], ["ok", "Désactiver", "primary"]]
  });
  if (choice === "ok") api().disable_many(list.map((b) => b.name), "reactivated");
}

async function importState() {
  const res = await api().import_state();
  if (!res.ok) {
    if (!res.cancelled) toast(res.error, "error");
    return;
  }
  const todo = res.todo.map((name) => S.byName[name.toLowerCase()]).filter(Boolean);
  const safe = todo.filter((e) => e.level !== "careful");
  const careful = todo.filter((e) => e.level === "careful");
  const notes = [];
  if (res.already) notes.push(`${res.already} déjà désactivé${plural(res.already)}`);
  if (res.absent) notes.push(`${res.absent} absent${plural(res.absent)} de ce PC`);
  const noteLine = notes.length ? `<p class="modal-note">Laissés de côté : ${esc(notes.join(" · "))}.</p>` : "";
  if (!todo.length) {
    await modal({ icon: "i-check", title: "Rien à changer",
      body: `<p>Les services expliqués que « ${esc(res.file)} » désactivait le sont déjà sur ce PC.</p>${noteLine}`,
      actions: [["ok", "Fermer", "primary"]] });
    return;
  }
  const opt = careful.length ? `<label class="opt-check"><input type="checkbox" id="importCareful">
      <span>Désactiver aussi ${careful.length > 1 ? `les ${careful.length} services` : "le service"} à manier avec précaution :
      ${esc(careful.map((e) => e.title).join(", "))}. Relisez ce que vous perdez avant de cocher.</span></label>` : "";
  const choice = await modal({
    icon: "i-upload",
    title: safe.length ? `Désactiver ${safe.length} service${plural(safe.length)} ?` : "Services à manier avec précaution",
    body: `<p>D'après « ${esc(res.file)} » :</p>${safe.length ? `<ul>${safe.map((e) => `<li>${esc(e.title)}</li>`).join("")}</ul>` : ""}${opt}${noteLine}
      <p class="modal-note">Le réglage d'origine de chaque service est sauvegardé avant la modification.</p>`,
    actions: [["cancel", "Annuler", "ghost"], ["ok", "Désactiver", "primary"]]
  });
  if (choice !== "ok") return;
  const names = safe.concat($("#importCareful")?.checked ? careful : []).map((e) => e.name);
  if (names.length) api().disable_many(names, "import");
}

async function checkUpdate() {
  S.update = { checking: true };
  render();
  S.update = await api().check_update();
  render();
}

async function elevate() {
  const res = await api().relaunch_admin();
  if (!res.ok) toast(res.error, "error");
}

/* ================================================================ opérations longues, résultats */
function onJob(e) {
  const overlay = $("#overlay");
  if (e.state === "start" || e.state === "label") {
    S.working = true;
    overlay.classList.remove("hidden");
    $("#overlayLabel").textContent = e.label;
    $("#overlayDetail").textContent = e.detail || "";
    if (e.state === "start") { $("#overlayBar").style.width = "0";
      $("#overlayStep").textContent = ""; }
  } else if (e.state === "progress") {
    $("#overlayBar").style.width = Math.round((100 * e.value) / Math.max(1, e.total)) + "%";
    $("#overlayStep").textContent = e.text || "";
  } else if (e.state === "end") {
    S.working = false;
    overlay.classList.add("hidden");
  }
}

function onResult(e) {
  if (e.action === "disable_many") {
    if (e.ok) toast(`${e.ok} service${plural(e.ok)} désactivé${plural(e.ok)}.`);
    if (e.failed) toast(
      `${e.failed} service${plural(e.failed)} n'${e.failed > 1 ? "ont" : "a"} pas pu être désactivé${plural(e.failed)} : voir l'historique.`,
      "error");
    if (!e.ok && !e.failed) toast("Rien à changer : ces services étaient déjà désactivés.", "info");
  }
  if (e.action === "restore_all") {
    S.busy.clear();
    if (e.ok) toast(`${e.ok} service${plural(e.ok)} rétabli${plural(e.ok)}.`);
    if (e.failed) toast(
      `${e.failed} service${plural(e.failed)} n'${e.failed > 1 ? "ont" : "a"} pas pu être rétabli${plural(e.failed)} : voir l'historique.`,
      "error");
  }
  render(true);
}

/* ================================================================ fenêtres et notifications */
function modal({ icon: ic = "i-info", color, title, body, actions }) {
  return new Promise((resolve) => {
    const wrap = $("#modal");
    $("#modalIcon").innerHTML = icon(ic);
    $("#modalIcon").style.setProperty("--c", color || "var(--accent-text)");
    $("#modalTitle").textContent = nb(title);
    $("#modalBody").innerHTML = body;
    $("#modalActions").innerHTML = actions.map(([id, label, kind]) =>
      `<button class="btn ${kind}" data-id="${id}">${esc(label)}</button>`).join("");
    wrap.classList.remove("hidden");
    const close = (id) => {
      wrap.classList.add("hidden");
      document.removeEventListener("keydown", onKey);
      resolve(id);
    };
    const onKey = (ev) => {
      if (ev.key === "Escape") close("cancel");
      if (ev.key === "Enter") close(actions[actions.length - 1][0]);
    };
    document.addEventListener("keydown", onKey);
    $("#modalActions").querySelectorAll("button").forEach((b) => (b.onclick = () => close(b.dataset.id)));
    wrap.onclick = (ev) => { if (ev.target === wrap) close("cancel"); };
    $("#modalActions button:last-child").focus();
  });
}

function toast(text, kind = "ok") {
  const el = document.createElement("div");
  el.className = "toast";
  el.style.setProperty("--c", kind === "error" ? "var(--red)" : kind === "info" ? "var(--blue)" : "var(--green)");
  el.innerHTML = `${icon(kind === "error" ? "i-warning" : "i-check")}<div>${esc(nb(text))}</div>`;
  $("#toasts").appendChild(el);
  setTimeout(() => { el.classList.add("out");
    setTimeout(() => el.remove(), 320); }, kind === "error" ? 6500 : 4000);
}
