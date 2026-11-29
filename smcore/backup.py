# -*- coding: utf-8 -*-
"""Sauvegarde des réglages d'origine : avant de modifier un service, Services Manager enregistre son type de
démarrage, son démarrage différé et s'il était en cours d'exécution. Une entrée n'est jamais écrasée tant qu'elle
existe : « Rétablir » ramène toujours l'état d'avant la première modification."""
from __future__ import annotations

import json
import os
import shutil
from datetime import datetime

from .services import AUTO, START_LABELS, START_SC

FORMAT = 1


class BackupStore:
    def __init__(self, path: str):
        self.path = path
        self.data = {"format": FORMAT, "created_at": None, "services": {}}

    # ------------------------------------------------------------------ fichier
    def load(self) -> None:
        if not os.path.exists(self.path):
            return
        with open(self.path, encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict) or not isinstance(data.get("services"), dict):
            raise ValueError("format inattendu")
        self.data = {"format": FORMAT, "created_at": data.get("created_at"), "services": data["services"]}

    def archive(self) -> str | None:
        if not os.path.exists(self.path):
            return None
        target = f"{self.path}.illisible-{datetime.now():%Y%m%d-%H%M%S}"
        shutil.copy2(self.path, target)
        return target

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(self.data, handle, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    # ------------------------------------------------------------------ entrées
    @property
    def entries(self) -> dict:
        return self.data["services"]

    def get(self, name: str) -> dict | None:
        return self.entries.get(name)

    def remember(self, service: dict) -> bool:
        """Enregistre l'état d'origine d'un service, sauf s'il l'est déjà. Retourne True si ajouté."""
        if service["name"] in self.entries:
            return False
        if not self.data["created_at"]:
            self.data["created_at"] = datetime.now().isoformat(timespec="seconds")
        self.entries[service["name"]] = {
            "display": service.get("display") or service["name"],
            "start": service["start"],
            "delayed": bool(service.get("delayed")),
            "running": service.get("state") == "running",
            "saved_at": datetime.now().isoformat(timespec="seconds"),
        }
        self.save()
        return True

    def forget(self, name: str) -> None:
        if self.entries.pop(name, None) is not None:
            self.save()

    # ------------------------------------------------------------------ exports
    @staticmethod
    def label(entry: dict) -> str:
        text = START_LABELS.get(entry["start"], str(entry["start"]))
        return text + (" (différé)" if entry["start"] == AUTO and entry.get("delayed") else "")

    def restore_script(self) -> str:
        """Script .cmd qui rétablit les types de démarrage d'origine, même sans Services Manager."""
        lines = [
            "@echo off",
            "rem Services Manager - retablit les types de demarrage d'origine des services.",
            "rem Clic droit > Executer en tant qu'administrateur.",
            f"rem Cree le {datetime.now():%d/%m/%Y %H:%M}.",
            "",
        ]
        for name, entry in sorted(self.entries.items()):
            if entry["start"] == AUTO and entry.get("delayed"):
                value = "delayed-auto"
            else:
                value = START_SC.get(entry["start"])
            if not value:
                continue
            lines.append(f'sc config "{name}" start= {value}')
            if entry.get("running"):
                lines.append(f'sc start "{name}"')
        lines += ["", "echo.", "echo Termine. Appuyez sur une touche pour fermer.", "pause >nul", ""]
        return "\r\n".join(lines)
