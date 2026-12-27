#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Services Manager — les services Windows expliqués simplement, par HellOptimizer.fr

  * chaque service proposé est expliqué : à quoi il sert, ce que vous perdez, dans quel cas le désactiver ;
  * un interrupteur par service, sans profil ni action groupée : vous choisissez un par un ;
  * le type de démarrage d'origine est sauvegardé avant toute modification et se rétablit en un clic ;
  * la liste complète des services du PC, avec recherche, pour démarrer ou arrêter un service ;
  * interface HTML/CSS affichée dans une fenêtre native (WebView2, pywebview).
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import ctypes
import json
import logging
import os
import queue
import sys
import threading
import webbrowser
from datetime import datetime

from smcore import APP_NAME, APP_VERSION, DOWNLOAD_URL, REPO, SITE_URL, SUPPORT_URL
from smcore import materiel, memoire, miseajour, partage
from smcore import services as svc
from smcore.backup import BackupStore
from smcore.catalog import CATEGORIES, ENTRIES, is_protected, public_entry
from smcore.suivi import Suivi, is_session_copy
from smcore.system import is_admin, light_theme, relaunch_as_admin, windows_build, windows_label

DATA_FOLDER = "ServicesManager"


# ======================================================================
# Chemins & journal
# ======================================================================
class AppPaths:
    def __init__(self):
        root = os.getenv("SERVICESMANAGER_DATA_DIR") or os.path.join(
            os.getenv("APPDATA", os.path.expanduser("~")), "Hell Optimizer", DATA_FOLDER
        )
        self.root = root
        self.backup_file = os.path.join(root, "sauvegarde.json")
        self.log_dir = os.path.join(root, "journaux")
        for path in (root, self.log_dir):
            os.makedirs(path, exist_ok=True)


def setup_file_logger(log_dir: str) -> logging.Logger:
    logger = logging.getLogger(APP_NAME)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.FileHandler(
            os.path.join(log_dir, f"services-manager-{datetime.now():%Y-%m-%d}.log"), encoding="utf-8"
        )
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(handler)
    return logger


def resource_path(name: str) -> str:
    """Ressource embarquée (PyInstaller) ou fichier à côté du script (ou dans assets/)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    for candidate in (os.path.join(base, name), os.path.join(base, "assets", name)):
        if os.path.exists(candidate):
            return candidate
    return os.path.join(base, name)


# ======================================================================
# Contrôleur
# ======================================================================
class Controller:
    """Logique applicative. Les modifications passent par une file unique (jamais deux à la fois) ;
    la lecture de l'état des services tourne à part. L'interface lit les événements par sondage."""

    def __init__(self, admin: bool):
        self.admin = admin
        self.build = windows_build()
        self.paths = AppPaths()
        self.file_log = setup_file_logger(self.paths.log_dir)
        self.backup = BackupStore(self.paths.backup_file)
        self.entries = {e.name.lower(): e for e in ENTRIES}
        self.services = {}
        self.processes = {}  # numéro de processus : {"memory": octets, "names": services qu'il porte}
        self.findings = {}  # matériel de ce PC en rapport avec les services expliqués
        self.suivi = Suivi(self.paths.root)
        self.started = False
        self.window = None
        self.events = queue.Queue()
        self.jobs = queue.Queue()
        self.history = collections.deque(maxlen=300)
        self._refresh_lock = threading.Lock()
        self._job_depth = 0
        self._seq = 0
        self.on_page_ready = None
        threading.Thread(target=self._worker, daemon=True).start()

    # ------------------------------------------------------------------ événements
    def emit(self, kind, **payload):
        self.events.put({"kind": kind, **payload})

    def log(self, level, text):
        self.file_log.log({"error": logging.ERROR, "warn": logging.WARNING}.get(level, logging.INFO), text)
        self._seq += 1
        entry = {"seq": self._seq, "level": level, "text": text, "time": datetime.now().strftime("%H:%M:%S")}
        self.history.append(entry)
        self.emit("log", **entry)

    def drain(self):
        items = []
        try:
            while len(items) < 300:
                items.append(self.events.get_nowait())
        except queue.Empty:
            pass
        return items

    # ------------------------------------------------------------------ file de travail
    def submit(self, function, *args):
        self.jobs.put((function, args))

    @property
    def busy(self) -> bool:
        return self.jobs.unfinished_tasks > 0

    def _worker(self):
        while True:
            function, args = self.jobs.get()
            try:
                function(*args)
            except Exception as error:  # filet de sécurité : jamais d'échec silencieux
                self.log("error", f"Erreur inattendue : {error!r}")
                self.emit("toast", level="error", text="Une erreur inattendue est survenue (détails dans Sauvegarde).")
                self._job_depth = 0
                self.emit("job", state="end")
            finally:
                self.jobs.task_done()

    @contextlib.contextmanager
    def job(self, label, detail=""):
        self._job_depth += 1
        self.emit("job", state="start" if self._job_depth == 1 else "label", label=label, detail=detail)
        try:
            yield
        finally:
            self._job_depth = max(0, self._job_depth - 1)
            if self._job_depth == 0:
                self.emit("job", state="end")

    def progress(self, value, total, text):
        self.emit("job", state="progress", value=value, total=total, text=text)

    # ------------------------------------------------------------------ état
    def public(self, row):
        name = row["name"]
        process = self.processes.get(row.get("pid")) or {}
        return {
            "name": name,
            "display": row.get("display") or name,
            "state": row.get("state", "unknown"),
            "start": row.get("start"),
            "delayed": row.get("delayed", False),
            "triggered": row.get("triggered", False),
            "startLabel": svc.start_label(row.get("start"), row.get("delayed"), row.get("triggered")),
            "description": row.get("description", ""),
            "path": row.get("path", ""),
            "account": row.get("account", ""),
            "dependencies": row.get("dependencies", []),
            "user": row.get("user", False),
            "readable": row.get("readable", False),
            "canStop": row.get("canStop", False),
            "protected": is_protected(name),
            "catalog": name.lower() in self.entries,
            "saved": name in self.backup.entries,
            "pid": row.get("pid") or 0,
            "memory": process.get("memory", 0),
            "shared": [n for n in process.get("names", []) if n != name],
        }

    def _measure(self, rows):
        """Mémoire de chaque processus de service. Un processus partagé n'est compté qu'une fois."""
        try:
            sizes = memoire.by_pid()
        except (OSError, AttributeError):
            sizes = {}
        found = {}
        for row in rows:
            pid = row.get("pid")
            if pid and pid in sizes:
                found.setdefault(pid, {"memory": sizes[pid], "names": []})["names"].append(row["name"])
        return found

    def backup_info(self):
        entries = [
            {
                "name": name,
                "display": e.get("display") or name,
                "label": BackupStore.label(e),
                "running": bool(e.get("running")),
                "savedAt": e.get("saved_at"),
            }
            for name, e in sorted(self.backup.entries.items(), key=lambda kv: kv[1].get("display", kv[0]).casefold())
        ]
        return {"entries": entries, "path": self.backup.path, "createdAt": self.backup.data.get("created_at")}

    def describe(self):
        return {
            "app": {"name": APP_NAME, "version": APP_VERSION, "site": SITE_URL, "repo": REPO, "download": DOWNLOAD_URL},
            "admin": self.admin,
            "windows": windows_label(self.build),
            "build": self.build,
            "theme": "light" if light_theme() else "dark",
            "categories": CATEGORIES,
            "entries": [public_entry(e) for e in ENTRIES],
            "startLabels": {str(k): v for k, v in svc.START_LABELS.items()},
            "backup": self.backup_info(),
            "findings": self.findings,
            "suivi": self.suivi.public(),
            "history": list(self.history),
        }

    def refresh(self):
        """Relit l'état de tous les services (sans bloquer les modifications en cours)."""
        if not self._refresh_lock.acquire(blocking=False):
            return
        try:
            rows = svc.list_services()
            self.services = {r["name"].lower(): r for r in rows}
            self.processes = self._measure(rows)
            self.emit(
                "services",
                items=[self.public(r) for r in rows],
                memory=sum(p["memory"] for p in self.processes.values()),
            )
        except OSError as error:
            self.log("error", f"Lecture des services impossible : {error}")
        finally:
            self._refresh_lock.release()

    def refresh_one(self, name):
        try:
            row = svc.query(name)
        except OSError:
            row = None
        if row:
            self.services[name.lower()] = row
            self.processes = self._measure(self.services.values())
            self.emit("service", item=self.public(row))
            self._follow(self.suivi.note, row)
        return row

    def _follow(self, action, *args):
        """Le relevé des changements est un confort : un disque plein ne doit jamais bloquer une modification."""
        try:
            return action(*args)
        except OSError as error:
            self.log("warn", f"Relevé des changements non enregistré : {error}")
            return None

    def _own_changes(self, names):
        for name in names:
            row = self.services.get(name.lower())
            if row:
                self._follow(self.suivi.note, row)

    def survey(self):
        """Matériel de ce PC (lecture seule, hors de la file de travail)."""
        try:
            self.findings = materiel.findings(materiel.survey())
        except Exception as error:  # un relevé incomplet ne doit jamais empêcher de voir les services
            self.log("warn", f"Relevé du matériel incomplet : {error!r}")
        self.emit("findings", items=self.findings)

    def dependents(self, name):
        """Services qui ont besoin de celui-ci, directement ou par l'intermédiaire d'un autre, arrêtés compris. Calculé
        depuis la liste complète : Windows ne répond pas à cette question pour les services les plus utilisés (RPC)."""
        rows = [r for r in self.services.values() if not (r.get("user") and is_session_copy(r["name"]))]
        found, queue_ = {}, [name.lower()]
        while queue_:
            wanted = queue_.pop()
            for row in rows:
                key = row["name"].lower()
                if key not in found and wanted in (d.lower() for d in row.get("dependencies", [])):
                    found[key] = row
                    queue_.append(key)
        return sorted(found.values(), key=lambda r: (r["state"] != "running", r["display"].casefold()))

    def compare_with_last_visit(self):
        found = self._follow(self.suivi.compare, list(self.services.values()), svc.start_label) or []
        if found:
            self.log("info", f"{len(found)} changement(s) dans les services depuis le dernier passage, hors de Services Manager.")
        self.emit("suivi", **self.suivi.public())

    # ------------------------------------------------------------------ démarrage de l'application
    def task_init(self):
        try:
            self.log(
                "info",
                f"{APP_NAME} {APP_VERSION} — {windows_label(self.build)} (build {self.build})"
                f"{', administrateur' if self.admin else ', mode limité'}.",
            )
            try:
                self.backup.load()
                if self.backup.entries:
                    self.log(
                        "info",
                        f"Sauvegarde chargée : {len(self.backup.entries)} service(s) modifié(s) "
                        "par Services Manager, rétablissables.",
                    )
            except (OSError, ValueError) as error:
                archived = self.backup.archive()
                self.backup = BackupStore(self.paths.backup_file)
                self.log(
                    "error",
                    f"Sauvegarde illisible ({error}) : une nouvelle est créée"
                    + (f", l'ancienne est conservée ({archived})." if archived else "."),
                )
            self.suivi.load()
            self.refresh()
            self.emit("backup", **self.backup_info())
            if self.services:  # une lecture impossible ne doit pas passer pour la disparition de tous les services
                self.compare_with_last_visit()
            threading.Thread(target=self.survey, daemon=True).start()
        finally:
            self.emit("ready")  # l'écran de démarrage ne reste jamais bloqué, même en cas d'erreur

    # ------------------------------------------------------------------ interrupteurs du catalogue
    def _denied(self, name, text):
        self.log("error", f"✗ {text}")
        self.emit("done", name=name, error=text)

    def _stop_quietly(self, name, display):
        """Arrête un service ; retourne un message si l'arrêt n'a pas pu se faire (sans échec global)."""
        try:
            state = svc.stop(name, timeout=25)
            if state != "stopped":
                return "il s'arrêtera au prochain redémarrage (arrêt en cours)"
        except svc.ServiceError as error:
            if error.code == 1051:
                deps = svc.dependents(name)
                return (
                    (
                        "il s'arrêtera au prochain redémarrage : "
                        + ", ".join(deps[:3])
                        + " en dépend"
                        + ("ent" if len(deps) > 1 else "")
                    )
                    if deps
                    else "il s'arrêtera au prochain redémarrage"
                )
            return f"arrêt impossible ({error.text}) ; il ne redémarrera plus avec Windows"
        return None

    def task_set_enabled(self, name, enabled):
        entry = self.entries.get(name.lower())
        if entry is None:
            return
        if not self.admin:
            return self._denied(name, "Droits administrateur requis.")
        current = svc.query(entry.name)
        if current is None:
            return self._denied(name, f"{entry.title} : ce service n'existe pas sur ce PC.")
        if not current.get("readable"):
            return self._denied(name, f"{entry.title} : configuration illisible, rien n'a été modifié.")
        note = None
        try:
            if not enabled:
                note = self._disable(entry, current)
            else:
                saved = self.backup.get(entry.name)
                if saved:
                    start, delayed, run = (
                        saved["start"],
                        saved.get("delayed", False),
                        saved.get("running") or saved["start"] == svc.AUTO,
                    )
                    origin = "réglage d'origine"
                else:
                    start, delayed, run = entry.default, entry.delayed, entry.default == svc.AUTO
                    origin = "valeur par défaut de Windows, aucune sauvegarde n'existait"
                svc.set_start(entry.name, start, delayed if start == svc.AUTO else None)
                if run:
                    try:
                        svc.start(entry.name, timeout=25)
                    except svc.ServiceError as error:
                        note = f"il démarrera avec Windows ({error.text})"
                self.backup.forget(entry.name)
                label = svc.start_label(start, delayed)
                self.log(
                    "ok",
                    f"✓ {entry.title} : réactivé, démarrage « {label} » ({origin})" + (f" — {note}." if note else "."),
                )
        except svc.ServiceError as error:
            self.refresh_one(entry.name)
            return self._denied(name, f"{entry.title} : {error.text}.")
        self.refresh_one(entry.name)
        self.emit("backup", **self.backup_info())
        self.emit("done", name=entry.name, note=note)

    def _disable(self, entry, current):
        """Passe un service du catalogue en Désactivé (réglage d'origine sauvegardé avant) et l'arrête s'il tourne."""
        note = None
        if current["start"] != svc.DISABLED:
            self.backup.remember(current)  # garde le réglage d'origine s'il est déjà sauvegardé
            svc.set_start(entry.name, svc.DISABLED)
        if current["state"] in ("running", "starting", "paused"):
            note = self._stop_quietly(entry.name, entry.title)
        self.log("ok", f"✓ {entry.title} : désactivé" + (f" — {note}." if note else "."))
        return note

    def task_disable_many(self, names, label):
        """Désactive plusieurs services du catalogue : ceux que Windows a réactivés, ou ceux d'un état importé."""
        todo = [self.entries[n.lower()] for n in names if n.lower() in self.entries and not is_protected(n)]
        ok = failed = 0
        if todo:
            if not self.admin:
                return self._denied("", "Droits administrateur requis.")
            with self.job(label):
                for index, entry in enumerate(todo, start=1):
                    self.progress(index - 1, len(todo), entry.title)
                    try:
                        current = svc.query(entry.name)
                    except OSError:
                        current = None
                    if not current or not current.get("readable") or current["start"] == svc.DISABLED:
                        continue  # absent, illisible ou déjà désactivé : rien à faire
                    try:
                        self._disable(entry, current)
                        ok += 1
                    except svc.ServiceError as error:
                        failed += 1
                        self.log("error", f"✗ {entry.title} : {error.text}.")
                self.progress(len(todo), len(todo), "Terminé")
            self.refresh()
            self._own_changes(e.name for e in todo)
        self.emit("backup", **self.backup_info())
        self.emit("result", action="disable_many", ok=ok, failed=failed)

    # ------------------------------------------------------------------ démarrer / arrêter (tous les services)
    def task_control(self, name, action):
        row = self.services.get(name.lower()) or svc.query(name)
        if row is None:
            return self._denied(name, f"{name} : ce service n'existe pas sur ce PC.")
        display = row.get("display") or name
        if is_protected(row["name"]):
            return self._denied(name, f"{display} : indispensable à Windows, Services Manager n'y touche pas.")
        if not self.admin:
            return self._denied(name, "Droits administrateur requis.")
        labels = {"start": "Démarrage", "stop": "Arrêt", "restart": "Redémarrage"}
        try:
            with self.job(f"{labels[action]} de {display}…"):
                if action in ("stop", "restart"):
                    state = svc.stop(row["name"], timeout=30)
                    if state != "stopped":
                        raise svc.ServiceError(1053)
                if action in ("start", "restart"):
                    svc.start(row["name"], timeout=30)
        except svc.ServiceError as error:
            if error.code == 1051:
                deps = svc.dependents(row["name"])
                text = (
                    f"{display} : arrêt impossible, "
                    + (
                        ", ".join(deps[:4]) + (" en dépendent" if len(deps) > 1 else " en dépend")
                        if deps
                        else "d'autres services en dépendent"
                    )
                    + "."
                )
            else:
                text = f"{display} : {error.text}."
            self.refresh_one(row["name"])
            return self._denied(name, text)
        done = {"start": "démarré", "stop": "arrêté", "restart": "redémarré"}[action]
        self.log("ok", f"✓ {display} : {done}.")
        self.refresh_one(row["name"])
        self.emit("done", name=row["name"], note=None)

    # ------------------------------------------------------------------ rétablir
    def _restore(self, name):
        saved = self.backup.get(name)
        if not saved:
            return None
        svc.set_start(name, saved["start"], saved.get("delayed", False) if saved["start"] == svc.AUTO else None)
        note = None
        if saved.get("running") or saved["start"] == svc.AUTO:
            try:
                svc.start(name, timeout=25)
            except svc.ServiceError as error:
                note = error.text
        self.backup.forget(name)
        return note

    def task_restore(self, name):
        saved = self.backup.get(name)
        if not saved:
            return
        if not self.admin:
            return self._denied(name, "Droits administrateur requis.")
        display = saved.get("display") or name
        try:
            note = self._restore(name)
        except svc.ServiceError as error:
            return self._denied(name, f"{display} : {error.text}.")
        self.log(
            "ok",
            f"✓ {display} : réglage d'origine rétabli ({BackupStore.label(saved)})"
            + (f", démarrage impossible : {note}." if note else "."),
        )
        self.refresh_one(name)
        self.emit("backup", **self.backup_info())
        self.emit("done", name=name, note=None)

    def task_restore_all(self):
        names = list(self.backup.entries)
        ok = failed = 0
        if names:
            if not self.admin:
                return self._denied("", "Droits administrateur requis.")
            with self.job("Rétablissement des réglages d'origine…"):
                for index, name in enumerate(names, start=1):
                    display = self.backup.entries[name].get("display") or name
                    self.progress(index - 1, len(names), display)
                    try:
                        note = self._restore(name)
                        ok += 1
                        self.log(
                            "ok",
                            f"✓ {display} : réglage d'origine rétabli"
                            + (f", démarrage impossible : {note}." if note else "."),
                        )
                    except svc.ServiceError as error:
                        failed += 1
                        self.log("error", f"✗ {display} : {error.text}.")
                self.progress(len(names), len(names), "Terminé")
            self.refresh()
            self._own_changes(names)
        self.emit("backup", **self.backup_info())
        self.emit("result", action="restore_all", ok=ok, failed=failed)


class Api:
    """Méthodes appelables depuis la page (window.pywebview.api.*). Les attributs privés ne sont pas exposés."""

    def __init__(self, controller: Controller):
        self._c = controller

    def init(self):
        c = self._c
        if not c.started:
            c.started = True
            c.submit(c.task_init)
            if c.on_page_ready:
                threading.Thread(target=c.on_page_ready, daemon=True).start()
        return c.describe()

    def poll(self):
        return self._c.drain()

    def refresh(self):
        threading.Thread(target=self._c.refresh, daemon=True).start()
        return {"ok": True}

    def details(self, name):
        """Services qui dépendent de celui-ci, et noms affichés de ceux dont il dépend (à l'ouverture d'une fiche)."""
        c = self._c
        row = c.services.get(str(name).lower())
        if row is None:
            return {"ok": False}
        needs = [c.services[d.lower()] for d in row.get("dependencies", []) if d.lower() in c.services]

        def short(rows):
            return [{"name": r["name"], "display": r["display"], "running": r["state"] == "running"} for r in rows]

        return {"ok": True, "name": row["name"], "dependents": short(c.dependents(row["name"])), "needs": short(needs)}

    def set_enabled(self, name, enabled):
        self._c.submit(self._c.task_set_enabled, str(name), bool(enabled))
        return {"ok": True}

    def control(self, name, action):
        if action not in ("start", "stop", "restart"):
            return {"ok": False}
        self._c.submit(self._c.task_control, str(name), action)
        return {"ok": True}

    def restore(self, name):
        self._c.submit(self._c.task_restore, str(name))
        return {"ok": True}

    def restore_all(self):
        self._c.submit(self._c.task_restore_all)
        return {"ok": True}

    def _save_dialog(self, filename, types):
        import webview  # dépendance d'interface, importée à la demande

        result = self._c.window.create_file_dialog(
            webview.FileDialog.SAVE,
            directory=os.path.expanduser("~\\Documents"),
            save_filename=filename,
            file_types=types,
        )
        if not result:
            return None
        return result if isinstance(result, str) else result[0]

    def export_state(self):
        c = self._c
        path = self._save_dialog(f"Services_{datetime.now():%Y-%m-%d}.json", ("Fichier JSON (*.json)",))
        if not path:
            return {"ok": False, "cancelled": True}
        if not path.lower().endswith(".json"):
            path += ".json"
        try:
            rows = svc.list_services()
            data = {
                "app": f"{APP_NAME} {APP_VERSION}",
                "windows": windows_label(c.build),
                "build": c.build,
                "exported_at": datetime.now().isoformat(timespec="seconds"),
                "services": [
                    {
                        "name": r["name"],
                        "display": r["display"],
                        "state": r["state"],
                        "start": r["start"],
                        "startLabel": svc.start_label(r["start"], r["delayed"], r["triggered"]),
                    }
                    for r in rows
                ],
            }
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2)
        except OSError as error:
            c.log("error", f"Export impossible : {error}")
            return {"ok": False, "error": str(error)}
        c.log("ok", f"État de {len(rows)} services exporté : {path}")
        return {"ok": True, "count": len(rows), "path": path}

    def export_script(self):
        c = self._c
        if not c.backup.entries:
            return {"ok": False, "error": "Aucune modification à rétablir pour le moment."}
        path = self._save_dialog(f"Retablir_services_{datetime.now():%Y-%m-%d}.cmd", ("Script de commandes (*.cmd)",))
        if not path:
            return {"ok": False, "cancelled": True}
        if not path.lower().endswith(".cmd"):
            path += ".cmd"
        try:
            with open(path, "w", encoding="ascii", errors="replace", newline="") as handle:
                handle.write(c.backup.restore_script())
        except OSError as error:
            c.log("error", f"Export impossible : {error}")
            return {"ok": False, "error": str(error)}
        c.log("ok", f"Script de rétablissement enregistré : {path}")
        return {"ok": True, "count": len(c.backup.entries), "path": path}

    def open_folder(self, which=None):
        os.startfile(self._c.paths.log_dir if which == "logs" else self._c.paths.root)

    def open_services_console(self):
        os.startfile("services.msc")

    def disable_many(self, names, reason="import"):
        label = "Nouvelle désactivation des services…" if reason == "reactivated" else "Application de l'état importé…"
        self._c.submit(self._c.task_disable_many, [str(n) for n in (names or [])], label)
        return {"ok": True}

    def import_state(self):
        """Lit un état exporté et renvoie les services du catalogue qu'il désactive ; rien n'est appliqué ici."""
        import webview  # dépendance d'interface, importée à la demande

        c = self._c
        result = c.window.create_file_dialog(
            webview.FileDialog.OPEN,
            directory=os.path.expanduser("~\\Documents"),
            file_types=("Fichier JSON (*.json)", "Tous les fichiers (*.*)"),
        )
        if not result:
            return {"ok": False, "cancelled": True}
        path = result if isinstance(result, str) else result[0]
        try:
            states = partage.read_export(path)
        except ValueError as error:
            return {"ok": False, "error": str(error)}
        todo, already, absent = [], 0, 0
        for key, entry in c.entries.items():
            if states.get(key) != svc.DISABLED or is_protected(entry.name):
                continue
            current = c.services.get(key)
            if current is None:
                absent += 1
            elif current.get("start") == svc.DISABLED:
                already += 1
            else:
                todo.append(entry.name)
        return {"ok": True, "file": os.path.basename(path), "todo": todo, "already": already, "absent": absent}

    def check_update(self):
        result = miseajour.check(REPO, APP_VERSION)
        if result["ok"]:
            self._c.log("info", f"Recherche de mise à jour : dernière version publiée {result['latest']}.")
        return result

    def open_support(self):
        webbrowser.open(SUPPORT_URL)
        return {"ok": True}

    def open_site(self, url=None):
        url = str(url or SITE_URL)
        if url.startswith((SITE_URL, f"https://github.com/{REPO}/")):  # jamais d'adresse arbitraire
            webbrowser.open(url)

    def relaunch_admin(self):
        c = self._c
        if c.busy:
            return {"ok": False, "error": "Attendez la fin de l'opération en cours."}
        if relaunch_as_admin(["--no-elevate"]):
            threading.Timer(0.3, c.window.destroy).start()
            return {"ok": True}
        return {"ok": False, "error": "Élévation annulée."}


# ======================================================================
# Fenêtre native (WebView2) et point d'entrée
# ======================================================================
def native_message(title, text, flags=0x40):
    try:
        return ctypes.windll.user32.MessageBoxW(None, text, title, flags)
    except Exception:
        print(f"{title}\n{text}")
        return 0


def style_native_window(title: str, light: bool):
    """Barre de titre accordée au thème, uniquement par appels Win32 (sûrs depuis n'importe quel thread)."""
    user32 = ctypes.windll.user32
    hwnd = 0
    for _ in range(50):
        hwnd = user32.FindWindowW(None, title)
        if hwnd:
            break
        threading.Event().wait(0.1)
    if not hwnd:
        return
    try:
        dark = ctypes.c_int(0 if light else 1)
        for attribute in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(dark), 4) == 0:
                break
        caption = ctypes.c_int(0x00FCFBF8 if light else 0x003A3215)  # COLORREF 0x00BBGGRR : la couleur du bandeau
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), 4)
    except Exception:
        pass


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="ServicesManager", description="Les services Windows expliqués simplement — HellOptimizer.fr"
    )
    parser.add_argument("--no-elevate", action="store_true", help="ne pas demander l'élévation UAC au démarrage")
    parser.add_argument("--debug", action="store_true", help="active les outils de développement de l'interface")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {APP_VERSION}")
    args = parser.parse_args(argv)

    if os.name != "nt":
        print("Services Manager est conçu pour Windows uniquement.")
        return 1
    if not is_admin() and not args.no_elevate and relaunch_as_admin(["--no-elevate"]):
        return 0
    try:
        import webview
    except ImportError:
        native_message(APP_NAME, "Le module pywebview est introuvable.\nInstallez-le : pip install pywebview", 0x10)
        return 1

    controller = Controller(admin=is_admin())
    controller.file_log.info(f"Démarrage de {APP_NAME} {APP_VERSION} (administrateur : {controller.admin}).")
    light = light_theme()
    width, height, x, y = 1280, 860, None, None
    try:  # zone de travail de l'écran principal, par Win32 (webview.screens bloquerait la fenêtre)
        area = (ctypes.c_long * 4)()
        if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, area, 0):  # SPI_GETWORKAREA
            left, top, right, bottom = area
            width, height = min(width, int((right - left) * 0.94)), min(height, int((bottom - top) * 0.94))
            x, y = left + (right - left - width) // 2, top + (bottom - top - height) // 2
    except Exception:
        pass
    title = f"{APP_NAME} — HellOptimizer"
    window = webview.create_window(
        title,
        url=resource_path(os.path.join("ui", "index.html")),
        js_api=Api(controller),
        width=width,
        height=height,
        x=x,
        y=y,
        min_size=(980, 620),
        background_color="#e3ebea" if light else "#0e2529",
        text_select=False,
    )
    controller.window = window
    controller.on_page_ready = lambda: style_native_window(title, light)

    def on_closing():
        if controller.busy:
            answer = native_message(
                "Opération en cours", "Une opération est en cours sur un service.\n\nQuitter quand même ?", 0x34
            )
            return answer == 6  # IDYES
        return True

    window.events.closing += on_closing
    try:
        webview.start(gui="edgechromium", debug=args.debug, private_mode=True)
    except Exception as error:
        native_message(
            APP_NAME,
            "Impossible d'ouvrir l'interface : le composant Microsoft Edge WebView2 est "
            f"peut-être absent.\n\nDétail : {error}\n\nTéléchargez-le sur "
            "https://go.microsoft.com/fwlink/p/?LinkId=2124703",
            0x10,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
