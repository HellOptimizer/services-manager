# Vérifier que ServicesManager-4.1.0.exe correspond à ces sources

L’exécutable publié sur https://helloptimizer.fr/download/ServiceManager est construit par `build.py` (PyInstaller).
Le même fichier est joint à la [Release v4.1.0](https://github.com/HellOptimizer/services-manager/releases/tag/v4.1.0).
PyInstaller ne produit pas un exe identique octet pour octet d’une compilation à l’autre, mais il embarque le code
compilé de chaque fichier source. `tools/verify_release.py` l’extrait de l’exe publié et le compare au code
compilé à partir des sources.

## Quelles sources utiliser

L’exe publié correspond à l’étiquette `v4.1.0` de ce dépôt :

```
git clone -c core.autocrlf=false https://github.com/HellOptimizer/services-manager.git
cd services-manager
git checkout v4.1.0
```

L’option `-c core.autocrlf=false` compte sous Windows : par défaut, Git y convertit les fins de ligne
à l’extraction, et tous les fichiers de l’interface seraient signalés `DIFFÉRENT`. Sous Linux et macOS, elle ne change rien.

L’archive « Source code » de la Release et l’archive des sources proposée sur https://helloptimizer.fr/code-source
contiennent les mêmes sources.

Depuis la version 4.1.0, seuls le README, ce fichier et une capture ont changé sur la branche `main` : le code est le même
que sur l’étiquette `v4.1.0`.

## Lancer la vérification

```
pip install "pyinstaller>=6"
python tools/verify_release.py ServicesManager-4.1.0.exe .
```

Prérequis : **Python 3.12** (le bytecode dépend de la version de Python). Le script compare :

- `ServicesManager.py` et les 7 modules de `smcore/` : bytecode, constantes et noms, hors numéros de ligne et chemins ;
- `ui/index.html`, `ui/app.css`, `ui/app.js`, `ui/logo.png` : octet par octet.

Résultat attendu : `12 éléments comparés : TOUS IDENTIQUES`.

SHA-256 de l’exe publié : `a00ae26f76a9ca166389b68e46020c6752bb818ed6739db731a49cbb1e13ce17`

## Test réel

`tests/test_e2e.py` (en administrateur) désactive puis rétablit deux services inoffensifs, RetailDemo et TrkWks,
et vérifie qu’ils reviennent exactement à leur état d’origine. Il écrit son rapport dans `tests/e2e-report.txt`.
Celui de la version 4.0.0 (Windows 11, build 26300 : 31 contrôles, tous réussis) se trouve dans l’étiquette `v4.0.0`.

## Composants tiers présents dans l’exe

Python 3.12 (licence PSF), pywebview (BSD), et le chargeur de PyInstaller (GPL avec exception, qui autorise la diffusion de l’exe).
L’interface s’affiche avec Microsoft Edge WebView2, fourni par Windows.
