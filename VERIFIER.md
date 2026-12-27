# Vérifier que ServicesManager-5.0.0.exe correspond à ces sources

L’exécutable publié sur https://helloptimizer.fr/download/ServiceManager est construit par `build.py` (PyInstaller).
Le même fichier est joint à la [Release v5.0.0](https://github.com/HellOptimizer/services-manager/releases/tag/v5.0.0).
PyInstaller ne produit pas un exe identique octet pour octet d’une compilation à l’autre, mais il embarque le code
compilé de chaque fichier source. `tools/verify_release.py` l’extrait de l’exe publié et le compare au code
compilé à partir des sources.

## Quelles sources utiliser

L’exe publié correspond à l’étiquette `v5.0.0` de ce dépôt :

```
git clone -c core.autocrlf=false https://github.com/HellOptimizer/services-manager.git
cd services-manager
git checkout v5.0.0
```

L’option `-c core.autocrlf=false` compte sous Windows : par défaut, Git y convertit les fins de ligne
à l’extraction, et tous les fichiers de l’interface seraient signalés `DIFFÉRENT`. Sous Linux et macOS, elle ne change rien.

L’archive « Source code » de la Release et l’archive des sources proposée sur https://helloptimizer.fr/code-source
contiennent les mêmes sources.

À la sortie de la version 5.0.0, l’étiquette `v5.0.0` et la branche `main` contiennent les mêmes sources.

## Lancer la vérification

```
pip install "pyinstaller>=6"
python tools/verify_release.py ServicesManager-5.0.0.exe .
```

Prérequis : **Python 3.12** (le bytecode dépend de la version de Python). Le script compare :

- `ServicesManager.py` et les 10 modules de `smcore/` : bytecode, constantes et noms, hors numéros de ligne et chemins ;
- `ui/index.html`, `ui/app.css`, `ui/app.js`, `ui/logo.png`, `ui/fonts/sm-sans.woff2` et `ui/fonts/OFL.txt` : octet par octet.

Résultat attendu : `17 éléments comparés : TOUS IDENTIQUES`.

SHA-256 de l’exe publié : `68e864a47f0bc2e3576566ae1d78878811b36670d8a773f898165c244979f3ef`

## Tests

`tests/test_moteur.py` et `tests/test_controleur.py` vérifient les calculs et les enchaînements avec un faux gestionnaire
de services : aucun service du PC n’est lu ni modifié.

`tests/test_e2e.py` (en administrateur) désactive puis rétablit deux services inoffensifs, RetailDemo et TrkWks,
et vérifie qu’ils reviennent exactement à leur état d’origine. Il écrit son rapport dans `tests/e2e-report.txt`.
Celui de la version 4.0.0 (Windows 11, build 26300 : 31 contrôles, tous réussis) se trouve dans l’étiquette `v4.0.0`.

## Composants tiers présents dans l’exe

Python 3.12 (licence PSF), pywebview (BSD), et le chargeur de PyInstaller (GPL avec exception, qui autorise la diffusion de l’exe).
L’interface s’affiche avec Microsoft Edge WebView2, fourni par Windows.
