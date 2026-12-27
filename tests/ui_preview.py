# -*- coding: utf-8 -*-
"""Aperçu de l'interface sans rien modifier : la page est ouverte dans Chromium (Playwright) avec une API simulée
qui renvoie les VRAIES données des services du PC (lecture seule). Captures de chaque page, thèmes sombre et clair.
Usage : python tests/ui_preview.py <dossier de sortie>"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["SERVICESMANAGER_DATA_DIR"] = tempfile.mkdtemp(prefix="sm-preview-")  # aucune trace dans %APPDATA%
from playwright.sync_api import sync_playwright  # noqa: E402

import ServicesManager as app  # noqa: E402

out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "tests" / "captures")
out.mkdir(parents=True, exist_ok=True)
c = app.Controller(admin=True)
c.refresh()
events = c.drain()
services = next(e for e in events if e["kind"] == "services")
init = c.describe()
# une modification fictive pour montrer la page Sauvegarde et le badge « Modifié »
init["backup"] = {
    "entries": [
        {
            "name": "SysMain",
            "display": "SysMain",
            "label": "Automatique",
            "running": True,
            "savedAt": "2026-11-25T14:00:00",
        }
    ],
    "path": "",
    "createdAt": "2026-11-25T14:00:00",
}
for item in services["items"]:
    if item["name"] == "SysMain":
        item["saved"] = True
# un service désactivé avec Services Manager puis remis en marche par Windows : bandeau « réactivé sans vous »
back = next(
    (i for i in services["items"] if i["catalog"] and i["start"] != 4 and not i["protected"] and i["name"] != "SysMain"),
    None,
)
if back:
    back["saved"] = True
    init["backup"]["entries"].append(
        {"name": back["name"], "display": back["display"], "label": "Manuel", "running": False, "savedAt": "2026-11-25T14:00:00"}
    )
init["history"] = [
    {"seq": 1, "level": "info", "time": "14:00:00", "text": "Services Manager 4.0.0 — Windows 11, administrateur."},
    {"seq": 2, "level": "ok", "time": "14:00:12", "text": "✓ Préchargement des applications (SysMain) : désactivé."},
]

MOCK = """
window.__events = %s;
window.pywebview = { api: {
  init: async () => JSON.parse(JSON.stringify(window.__init)),
  poll: async () => { const e = window.__events; window.__events = []; return e; },
  refresh: async () => ({ok: true}), set_enabled: async () => ({ok: true}), control: async () => ({ok: true}),
  details: async (name) => ({ok: true, name, needs: [{name: "RpcSs", display: "Appel de procédure distante (RPC)", running: true}],
    dependents: name === "Spooler" ? [{name: "Fax", display: "Télécopie", running: false}, {name: "PrintNotify", display: "Notifications d'imprimante", running: true}] : []}),
  restore: async () => ({ok: true}), restore_all: async () => ({ok: true}), open_site: async () => {},
  open_services_console: async () => {}, open_folder: async () => {}, export_state: async () => ({cancelled: true}),
  export_script: async () => ({cancelled: true}), relaunch_admin: async () => ({ok: false}),
  open_support: async () => ({ok: true}), disable_many: async () => ({ok: true}),
  check_update: async () => ({ok: true, current: "4.1.0", latest: "4.2.0", newer: true, date: "2027-01-15",
    release: "https://github.com/HellOptimizer/services-manager/releases"}),
  import_state: async () => ({ok: true, file: "Services_2026-11-30.json", already: 3, absent: 1,
    todo: window.__init.entries.filter((e) => e.level === "careful").slice(0, 1).concat(
      window.__init.entries.filter((e) => e.level !== "careful").slice(0, 3)).map((e) => e.name)}),
}};
window.addEventListener("load", () => window.dispatchEvent(new Event("pywebviewready")));
"""

pages = [
    ("home", None),
    ("games", None),
    ("privacy", None),
    ("devices", "details"),
    ("upkeep", None),
    ("all", None),
    ("all", "search"),
    ("backup", None),
    ("backup", "import"),
    ("about", None),
    ("about", "update"),
]
errors = []
with sync_playwright() as p:
    browser = p.chromium.launch()
    for theme in ("dark", "light"):
        init["theme"] = theme
        for admin in ((True, False) if theme == "dark" else (True,)):
            init["admin"] = admin
            page = browser.new_page(viewport={"width": 1240, "height": 840})
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: m.type == "error" and errors.append(m.text))
            page.add_init_script(
                "window.__init = %s;" % json.dumps(init) + MOCK % json.dumps([services, {"kind": "ready"}])
            )
            page.goto((ROOT / "ui" / "index.html").as_uri())
            page.wait_for_timeout(900)
            for name, extra in pages if admin else [("home", None), ("games", None)]:
                if name in ("home",):
                    page.click('[data-page="home"]')
                else:
                    page.click(f'[data-page="{name}"]')
                page.wait_for_timeout(250)
                tag = name
                if extra == "details":
                    page.click('[data-details="bthserv"]')
                    tag += "-details"
                if extra == "search":
                    page.fill("#q", "bluetooth")
                    page.wait_for_timeout(150)
                    page.click('[data-svc="bthserv"]')
                    tag += "-recherche"
                if extra == "import":
                    page.click('[data-action="import"]')
                    tag += "-import"
                if extra == "update":
                    page.click('[data-action="update-check"]')
                    tag += "-maj"
                page.wait_for_timeout(200)
                page.screenshot(path=str(out / f"{theme}{'' if admin else '-limite'}-{tag}.png"), full_page=False)
                if name == "games" and admin and theme == "dark":
                    page.click('[data-entry="xboxgipsvc"]')
                    page.wait_for_timeout(200)
                    page.screenshot(path=str(out / "dark-confirmation.png"))
                    page.keyboard.press("Escape")
                if extra == "import":
                    page.keyboard.press("Escape")
            page.close()
    browser.close()
print("captures :", len(list(out.glob("*.png"))), "| erreurs JS :", errors or "aucune")
