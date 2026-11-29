# -*- coding: utf-8 -*-
"""Test de bout en bout, EN ADMINISTRATEUR, sur deux services inoffensifs :
  * RetailDemo (mode démonstration en magasin, « Manuel », arrêté) ;
  * TrkWks (suivi des liens distribués, « Automatique », en cours d'exécution).
Le test passe par le contrôleur de l'application (mêmes fonctions que les interrupteurs), puis vérifie que chaque
service revient EXACTEMENT à son état d'origine (type de démarrage, démarrage différé, exécution).
Quoi qu'il arrive, l'état d'origine relevé au début est remis de force à la fin.
Usage (invite administrateur) : python tests/test_e2e.py <fichier de rapport>"""
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["SERVICESMANAGER_DATA_DIR"] = tempfile.mkdtemp(prefix="sm-e2e-")  # sauvegarde de test isolée

import ServicesManager as app  # noqa: E402
from smcore import services as svc  # noqa: E402

report = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "tests" / "e2e-report.txt")
lines, failures = [], []
TARGETS = ["RetailDemo", "TrkWks"]


def say(text):
    lines.append(text)
    print(text, flush=True)


def check(label, condition):
    say(("  OK    " if condition else "  ÉCHEC ") + label)
    if not condition:
        failures.append(label)


def snapshot(name):
    q = svc.query(name)
    return {"start": q["start"], "delayed": q["delayed"], "running": q["state"] == "running"}


def run(controller, task, *args):
    task(*args)
    return controller.drain()


originals = {}
try:
    say(
        f"Services Manager — test de bout en bout ({time.strftime('%d/%m/%Y %H:%M')}), administrateur : {app.is_admin()}"
    )
    assert app.is_admin(), "ce test doit être lancé en administrateur"
    for name in TARGETS:
        originals[name] = snapshot(name)
        say(f"État d'origine de {name} : {originals[name]}")
    c = app.Controller(admin=True)
    c.task_init()
    c.drain()

    for name in TARGETS:
        before = originals[name]
        say(f"\n— {name} : désactivation par l'interrupteur")
        events = run(c, c.task_set_enabled, name, False)
        done = [e for e in events if e["kind"] == "done"]
        check("événement de fin sans erreur", bool(done) and not done[-1].get("error"))
        now = snapshot(name)
        check("type de démarrage = Désactivé", now["start"] == svc.DISABLED)
        check("service arrêté", not now["running"])
        saved = c.backup.get(name)
        check("réglage d'origine sauvegardé (démarrage)", bool(saved) and saved["start"] == before["start"])
        check("réglage d'origine sauvegardé (exécution)", bool(saved) and saved["running"] == before["running"])
        check(
            "sauvegarde écrite sur disque",
            os.path.exists(c.backup.path) and name in Path(c.backup.path).read_text(encoding="utf-8"),
        )
        script = c.backup.restore_script()
        check("script de rétablissement : ligne sc config", f'sc config "{name}" start=' in script)

        say(f"— {name} : réactivation par l'interrupteur")
        events = run(c, c.task_set_enabled, name, True)
        done = [e for e in events if e["kind"] == "done"]
        check("événement de fin sans erreur", bool(done) and not done[-1].get("error"))
        after = snapshot(name)
        check(f"état identique à l'origine {before} → {after}", after == before)
        check("entrée retirée de la sauvegarde", c.backup.get(name) is None)

    say("\n— RetailDemo désactivé par un autre outil (aucune sauvegarde) puis réactivé")
    svc.set_start("RetailDemo", svc.DISABLED)
    c.refresh_one("RetailDemo")
    run(c, c.task_set_enabled, "RetailDemo", True)
    check("valeur par défaut de Windows rétablie (Manuel)", snapshot("RetailDemo")["start"] == svc.DEMAND)
    check("historique : origine indiquée", any("valeur par défaut de Windows" in h["text"] for h in c.history))

    say("\n— TrkWks : Tout rétablir après désactivation")
    run(c, c.task_set_enabled, "TrkWks", False)
    check("désactivé", snapshot("TrkWks")["start"] == svc.DISABLED)
    events = run(c, c.task_restore_all)
    result = [e for e in events if e["kind"] == "result"]
    check(
        "Tout rétablir : 1 service rétabli, 0 échec",
        bool(result) and result[-1]["ok"] == 1 and result[-1]["failed"] == 0,
    )
    check("TrkWks identique à l'origine", snapshot("TrkWks") == originals["TrkWks"])

    say("\n— TrkWks : Arrêter puis Démarrer (sans changer le démarrage)")
    run(c, c.task_control, "TrkWks", "stop")
    s = snapshot("TrkWks")
    check("arrêté, démarrage inchangé", not s["running"] and s["start"] == originals["TrkWks"]["start"])
    run(c, c.task_control, "TrkWks", "start")
    check("redémarré, identique à l'origine", snapshot("TrkWks") == originals["TrkWks"])

    say("\n— Service indispensable : refus")
    events = run(c, c.task_control, "RpcSs", "stop")
    done = [e for e in events if e["kind"] == "done"]
    check("RpcSs : arrêt refusé par Services Manager", bool(done) and "indispensable" in (done[-1].get("error") or ""))
    check("RpcSs toujours en cours", svc.query("RpcSs")["state"] == "running")
except Exception:
    failures.append("exception")
    say(traceback.format_exc())
finally:
    say("\nRemise de l'état d'origine (contrôle final) :")
    for name, before in originals.items():
        try:
            if snapshot(name) != before:
                svc.set_start(name, before["start"], before["delayed"] if before["start"] == svc.AUTO else None)
                if before["running"]:
                    svc.start(name)
                elif svc.query(name)["state"] == "running":
                    svc.stop(name)
            final = snapshot(name)
            say(f"  {name} : {final} {'= origine' if final == before else '≠ ORIGINE'}")
            if final != before:
                failures.append(f"{name} non remis à l'origine")
        except Exception as error:
            failures.append(f"{name} : {error}")
            say(f"  {name} : ERREUR {error}")
    say(f"\nRésultat : {'TOUT EST BON' if not failures else f'{len(failures)} ÉCHEC(S) : {failures}'}")
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
sys.exit(0 if not failures else 1)
