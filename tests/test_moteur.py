# -*- coding: utf-8 -*-
"""Tests des calculs (mémoire, matériel, changements), sans toucher à aucun service.
Usage, sous Windows : python tests/test_moteur.py"""
import ctypes
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from smcore import materiel, memoire  # noqa: E402
from smcore.catalog import ENTRIES, is_protected  # noqa: E402
from smcore.services import AUTO, DEMAND, DISABLED, start_label  # noqa: E402
from smcore.suivi import KEPT, Suivi  # noqa: E402


def row(name, start=AUTO, **more):
    return {"name": name, "display": name.upper(), "start": start, "readable": True, "user": False, **more}


class Changements(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="sm-suivi-")

    def visit(self, rows):
        suivi = Suivi(self.folder)
        suivi.load()
        return suivi, suivi.compare(rows, start_label)

    def test_premier_passage_silencieux(self):
        self.assertEqual(self.visit([row("a")])[1], [])

    def test_ajout_suppression_et_demarrage(self):
        self.visit([row("a"), row("b"), row("c", DEMAND)])
        found = self.visit([row("a", DISABLED), row("c", DEMAND), row("d")])[1]
        self.assertEqual([(c["kind"], c["name"]) for c in found], [("start", "a"), ("removed", "b"), ("added", "d")])
        self.assertEqual((found[0]["before"], found[0]["after"]), ("Automatique", "Désactivé"))
        self.assertEqual(self.visit([row("a", DISABLED), row("c", DEMAND), row("d")])[1], [])

    def test_changement_fait_ici_non_signale(self):
        suivi, _ = self.visit([row("a")])
        suivi.note(row("a", DISABLED))
        self.assertEqual(self.visit([row("a", DISABLED)])[1], [])

    def test_bruit_de_windows_ecarte(self):
        self.visit([row("BITS"), row("TrustedInstaller"), row("cdpusersvc_4a1f2", user=True), row("x", None, readable=False)])
        self.assertEqual(self.visit([row("BITS", DEMAND), row("TrustedInstaller", DEMAND), row("cdpusersvc_99b01", user=True)])[1], [])

    def test_fichier_abime_et_historique_borne(self):
        Path(self.folder, "passage.json").write_text('{"format": 1, "services": [1]}', encoding="utf-8")
        self.assertEqual(self.visit([row("a")])[1], [])
        suivi, _ = self.visit([row(f"s{i}") for i in range(KEPT + 20)])
        self.assertEqual(len(suivi.changes), KEPT)
        self.assertEqual(json.loads(Path(self.folder, "passage.json").read_text(encoding="utf-8"))["format"], 1)


class Memoire(unittest.TestCase):
    def test_lecture_de_la_liste_des_processus(self):
        size = ctypes.sizeof(memoire.PROCESS_ENTRY)
        buffer = ctypes.create_string_buffer(size * 4)
        for index, (pid, private) in enumerate([(0, 0), (4, 90_000), (1234, 5_000_000)]):
            entry = memoire.PROCESS_ENTRY.from_buffer(buffer, index * size)
            entry.NextEntryOffset = size if index < 2 else 0
            entry.UniqueProcessId, entry.WorkingSetPrivateSize = pid, private
        self.assertEqual(memoire.parse(buffer), {4: 90_000, 1234: 5_000_000})

    @unittest.skipUnless(ctypes.sizeof(ctypes.c_void_p) == 8, "structure 64 bits")
    def test_position_des_champs(self):
        self.assertEqual(memoire.PROCESS_ENTRY.WorkingSetPrivateSize.offset, 8)
        self.assertEqual(memoire.PROCESS_ENTRY.UniqueProcessId.offset, 80)


class Materiel(unittest.TestCase):
    def test_constats(self):
        found = {"bluetooth": 0, "biometrie": 1, "carte": None, "image": 0, "capteur": 0, "imprimante": 2, "ssd": True,
                 "memoire": 34_200_000_000}
        out = materiel.findings(found)
        self.assertFalse(out["bthserv"]["present"])
        self.assertTrue(out["WbioSrvc"]["present"])
        self.assertNotIn("SCardSvr", out)  # Windows n'a pas répondu : on n'affirme rien
        self.assertEqual(out["SysMain"]["text"], "Disque système : SSD ; 32 Go de mémoire.")

    def test_chaque_constat_vise_un_service_explique(self):
        names = {e.name for e in ENTRIES}
        self.assertLessEqual(set(materiel.LINKS) | {"SysMain"}, names)


class Catalogue(unittest.TestCase):
    def test_aucun_service_explique_n_est_protege(self):
        self.assertEqual([e.name for e in ENTRIES if is_protected(e.name)], [])

    def test_sppsvc_protege(self):
        self.assertTrue(is_protected("sppsvc"))


if __name__ == "__main__":
    unittest.main()
