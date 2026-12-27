# -*- coding: utf-8 -*-
"""Ce qui a changé dans les services depuis le dernier passage, hors de Services Manager : services ajoutés par un
logiciel, services supprimés, types de démarrage modifiés. Le relevé est un fichier de plus à côté de la sauvegarde ;
rien n'est écrit dans Windows."""
from __future__ import annotations

import json
import os
import re
import threading
from datetime import datetime

FORMAT = 1
KEPT = 60  # changements gardés dans l'historique
# Windows fait passer ces deux services d'automatique à manuel, et inversement, à chaque mise à jour
RESTLESS = {"trustedinstaller", "bits"}
SESSION_SUFFIX = re.compile(r"_[0-9a-f]{4,}$")  # « CDPUserSvc_4a1f2 » : une copie par session, au nom changeant


def is_session_copy(name: str) -> bool:
    return bool(SESSION_SUFFIX.search(name.lower()))


def _picture(rows: list[dict]) -> dict:
    """{nom en minuscules : [nom affiché, démarrage]} des services comparables d'un passage à l'autre."""
    out = {}
    for row in rows:
        key = row["name"].lower()
        if key in RESTLESS or not row.get("readable") or (row.get("user") and is_session_copy(key)):
            continue
        out[key] = [row.get("display") or row["name"], row.get("start")]
    return out


class Suivi:
    def __init__(self, root: str):
        self.path = os.path.join(root, "passage.json")
        self.lock = threading.RLock()
        self.picture = None  # dernier état connu ; None au tout premier lancement
        self.seen_at = ""
        self.changes = []
        self.latest = {"since": "", "changes": []}  # écart constaté au lancement

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                data = json.load(handle)
            if data["format"] != FORMAT:
                raise ValueError("format inattendu")
            self.picture = {str(k): [str(v[0]), v[1]] for k, v in data["services"].items()}
            self.seen_at = str(data.get("seen_at") or "")
            self.changes = [c for c in data.get("changes") or [] if isinstance(c, dict)][-KEPT:]
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
            self.picture, self.seen_at, self.changes = None, "", []

    def save(self):
        with self.lock:
            data = {"format": FORMAT, "seen_at": self.seen_at, "services": self.picture, "changes": self.changes[-KEPT:]}
            temporary = self.path + ".tmp"
            with open(temporary, "w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False)
            os.replace(temporary, self.path)

    def compare(self, rows: list[dict], label) -> list[dict]:
        """Au lancement : écart avec le passage précédent, puis l'état actuel devient la référence."""
        with self.lock:
            now, before = _picture(rows), self.picture
            stamp = datetime.now().isoformat(timespec="seconds")
            found = []
            if before is not None:
                for key in sorted(now.keys() | before.keys(), key=lambda k: (now.get(k) or before[k])[0].casefold()):
                    old, new = before.get(key), now.get(key)
                    if old is None:
                        found.append({"kind": "added", "name": key, "display": new[0], "after": label(new[1])})
                    elif new is None:
                        found.append({"kind": "removed", "name": key, "display": old[0], "before": label(old[1])})
                    elif old[1] != new[1]:
                        found.append({"kind": "start", "name": key, "display": new[0], "before": label(old[1]),
                                      "after": label(new[1])})
            self.latest = {"since": self.seen_at, "changes": found}
            self.changes = (self.changes + [{**c, "at": stamp} for c in found])[-KEPT:]
            self.picture, self.seen_at = now, stamp
            self.save()
            return found

    def note(self, row: dict):
        """Un changement fait par Services Manager : il fait partie de la référence, il ne sera pas signalé."""
        with self.lock:
            if self.picture is not None:
                self.picture.update(_picture([row]))
                self.save()

    def public(self) -> dict:
        return {"since": self.latest["since"], "changes": self.latest["changes"], "history": list(reversed(self.changes))}
