# -*- coding: utf-8 -*-
"""Relecture d'un état exporté par Services Manager (bouton « Exporter l'état »), pour retrouver ses choix après une
réinstallation de Windows ou sur un autre PC. Seuls les services expliqués du catalogue en sont repris."""
from __future__ import annotations

import json


def read_export(path: str) -> dict:
    """{nom du service en minuscules : type de démarrage exporté}. ValueError avec un message lisible si le fichier
    n'est pas un export de Services Manager."""
    try:
        with open(path, encoding="utf-8-sig") as handle:
            data = json.load(handle)
    except (OSError, UnicodeDecodeError) as error:
        raise ValueError(f"Fichier illisible : {error}") from None
    except json.JSONDecodeError:
        raise ValueError("Ce fichier n'est pas un export de Services Manager (contenu JSON invalide).") from None
    if not isinstance(data, dict) or not str(data.get("app", "")).startswith("Services Manager"):
        raise ValueError("Ce fichier n'est pas un export de Services Manager.")
    rows = data.get("services")
    if not isinstance(rows, list):
        raise ValueError("Le fichier ne contient aucune liste de services.")
    states = {}
    for row in rows:
        if isinstance(row, dict) and isinstance(row.get("name"), str) and isinstance(row.get("start"), int):
            states[row["name"].lower()] = row["start"]
    if not states:
        raise ValueError("Le fichier ne contient aucun service lisible.")
    return states
