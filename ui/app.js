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
const PAGE_SIZE = 60;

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
  memory: 0,
  findings: {},
  suivi: { since: "", changes: [], history: [] },
  picked: { explain: null, all: null },
  details: {},
  cat: "all",
  view: "all",
  query: "",
  filter: "all",
  sort: "name",
  shown: PAGE_SIZE,
  map: null,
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
  S.windows = `${st.windows}, build ${st.build}`;
  S.findings = st.findings || {};
  S.suivi = st.suivi || S.suivi;
  document.title = `${st.app.name} ${st.app.version}`;
  const pill = $("#adminPill");
  if (!S.admin) {
    pill.classList.add("limited");
    pill.querySelector("span").textContent = "Mode limité";
    pill.title = "Relancer en administrateur";
    pill.onclick = elevate;
  }
  $("#btnSupport").onclick = () => api().open_support();
  $("#nav").addEventListener("click", (ev) => {
    const item = ev.target.closest("[data-page]");
    if (item) go(item.dataset.page);
  });
  $("#page").addEventListener("click", onPageClick);
  $("#page").addEventListener("input", onInput);
  $("#page").addEventListener("pointerover", showCell);
  $("#page").addEventListener("focusin", showCell);
  document.addEventListener("keydown", onShortcut);
  let resizing = 0;
  window.addEventListener("resize", () => {
    clearTimeout(resizing);
    resizing = setTimeout(() => { S.map = null; render(); }, 120);
  });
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
      S.memory = e.memory || 0;
      render();
      break;
    case "findings":
      S.findings = e.items;
      render();
      break;
    case "suivi": {
      const { kind, ...suivi } = e;
      S.suivi = suivi;
      render();
      break;
    }
    case "service": {
      const key = e.item.name.toLowerCase();
      S.services[key] = e.item;
      const index = S.list.findIndex((s) => s.name.toLowerCase() === key);
      if (index >= 0) S.list[index] = e.item;
      render();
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
      if (e.name && S.details[key]) loadDetails(e.name);
      render();
      break;
    }
    case "backup":
      S.backup = e;
      render();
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
      if (S.page === "backup") render();
      break;
    case "toast":
      toast(e.text, e.level === "error" ? "error" : "info");
      break;
  }
}

/* ================================================================ navigation et rendu */
const svcOf = (entry) => S.services[entry.name.toLowerCase()];
const isDisabled = (s) => s && s.start === DISABLED;
const isRunning = (s) => s && s.state === "running";
const present = (list) => list.filter((e) => svcOf(e));
const entryOf = (s) => s && S.byName[s.name.toLowerCase()];
const day = (iso) => iso ? new Date(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "long" }) : "";

/* explications : le matériel que ce service gère n'existe pas sur ce PC, et il n'est pas encore désactivé */
const useless = (e) => S.findings[e.name] && !S.findings[e.name].present && svcOf(e) && !isDisabled(svcOf(e));

function go(page) {
  S.page = page;
  $("#content").scrollTop = 0;
  render();
  if (S.ready) api().refresh();
}

/* l'écran est réécrit à chaque lecture des services : focus, saisie et défilement des panneaux sont conservés */
function render() {
  const el = document.activeElement;
  const typing = el && el.id === "q" ? [el.selectionStart, el.selectionEnd] : null;
  const attr = !typing && el && el !== document.body && [...el.attributes].find((a) => a.name.startsWith("data-") && a.value);
  const twins = attr ? `[${attr.name}="${CSS.escape(attr.value)}"]` : null;
  const index = twins ? [...document.querySelectorAll(twins)].indexOf(el) : -1;
  const panel = $(".sheet") ? $(".sheet").scrollTop : 0;
  const scroll = $("#content").scrollTop;
  draw();
  $("#content").scrollTop = scroll;
  if ($(".sheet")) $(".sheet").scrollTop = panel;
  if (typing) {
    $("#q")?.focus({ preventScroll: true });
    $("#q")?.setSelectionRange(...typing);
  } else if (index >= 0 && !el.isConnected) {
    document.querySelectorAll(twins)[index]?.focus({ preventScroll: true });
  }
}

function draw() {
  renderNav();
  const pages = { explain: pageExplain, all: pageAll, backup: pageBackup, about: pageAbout };
  $("#page").dataset.page = S.page;
  $("#page").innerHTML = banners() + (pages[S.page] || pageHome)();
  if (S.page === "home") drawMap();
}

function renderNav() {
  const n = S.backup.entries.length;
  const items = [
    ["home", "Accueil"],
    ["explain", "Services expliqués"],
    ["all", "Tous les services"],
    ["backup", "Sauvegarde", n || ""],
    ["about", "À propos"],
  ];
  $("#nav").innerHTML = items.map(([id, name, count]) => `<button class="tab" data-page="${id}"${S.page === id ? ` aria-current="page"` : ""}>
    ${esc(name)}${count ? `<small title="${n} service${plural(n)} modifié${plural(n)}">${count}</small>` : ""}</button>`).join("");
}

function onShortcut(ev) {
  if (!$("#modal").classList.contains("hidden")) return;
  if ((ev.ctrlKey || ev.metaKey) && ["f", "k"].includes(ev.key.toLowerCase())) {
    ev.preventDefault();
    if (S.page !== "all") go("all");
    $("#q").focus();
    $("#q").select();
  } else if (ev.key === "Escape" && ev.target.id === "q" && S.query) {
    setQuery("");
  } else if (["ArrowDown", "ArrowUp"].includes(ev.key) && ev.target.closest(".list")) {
    const rows = [...document.querySelectorAll(".list [data-pick]")];
    const next = rows[rows.indexOf(ev.target.closest(".line")?.querySelector("[data-pick]")) + (ev.key === "ArrowDown" ? 1 : -1)];
    if (next) {
      ev.preventDefault();
      next.focus();
      next.click();
    }
  }
}

/* ---------------------------------------------------------------- bandeaux */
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

/* ---------------------------------------------------------------- mise en forme commune */
const STATES = { running: "En cours", stopped: "Arrêté", starting: "Démarrage…", stopping: "Arrêt…", paused: "En pause" };

function stateHtml(s) {
  if (!s) return `<span class="state">Absent de ce PC</span>`;
  if (isDisabled(s) && !isRunning(s)) return `<span class="state disabled">Désactivé</span>`;
  return `<span class="state ${esc(s.state)}">${STATES[s.state] || "Inconnu"}</span>`;
}

function formatSize(bytes) {
  if (!bytes) return "";
  const mega = bytes / 1048576;
  if (mega >= 1000) return `${(mega / 1024).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} Go`;
  return `${mega.toLocaleString("fr-FR", { maximumFractionDigits: mega < 10 ? 1 : 0 })} Mo`;
}

const levelTag = (e) => `<span class="tag ${e.level}">${e.level === "safe" ? "Sans risque" : "À vérifier"}</span>`;

function toggle(on, name, data, { busy = false, disabled = false, title = "" } = {}) {
  return `<button class="switch${on ? " on" : ""}${busy ? " busy" : ""}" role="switch" aria-checked="${on}" aria-label="${esc(name)}"
    ${data} ${disabled ? "disabled" : ""} ${title ? `title="${esc(title)}"` : ""}><i></i></button>`;
}

function S_START(start, delayed) {
  const labels = { 2: "Automatique", 3: "Manuel", 4: "Désactivé" };
  return (labels[start] || String(start)) + (start === 2 && delayed ? " (différé)" : "");
}

/* ---------------------------------------------------------------- accueil : la carte de la mémoire */
/* un bloc par processus de service ; sa surface est la mémoire qu'il occupe, mesurée par Windows */
function cells(share) {
  const byPid = new Map();
  for (const s of S.list) {
    if (!s.memory || !s.pid) continue;
    const cell = byPid.get(s.pid) || { pid: s.pid, memory: s.memory, list: [] };
    cell.list.push(s);
    byPid.set(s.pid, cell);
  }
  const all = [...byPid.values()].map((c) => {
    const entries = c.list.map(entryOf);
    // un processus partagé n'est à vous que si tous ses services sont expliqués
    const yours = entries.every(Boolean) ? (entries.every((e) => e.level === "safe") ? "safe" : "careful") : "";
    return { ...c, kind: yours || (c.list.some((s) => s.protected) ? "locked" : "other"),
      name: c.list.map((s) => (entryOf(s) || {}).title || s.display).join(", ") };
  }).sort((a, b) => b.memory - a.memory);
  const total = all.reduce((sum, c) => sum + c.memory, 0);
  const big = all.filter((c) => c.memory >= total * share);
  const small = all.filter((c) => c.memory < total * share);
  if (small.length > 1) {
    big.push({ pid: "rest", kind: "rest", memory: small.reduce((sum, c) => sum + c.memory, 0), list: small.flatMap((c) => c.list),
      name: `${small.reduce((sum, c) => sum + c.list.length, 0)} petits services` });
  } else big.push(...small);
  return big;
}

/* répartition en rectangles proches du carré (algorithme « squarified treemap » de Bruls, Huizing et van Wijk) */
function layout(items, width, height) {
  const total = items.reduce((sum, i) => sum + i.memory, 0);
  const areas = items.map((i) => ({ ...i, area: (i.memory / total) * width * height }));
  const out = [];
  let x = 0, y = 0, w = width, h = height, row = [];
  const worst = (r, side) => {
    const sum = r.reduce((s, i) => s + i.area, 0);
    return Math.max(...r.map((i) => Math.max((side * side * i.area) / (sum * sum), (sum * sum) / (side * side * i.area))));
  };
  const place = (r) => {
    const sum = r.reduce((s, i) => s + i.area, 0);
    if (w >= h) {
      const cw = sum / h;
      let cy = y;
      for (const i of r) { out.push({ ...i, x, y: cy, w: cw, h: i.area / cw }); cy += i.area / cw; }
      x += cw; w -= cw;
    } else {
      const ch = sum / w;
      let cx = x;
      for (const i of r) { out.push({ ...i, x: cx, y, w: i.area / ch, h: ch }); cx += i.area / ch; }
      y += ch; h -= ch;
    }
  };
  for (const item of areas) {
    const side = Math.min(w, h);
    if (row.length && worst([...row, item], side) > worst(row, side)) {
      place(row);
      row = [];
    }
    row.push(item);
  }
  if (row.length) place(row);
  return out;
}

const TOO_SMALL = (c) => c.w <= 54 || c.h <= 24;

/* les blocs trop petits pour porter un nom rejoignent les « petits services » */
function fit(width, height) {
  let share = 0.006;
  let blocks = layout(cells(share), width, height);
  while (share < 0.03 && blocks.some((c) => c.kind !== "rest" && TOO_SMALL(c))) {
    share += 0.001;
    blocks = layout(cells(share), width, height);
  }
  return { share, cells: blocks };
}

function drawMap() {
  const box = $("#map");
  if (!box) return;
  const items = cells(S.map ? S.map.share : 0.006);
  if (!items.length) return;
  // tant que les mêmes processus tournent, les blocs restent à leur place : seuls les chiffres changent
  const keyOf = (list) => list.map((c) => c.pid).sort().join(",") + `/${box.clientWidth}x${box.clientHeight}`;
  if (!S.map || S.map.key !== keyOf(items)) {
    const fresh = !S.map;
    S.map = { ...fit(box.clientWidth, box.clientHeight), fresh };
    S.map.key = keyOf(S.map.cells);
  } else {
    const now = new Map(items.map((c) => [c.pid, c]));
    S.map.cells = S.map.cells.map((c) => ({ ...c, ...now.get(c.pid) }));
    S.map.fresh = false;
  }
  box.classList.toggle("fresh", S.map.fresh);
  box.innerHTML = S.map.cells.map((c, i) => {
    const size = c.w > 92 && c.h > 62 ? "" : TOO_SMALL(c) ? " mute" : c.h > 44 ? " tight" : " tight short";
    const lines = Math.max(1, Math.min(4, Math.floor((c.h - 46) / 17)));  // le nom s'arrête avant le chiffre
    return `<button class="cell ${c.kind}${size}" data-cell="${c.pid}" style="left:${c.x.toFixed(1)}px;top:${c.y.toFixed(1)}px;width:${c.w.toFixed(1)}px;height:${c.h.toFixed(1)}px;--i:${i};--lines:${lines}"
      aria-label="${esc(nb(c.name))} ${formatSize(c.memory)}"><b>${esc(nb(c.name))}</b> <span>${formatSize(c.memory)}</span></button>`;
  }).join("");
}

const MAP_KEY = `<span class="key safe">Sans risque à désactiver</span><span class="key careful">À vérifier avant</span>
  <span class="key other">Autres services</span><span class="key locked">Indispensables à Windows</span>`;

function cellText(c) {
  const what = { safe: "Sans risque à désactiver si vous n'utilisez pas la fonction.", careful: "À vérifier avant de désactiver.",
    other: "Installé par Windows ou par un logiciel.", locked: "Indispensable à Windows.", rest: "Trop petits pour être montrés un par un ; cliquez pour voir la liste." }[c.kind];
  const shared = c.list.length > 1 && c.kind !== "rest" ? `${c.list.length} services dans le même processus. ` : "";
  return `<b>${esc(nb(c.name))}</b><span>${formatSize(c.memory)}</span><span>${esc(nb(shared + what))}</span>`;
}

function showCell(ev) {
  const box = $("#mapText");
  if (!box) return;
  const el = ev.target.closest("[data-cell]");
  const c = el && S.map && S.map.cells.find((x) => String(x.pid) === el.dataset.cell);
  if (box.dataset.pid === (c ? String(c.pid) : "")) return;
  box.dataset.pid = c ? String(c.pid) : "";
  box.innerHTML = c ? cellText(c) : MAP_KEY;
}

function openCell(pid) {
  const c = S.map && S.map.cells.find((x) => String(x.pid) === pid);
  if (!c) return;
  if (c.kind === "rest") {
    S.sort = "memory";
    S.filter = "running";
    setQuery("");
    return go("all");
  }
  const s = c.list.find(entryOf) || c.list[0];
  entryOf(s) ? pickEntry(s.name) : pickService(s.name);
}

function pageHome() {
  const running = S.list.filter(isRunning).length;
  const head = `<div class="page-head big"><h1>${S.ready ? `${running} services tournent en arrière-plan` : "Lecture des services…"}</h1>
    <p>${S.ready && S.memory ? esc(nb(`Ils occupent ${formatSize(S.memory)} de mémoire en ce moment. La surface de chaque bloc est la mémoire qu'il utilise ; en ambre, ceux que vous pouvez désactiver.`)) :
      esc(nb("Chaque service est expliqué : à quoi il sert, ce que vous perdez si vous le désactivez, et dans quel cas c'est sans regret."))}</p></div>`;
  const map = S.ready && !S.memory ? "" : `<div class="map" id="map"></div><p class="map-text" id="mapText">${MAP_KEY}</p>`;
  return head + map + (S.ready ? watchList() : "");
}

/* ce qui mérite un coup d'œil sur ce PC, du plus personnel au plus général */
function watchList() {
  const here = present(S.entries);
  const off = here.filter((e) => isDisabled(svcOf(e))).length;
  const idle = here.filter(useless);
  const changes = S.suivi.changes;
  const saved = S.backup.entries.length;
  const rows = [];
  if (idle.length) rows.push(["idle", `${idle.length} service${plural(idle.length)} sans rien à gérer sur ce PC`,
    `${list3(idle.map((e) => e.title))} : le matériel correspondant n'a pas été trouvé.`, "Voir lesquels"]);
  if (changes.length) rows.push(["changes", `${changes.length} changement${plural(changes.length)} depuis le ${day(S.suivi.since)}`,
    changesText(changes), "Voir le détail"]);
  rows.push(["explain", `${here.length} services expliqués, ${off} désactivé${plural(off)}`,
    "Pas de profil tout fait : vous décidez service par service.", "Parcourir"]);
  rows.push(["backup", saved ? `${saved} réglage${plural(saved)} d'origine sauvegardé${plural(saved)}` : "Aucune modification pour le moment",
    "Le réglage d'origine est enregistré avant chaque modification et se rétablit en un clic.", "Sauvegarde"]);
  return `<h2 class="section-title">Sur ce PC</h2><div class="group">${rows.map(([id, title, text, cta]) => `<button class="row clickable" data-action="open-${id}">
      <div class="row-main"><div class="row-title">${esc(nb(title))}</div><div class="row-desc">${esc(nb(text))}</div></div>
      <span class="row-cta">${cta}</span></button>`).join("")}</div>`;
}

const list3 = (names) => names.slice(0, 3).join(", ") + (names.length > 3 ? ` et ${names.length - 3} autre${plural(names.length - 3)}` : "");

function changesText(changes) {
  const of = (kind) => changes.filter((c) => c.kind === kind).map((c) => c.display);
  return [["added", "Ajouté"], ["removed", "Supprimé"], ["start", "Démarrage modifié"]].filter(([k]) => of(k).length)
    .map(([k, label]) => `${label}${k === "start" ? "" : plural(of(k).length)} : ${list3(of(k))}.`).join(" ");
}

/* ---------------------------------------------------------------- services expliqués : liste et fiche */
const VIEWS = [
  ["all", "Tous", () => true],
  ["useless", "Sans matériel ici", useless],
  ["safe", "Sans risque", (e) => e.level === "safe"],
  ["on", "Encore actifs", (e) => !isDisabled(svcOf(e))],
  ["off", "Désactivés", (e) => isDisabled(svcOf(e))],
];

function explainList() {
  const base = S.ready ? present(S.entries) : S.entries;
  const view = VIEWS.find((v) => v[0] === S.view)[2];
  return base.filter((e) => (S.cat === "all" || e.category === S.cat) && (!S.ready || view(e)));
}

function pageExplain() {
  const list = explainList();
  if (!list.some((e) => e.name === S.picked.explain)) S.picked.explain = list.length ? list[0].name : null;
  const base = S.ready ? present(S.entries) : S.entries;
  const inCat = (id) => base.filter((e) => id === "all" || e.category === id);
  const cats = [{ id: "all", short: "Tous" }, ...S.cats];
  const groups = S.cats.filter((c) => list.some((e) => e.category === c.id));
  const missing = S.ready ? S.entries.length - base.length : 0;
  return `<div class="page-head"><h1>Services expliqués</h1><p>Choisissez un service : sa fiche dit à quoi il sert, ce que vous perdez, et ce que ce PC possède.</p></div>
    <div class="filters" role="group" aria-label="Catégorie">${cats.map((c) => `<button class="filter" data-cat="${c.id}" aria-pressed="${S.cat === c.id}">${esc(c.short || c.name)}<small>${inCat(c.id).length}</small></button>`).join("")}</div>
    <div class="filters second" role="group" aria-label="Afficher">${VIEWS.map(([id, label, test]) => `<button class="filter" data-view="${id}" aria-pressed="${S.view === id}">${esc(label)}<small>${S.ready ? inCat(S.cat).filter(test).length : ""}</small></button>`).join("")}</div>
    <div class="split"><div class="list">${groups.map((c) => `${S.cat === "all" ? `<h2 class="list-title">${esc(c.name)}</h2>` : ""}
      ${list.filter((e) => e.category === c.id).map(lineEntry).join("")}`).join("") || `<div class="empty">Aucun service dans ce cas.</div>`}
      ${missing ? `<p class="hint">${missing} service${plural(missing)} expliqué${plural(missing)} n'existe${missing > 1 ? "nt" : ""} pas sur ce PC.</p>` : ""}</div>
      ${S.picked.explain ? sheetEntry(S.entries.find((e) => e.name === S.picked.explain)) : ""}</div>`;
}

function entryToggle(e) {
  const s = svcOf(e);
  const on = s ? !isDisabled(s) : false;
  return toggle(on, e.title, `data-entry="${esc(e.name.toLowerCase())}"`, { busy: S.busy.has(e.name.toLowerCase()), disabled: !S.admin || !s || !S.ready,
    title: !S.admin ? "Droits administrateur requis" : on ? "Désactiver" : "Réactiver" });
}

function lineEntry(e) {
  const s = svcOf(e);
  const on = S.picked.explain === e.name;
  return `<div class="line${on ? " picked" : ""}"><button data-pick="${esc(e.name)}" ${on ? `aria-current="true"` : ""}>
      <b>${esc(nb(e.title))}</b><span>${stateHtml(s)}${s && s.memory ? `<span>${formatSize(s.memory)}</span>` : ""}${useless(e) ? `<span class="none">Rien à gérer ici</span>` : ""}</span></button>
    ${entryToggle(e)}</div>`;
}

function memoryText(s) {
  if (!s || !s.memory) return "";
  const others = s.shared.map((n) => (S.services[n.toLowerCase()] || {}).display || n);
  return formatSize(s.memory) + (others.length ? `, partagés avec ${list3(others)}` : "");
}

/* relues à chaque ouverture de fiche et après chaque action : un service dépendant a pu démarrer entre-temps */
function loadDetails(name) {
  return api().details(name).then((res) => {
    S.details[name.toLowerCase()] = res.ok ? res : { dependents: [], needs: [] };
    render();
  });
}

function depends(name) {
  const d = S.details[name.toLowerCase()];
  if (!d) {
    S.details[name.toLowerCase()] = { dependents: [], needs: [], loading: true };
    loadDetails(name);
    return "";
  }
  if (d.loading) return "";
  const line = (list) => list.slice(0, 12).map((x) => `<li>${esc(x.display)}${x.running ? " <em>en cours</em>" : ""}</li>`).join("") +
    (list.length > 12 ? `<li>et ${list.length - 12} autre${plural(list.length - 12)}</li>` : "");
  return (d.dependents.length ? `<h3>Services qui en ont besoin</h3><ul class="deps${d.dependents.length > 5 ? " many" : ""}">${line(d.dependents)}</ul>` : `<h3>Services qui en ont besoin</h3><p>Aucun.</p>`) +
    (d.needs.length ? `<h3>Il a besoin de</h3><ul class="deps${d.needs.length > 5 ? " many" : ""}">${line(d.needs)}</ul>` : "");
}

function facts(rows) {
  return `<dl class="facts">${rows.filter((r) => r[1]).map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("")}</dl>`;
}

function sheetEntry(e) {
  const s = svcOf(e);
  const key = e.name.toLowerCase();
  const on = s && !isDisabled(s);
  const saved = S.backup.entries.find((b) => b.name.toLowerCase() === key);
  const found = S.findings[e.name];
  return `<article class="sheet" aria-label="${esc(e.title)}"><header><div><h2>${esc(nb(e.title))}</h2>${levelTag(e)}</div>
      <div class="sheet-switch"><span>${!s ? "Absent" : on ? "Activé" : "Désactivé"}</span>${entryToggle(e)}</div></header>
    ${S.errors[key] ? `<p class="message error">${icon("i-warning")}${esc(nb(S.errors[key]))}</p>` : ""}
    ${S.notes[key] ? `<p class="message">${icon("i-info")}${esc(nb(`Désactivé, mais ${S.notes[key]}.`))}</p>` : ""}
    ${found ? `<p class="message ${found.present ? "" : "none"}">${icon(found.present ? "i-check" : "i-info")}${esc(nb(found.text))}</p>` : ""}
    <h3>À quoi il sert</h3><p>${esc(nb(e.what))}</p>
    <h3>Si vous le désactivez</h3><p>${esc(nb(e.off))}</p>
    <h3>Désactivez-le si</h3><p>${esc(nb(e.when.charAt(0).toUpperCase() + e.when.slice(1)))}</p>
    ${facts([["État", s ? stateHtml(s) : "Absent de ce PC"], ["Mémoire", esc(memoryText(s))], ["Démarrage", s && esc(s.startLabel)],
      ["Réglage de Windows", esc(S_START(e.default, e.defaultDelayed))],
      ["Votre réglage d'origine", saved && esc(saved.label + (saved.running ? ", en cours d'exécution" : ""))], ["Nom du service", `<code>${esc(e.name)}</code>`]])}
    ${depends(e.name)}
    <p class="hint">Désactivé, un service ne démarre plus, même avec Windows. Son réglage d'origine est sauvegardé : réactivez l'interrupteur pour le retrouver.</p></article>`;
}

function pickEntry(name) {
  const e = S.byName[name.toLowerCase()];
  S.picked.explain = e.name;
  if (S.cat !== "all" && S.cat !== e.category) S.cat = "all";
  if (!explainList().includes(e)) S.view = "all";
  go("explain");
  $(`[data-pick="${CSS.escape(e.name)}"]`)?.scrollIntoView({ block: "center" });
}

function pickService(name) {
  S.picked.all = name;
  S.filter = "all";
  S.query = "";
  S.shown = Math.max(PAGE_SIZE, sorted(S.list).findIndex((s) => s.name === name) + 1);
  go("all");
  $(`[data-pick="${CSS.escape(name)}"]`)?.scrollIntoView({ block: "center" });
}

/* ---------------------------------------------------------------- tous les services */
const TESTS = { all: () => true, running: isRunning, stopped: (s) => !isRunning(s) && !isDisabled(s), disabled: isDisabled };

function sorted(list) {
  return S.sort === "memory" ? [...list].sort((a, b) => b.memory - a.memory || a.display.localeCompare(b.display, "fr")) : list;
}

function pageAll() {
  const words = S.query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const base = S.list.filter((s) => words.every((w) => `${s.display} ${s.name} ${s.description}`.toLowerCase().includes(w)));
  const list = sorted(base.filter(TESTS[S.filter]));
  const shown = list.slice(0, S.shown);
  if (!list.some((s) => s.name === S.picked.all)) S.picked.all = list.length ? list[0].name : null;
  const chips = [["all", "Tous"], ["running", "En cours"], ["stopped", "Arrêtés"], ["disabled", "Désactivés"]];
  return `<div class="page-head"><h1>Tous les services</h1><p>La liste complète de ce PC. Démarrez ou arrêtez un service sans changer son type de démarrage. <button class="linkish" data-action="console">Ouvrir la console de Windows</button></p></div>
    <div class="toolbar"><label class="search">${icon("i-search")}<input id="q" type="search" placeholder="Nom ou description" aria-label="Rechercher un service" value="${esc(S.query)}" spellcheck="false" autocomplete="off"><kbd>Ctrl F</kbd></label>
      <div class="filters" role="group" aria-label="Afficher">${chips.map(([id, label]) => `<button class="filter" data-filter="${id}" aria-pressed="${S.filter === id}">${label}<small>${S.ready ? base.filter(TESTS[id]).length : ""}</small></button>`).join("")}</div>
      <div class="sort" role="group" aria-label="Trier"><button data-sort="name" aria-pressed="${S.sort === "name"}">Par nom</button><button data-sort="memory" aria-pressed="${S.sort === "memory"}">Par mémoire</button></div></div>
    <div class="split"><div class="list">${shown.map(lineService).join("") || `<div class="empty">${S.ready ? "Aucun service ne correspond." : `<span class="spin"></span>Lecture des services…`}</div>`}
      ${list.length > shown.length ? `<button class="btn secondary small more" data-action="more">Afficher ${Math.min(PAGE_SIZE, list.length - shown.length)} de plus sur ${list.length - shown.length}</button>` : ""}</div>
      ${S.picked.all ? sheetService(S.services[S.picked.all.toLowerCase()]) : ""}</div>`;
}

function lineService(s) {
  const on = S.picked.all === s.name;
  return `<div class="line${on ? " picked" : ""}"><button data-pick="${esc(s.name)}" ${on ? `aria-current="true"` : ""}><b>${esc(s.display)}</b>
      <span>${stateHtml(s)}${isDisabled(s) ? "" : `<span>${esc(s.startLabel)}</span>`}</span></button>
    <span class="size">${S.busy.has(s.name.toLowerCase()) ? `<span class="spin"></span>` :
      formatSize(s.memory) + (s.memory && s.shared.length ? `<small>partagés</small>` : "")}</span></div>`;
}

function sheetService(s) {
  const key = s.name.toLowerCase();
  const entry = entryOf(s);
  const busy = S.busy.has(key);
  const blocked = s.protected ? "Indispensable à Windows : Services Manager n'y touche pas." : !S.admin ? "Droits administrateur requis." :
    s.user ? "Service lancé pour chaque session : géré par Windows." : "";
  const button = (id, label, off) => `<button class="btn secondary small" data-control="${id}" data-name="${esc(s.name)}" ${busy || off ? "disabled" : ""}>${label}</button>`;
  const actions = blocked ? `<p class="message">${icon("i-lock")}${esc(nb(blocked))}</p>` : `<div class="actions">${isRunning(s) ?
      button("stop", "Arrêter", !s.canStop) + button("restart", "Redémarrer", !s.canStop) : button("start", "Démarrer", isDisabled(s))}
      ${entry ? `<button class="btn primary small" data-action="open-entry">Lire l'explication</button>` : ""}</div>
    ${isRunning(s) && !s.canStop ? `<p class="hint">Ce service refuse d'être arrêté.</p>` : ""}${isDisabled(s) ? `<p class="hint">Désactivé : réactivez-le avant de le démarrer.</p>` : ""}`;
  return `<article class="sheet" aria-label="${esc(s.display)}"><header><div><h2>${esc(s.display)}</h2>${s.protected ? `<span class="tag lock">Indispensable</span>` : entry ? levelTag(entry) : ""}</div></header>
    ${S.errors[key] ? `<p class="message error">${icon("i-warning")}${esc(nb(S.errors[key]))}</p>` : ""}
    ${s.description ? `<p>${esc(s.description)}</p>` : ""}${actions}
    ${facts([["État", stateHtml(s)], ["Mémoire", esc(memoryText(s))], ["Démarrage", esc(s.startLabel)], ["Compte", esc(s.account)],
      ["Nom du service", `<code>${esc(s.name)}</code>`], ["Programme", s.path && `<code>${esc(s.path)}</code>`]])}
    ${depends(s.name)}</article>`;
}

function setQuery(text) {
  S.query = text;
  S.picked.all = null;
  S.shown = PAGE_SIZE;
  render();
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
    <h2 class="section-title">Réinstallation ou autre PC</h2><div class="group"><div class="row"><div class="row-main">
      <div class="row-title">Reprendre un état exporté</div>
      <div class="row-desc">Après une réinstallation de Windows, ou sur un autre PC, importez le fichier « Exporter l'état » : les services expliqués qu'il désactivait le sont de nouveau, avec leur réglage d'origine sauvegardé.</div></div>
      <div class="row-side"><button class="btn small secondary" data-action="import" ${S.admin ? "" : "disabled"}>${icon("i-upload")}Importer</button></div></div></div>`;
  if (n) {
    html += `<h2 class="section-title">Services modifiés</h2><div class="group">${entries.map((b) => {
      const s = S.services[b.name.toLowerCase()];
      const busy = S.busy.has(b.name.toLowerCase());
      return `<div class="row"><div class="row-main"><div class="row-title">${esc(b.display)}</div>
        <div class="row-desc">D'origine : ${esc(b.label)}${b.running ? ", en cours d'exécution" : ""} ; aujourd'hui : ${s ? esc(s.startLabel) : "absent"}${s && !isDisabled(s) ? ` <span class="tag-warn">réactivé sans vous</span>` : ""}</div></div>
        <div class="row-side"><button class="btn secondary small" data-restore="${esc(b.name)}" ${busy || !S.admin ? "disabled" : ""}>${icon("i-undo")}Rétablir</button></div></div>`;
    }).join("")}</div>`;
    html +=
      `<h2 class="section-title">Tout rétablir</h2><div class="group"><div class="row"><div class="row-main">
        <div class="row-title">Rétablir tous les réglages d'origine</div>
        <div class="row-desc">Remet chaque service modifié dans l'état où il était avant Services Manager.</div></div>
      <div class="row-side"><button class="btn danger" data-action="restore-all" ${S.admin ? "" : "disabled"}>${icon("i-undo")}Tout rétablir</button></div></div></div>`;
    html +=
      `<p class="hint">Le script de rétablissement (.cmd) fait la même chose sans Services Manager : clic droit, Exécuter en tant qu'administrateur.</p>`;
  }
  html += changesBlock();
  const log = S.history.slice().reverse().slice(0, 150);
  html += `<div class="section-head"><h2 class="section-title">Historique</h2>
      <button class="btn ghost small" data-action="logs">${icon("i-folder")}Fichiers journaux</button></div>
    <div class="group history">${log.length ? log.map((e) =>
      `<div class="row"><time>${esc(e.time)}</time><span class="${esc(e.level)}">${esc(e.text)}</span></div>`).join("")
      : `<div class="empty">Aucune action pour le moment.</div>`}</div>`;
  return html;
}

/* ce que Windows et les autres logiciels ont changé, d'un lancement à l'autre */
function changesBlock() {
  const list = S.suivi.history || [];
  const text = (c) => c.kind === "added" ? `Ajouté, démarrage : ${c.after}` : c.kind === "removed" ? "Supprimé" : `Démarrage : ${c.before}, puis ${c.after}`;
  return `<h2 class="section-title" id="changes">Changements faits par d'autres</h2>
    <p class="hint first">Services ajoutés, supprimés ou modifiés hors de Services Manager, constatés à chaque lancement.</p>
    <div class="group">${list.length ? list.slice(0, 30).map((c) => `<div class="row"><div class="row-main"><div class="row-title">${esc(c.display)}</div>
      <div class="row-desc">${esc(nb(text(c)))}</div></div><span class="size">${day(c.at)}</span></div>`).join("") :
      `<div class="empty">Rien n'a changé depuis le premier relevé.</div>`}</div>`;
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
    <h2 class="section-title">Soutenir</h2>
    <section class="support-card"><div class="support-mark">${icon("i-heart")}</div>
      <div class="support-text"><h2>Services Manager est gratuit et le restera</h2>
        <p>${esc(nb("Pas de publicité, pas de version payante, aucune donnée collectée. Services Manager est développé par une seule personne, comme les guides de helloptimizer.fr. S'il vous a été utile, un don, même petit, aide à continuer."))}</p>
        <div class="actions"><button class="btn primary" data-action="support">${icon("i-heart")}Faire un don</button>
          <span class="support-ways">PayPal, carte bancaire ou soutien mensuel, sur helloptimizer.fr</span></div></div>
    </section>
    <h2 class="section-title">Liens</h2>
    <div class="group">${links.map(([title, desc, url]) => `<button class="row clickable" data-action="link" data-url="${esc(url)}">
      <div class="row-main"><div class="row-title">${esc(title)}</div><div class="row-desc">${esc(nb(desc))}</div></div>
      <div class="row-side">${icon("i-ext", "go")}</div></button>`).join("")}</div>`;
}

/* ================================================================ actions */
function onInput(ev) {
  if (ev.target.id === "q") setQuery(ev.target.value);
}

function onPageClick(ev) {
  const el = ev.target.closest("[data-entry],[data-pick],[data-cell],[data-control],[data-restore],[data-filter],[data-sort],[data-cat],[data-view],[data-go],[data-action]");
  if (!el || el.disabled) return;
  const d = el.dataset;
  if (d.entry) return toggleEntry(d.entry);
  if (d.control) return control(d.name, d.control);
  if (d.cell) return openCell(d.cell);
  if (d.restore) return restoreOne(d.restore);
  if (d.go) return go(d.go);
  if (d.pick) {
    S.picked[S.page] = d.pick;
    if (S.details[d.pick.toLowerCase()]) loadDetails(d.pick);
    if ($(".sheet")) $(".sheet").scrollTop = 0;
    return render();
  }
  if (d.filter || d.sort || d.cat || d.view) {
    if (d.filter) S.filter = d.filter;
    if (d.sort) S.sort = d.sort;
    if (d.cat) S.cat = d.cat;
    if (d.view) S.view = d.view;
    S.picked[S.page] = null;  // la fiche suit la nouvelle liste
    S.shown = PAGE_SIZE;
    return render();
  }
  const actions = {
    elevate,
    console: () => api().open_services_console(),
    logs: () => api().open_folder("logs"),
    more: () => { S.shown += PAGE_SIZE;
      render(); },
    "open-idle": () => { S.cat = "all";
      S.view = "useless";
      go("explain"); },
    "open-explain": () => { S.view = "all";
      go("explain"); },
    "open-backup": () => go("backup"),
    "open-changes": () => { go("backup");
      $("#changes").scrollIntoView({ block: "start" }); },
    "open-entry": () => pickEntry(S.picked.all),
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
  const info = enable ? null : await api().details(e.name);
  const needing = info && info.ok ? info.dependents.filter((x) => x.running) : [];
  if (!enable && (e.level === "careful" || needing.length)) {
    const choice = await modal({
      icon: "i-warning",
      color: "var(--amber-text)",
      title: `Désactiver « ${e.title} » ?`,
      body: `<p><b>Si vous le désactivez :</b> ${esc(nb(e.off))}</p>
        ${needing.length ? `<p><b>En cours et dépendant${needing.length > 1 ? "s" : ""} de lui :</b> ${esc(list3(needing.map((x) => x.display)))}.</p>` : ""}
        <p>Le réglage d'origine est sauvegardé : réactivez l'interrupteur pour revenir en arrière.</p>`,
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
  render();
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
      color: "var(--amber-text)",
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
  render();
  api().control(name, action);
}

function restoreOne(name) {
  S.busy.add(name.toLowerCase());
  render();
  api().restore(name);
}

async function restoreAll() {
  const n = S.backup.entries.length;
  const choice = await modal({
    icon: "i-undo",
    color: "var(--coral)",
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
  const noteLine = notes.length ? `<p class="modal-note">Laissés de côté : ${esc(notes.join(", "))}.</p>` : "";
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
  render();
}

/* ================================================================ fenêtres et notifications */
function modal({ icon: ic = "i-info", color, title, body, actions }) {
  return new Promise((resolve) => {
    const wrap = $("#modal");
    const before = document.activeElement;
    $("#modalIcon").innerHTML = icon(ic);
    $("#modalIcon").style.setProperty("--c", color || "var(--amber-text)");
    $("#modalTitle").textContent = nb(title);
    $("#modalBody").innerHTML = body;
    $("#modalActions").innerHTML = actions.map(([id, label, kind]) =>
      `<button class="btn ${kind}" data-id="${id}">${esc(label)}</button>`).join("");
    wrap.classList.remove("hidden");
    const close = (id) => {
      wrap.classList.add("hidden");
      document.removeEventListener("keydown", onKey);
      if (before && before.isConnected) before.focus({ preventScroll: true });
      resolve(id);
    };
    const onKey = (ev) => {
      if (ev.key === "Escape") return close("cancel");
      if (ev.key !== "Tab") return;
      const items = [...wrap.querySelectorAll("button, input")];
      const next = items.indexOf(document.activeElement) + (ev.shiftKey ? -1 : 1);
      ev.preventDefault();
      items.at(next % items.length).focus();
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
  el.style.setProperty("--c", kind === "error" ? "var(--coral)" : kind === "info" ? "var(--mint)" : "var(--mint)");
  el.innerHTML = `${icon(kind === "error" ? "i-warning" : "i-check")}<div>${esc(nb(text))}</div>`;
  $("#toasts").appendChild(el);
  setTimeout(() => { el.classList.add("out");
    setTimeout(() => el.remove(), 320); }, kind === "error" ? 6500 : 4000);
}
