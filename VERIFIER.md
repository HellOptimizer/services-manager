# Vérifier que ServicesManager-4.0.0.exe correspond à ces sources

L'exécutable publié sur https://helloptimizer.fr/download/ServiceManager est construit par `build.py` (PyInstaller).
PyInstaller ne produit pas un exe identique octet pour octet d'une compilation à l'autre, mais il embarque le code
compilé de chaque fichier source. `tools/verify_release.py` l'extrait de l'exe publié et le compare au code
compilé à partir de ce dossier.

```
pip install "pyinstaller>=6"
python tools/verify_release.py ServicesManager-4.0.0.exe .
```

Prérequis : **Python 3.12** (le bytecode dépend de la version de Python). Le script compare :

- `ServicesManager.py` et les 5 modules de `smcore/` : bytecode, constantes et noms, hors numéros de ligne et chemins ;
- `ui/index.html`, `ui/app.css`, `ui/app.js`, `ui/logo.png` : octet par octet.

Résultat attendu : `10 éléments comparés : TOUS IDENTIQUES`.

SHA-256 de l'exe publié : `922612377f5f339b26cc1f8a5dfed58fcde98ca0d1ba9ea881f293b8ab79e9b9`

## Test réel

`tests/test_e2e.py` (en administrateur) désactive puis rétablit deux services inoffensifs, RetailDemo et TrkWks,
et vérifie qu'ils reviennent exactement à leur état d'origine. `tests/e2e-report.txt` est le rapport du 25 novembre 2026
sur Windows 11 (build 26300) : 31 contrôles, tous réussis.

## Composants tiers présents dans l'exe

Python 3.12 (licence PSF), pywebview (BSD), et le chargeur de PyInstaller (GPL avec exception, qui autorise la diffusion de l'exe).
L'interface s'affiche avec Microsoft Edge WebView2, fourni par Windows.
