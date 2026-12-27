# -*- coding: utf-8 -*-
"""Tests du contrôleur avec un faux gestionnaire de services : aucun service du PC n'est lu ni modifié.
Usage, sous Windows : python tests/test_controleur.py   (le vrai test, en administrateur : tests/test_e2e.py)"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["SERVICESMANAGER_DATA_DIR"] = tempfile.mkdtemp(prefix="sm-test-")
import ServicesManager as app  # noqa: E402
from smcore import memoire  # noqa: E402
from smcore import services as svc  # noqa: E402

MEGA = 1024 * 1024


class FauxWindows:
    def __init__(self):
        self.rows = {}
        for name, start, state, pid in (
            ("TrkWks", svc.AUTO, "running", 40), ("PcaSvc", svc.AUTO, "running", 44), ("Fax", svc.DEMAND, "stopped", 0),
            ("Spooler", svc.AUTO, "running", 48), ("RpcSs", svc.AUTO, "running", 4), ("Autre", svc.AUTO, "running", 44),
        ):
            self.rows[name.lower()] = {"name": name, "display": name, "start": start, "delayed": False, "triggered": False,
                                       "state": state, "pid": pid, "canStop": True, "readable": True, "dependencies": []}
        self.refuse = set()

    def install(self):
        svc.list_services = lambda *a: [dict(r) for r in self.rows.values()]
        svc.query = lambda name: dict(self.rows[name.lower()]) if name.lower() in self.rows else None
        svc.set_start, svc.start, svc.stop = self.set_start, self.start, self.stop
        svc.dependents = lambda name: []
        memoire.by_pid = lambda: {4: 9 * MEGA, 40: 2 * MEGA, 44: 12 * MEGA, 48: 7 * MEGA}

    def set_start(self, name, start, delayed=None):
        if name in self.refuse:
            raise svc.ServiceError(5)
        self.rows[name.lower()]["start"] = start

    def start(self, name, timeout=0):
        self.rows[name.lower()]["state"] = "running"
        return "running"

    def stop(self, name, timeout=0):
        self.rows[name.lower()].update(state="stopped", pid=0)
        return "stopped"


class Controleur(unittest.TestCase):
    def setUp(self):
        os.environ["SERVICESMANAGER_DATA_DIR"] = tempfile.mkdtemp(prefix="sm-test-")
        self.windows = FauxWindows()
        self.windows.install()
        self.c = self.launch()

    def launch(self):
        c = app.Controller(admin=True)
        c.survey = lambda: None
        c.task_init()
        self.events = c.drain()
        return c

    def run_task(self, task, *args):
        task(*args)
        return self.c.drain()

    def test_memoire_par_processus(self):
        services = next(e for e in self.events if e["kind"] == "services")
        by_name = {i["name"]: i for i in services["items"]}
        self.assertEqual(services["memory"], 30 * MEGA)  # le processus 44, partagé, n'est compté qu'une fois
        self.assertEqual((by_name["PcaSvc"]["memory"], by_name["PcaSvc"]["shared"]), (12 * MEGA, ["Autre"]))
        self.assertEqual(by_name["Fax"]["memory"], 0)

    def test_desactiver_puis_reactiver(self):
        events = self.run_task(self.c.task_set_enabled, "TrkWks", False)
        self.assertIsNone(next(e for e in events if e["kind"] == "done").get("error"))
        self.assertEqual((self.windows.rows["trkwks"]["start"], self.windows.rows["trkwks"]["state"]), (svc.DISABLED, "stopped"))
        self.assertEqual(self.c.backup.get("TrkWks")["start"], svc.AUTO)
        self.run_task(self.c.task_set_enabled, "TrkWks", True)
        self.assertEqual((self.windows.rows["trkwks"]["start"], self.windows.rows["trkwks"]["state"]), (svc.AUTO, "running"))
        self.assertIsNone(self.c.backup.get("TrkWks"))

    def test_nos_changements_ne_sont_pas_signales(self):
        self.run_task(self.c.task_set_enabled, "TrkWks", False)
        self.run_task(self.c.task_disable_many, ["PcaSvc", "Fax"], "import")
        self.c = self.launch()
        self.assertEqual(self.c.suivi.public()["changes"], [])
        self.run_task(self.c.task_restore_all)
        self.c = self.launch()
        self.assertEqual(self.c.suivi.public()["changes"], [])
        self.assertEqual({k: r["start"] for k, r in self.windows.rows.items()}["pcasvc"], svc.AUTO)

    def test_changements_des_autres_signales(self):
        self.windows.rows["spooler"]["start"] = svc.DEMAND
        del self.windows.rows["autre"]
        self.c = self.launch()
        self.assertEqual({(x["kind"], x["name"]) for x in self.c.suivi.public()["changes"]}, {("start", "spooler"), ("removed", "autre")})

    def test_lecture_impossible_ne_signale_aucune_disparition(self):
        def refuse(*a):
            raise svc.ServiceError(5)
        svc.list_services = refuse
        self.c = self.launch()
        self.assertEqual(self.c.suivi.public()["changes"], [])
        self.assertTrue(any(e["kind"] == "ready" for e in self.events))
        self.windows.install()
        self.assertEqual(self.launch().suivi.public()["changes"], [])

    def test_dependances_directes_et_indirectes(self):
        self.windows.rows["spooler"]["dependencies"] = ["RPCSS"]
        self.windows.rows["fax"]["dependencies"] = ["Spooler"]
        self.windows.rows["cdpusersvc_4a1f2"] = {**self.windows.rows["autre"], "name": "CDPUserSvc_4a1f2", "user": True, "dependencies": ["RpcSs"]}
        self.c = self.launch()
        details = app.Api(self.c).details("RpcSs")
        self.assertEqual([(d["name"], d["running"]) for d in details["dependents"]], [("Spooler", True), ("Fax", False)])
        self.assertEqual([n["name"] for n in app.Api(self.c).details("Spooler")["needs"]], ["RpcSs"])
        self.assertFalse(app.Api(self.c).details("Inconnu")["ok"])

    def test_service_protege_refuse(self):
        events = self.run_task(self.c.task_control, "RpcSs", "stop")
        self.assertIn("indispensable", next(e for e in events if e["kind"] == "done")["error"])
        self.assertEqual(self.windows.rows["rpcss"]["state"], "running")

    def test_refus_de_windows(self):
        self.windows.refuse.add("TrkWks")
        events = self.run_task(self.c.task_set_enabled, "TrkWks", False)
        self.assertIn("accès refusé", next(e for e in events if e["kind"] == "done")["error"])
        self.assertEqual(self.windows.rows["trkwks"]["start"], svc.AUTO)


if __name__ == "__main__":
    unittest.main()
