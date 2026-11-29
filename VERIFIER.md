# Vérifier que ServicesManager-4.0.0.exe correspond à ces sources

L'exécutable publié sur https://helloptimizer.fr/download/ServiceManager est construit par `build.py` (PyInstaller).
Le même fichier est joint à la [Release v4.0.0](https://github.com/HellOptimizer/services-manager/releases/tag/v4.0.0).
PyInstaller ne produit pas un exe identique octet pour octet d'une compilation à l'autre, mais il embarque le code
compilé de chaque fichier source. `tools/verify_release.py` l'extrait de l'exe publié et le compare au code
compilé à partir des sources.

## Quelles sources utiliser

L'exe publié correspond à l'étiquette `v4.0.0` de ce dépôt :

```
git clone -c core.autocrlf=false https://github.com/HellOptimizer/services-manager.git
cd services-manager
git checkout v4.0.0
python -c "from pathlib import Path; p = Path('ui/app.js'); p.write_bytes(p.read_bytes().replace(b'\n', b'\r\n'))"
```

La dernière commande s'explique ainsi : l'exe embarque `ui/app.js` avec des fins de ligne Windows (CRLF),
alors que le dépôt enregistre ce fichier avec des fins de ligne LF. Sans cette conversion, `ui/app.js` est signalé
`DIFFÉRENT` alors que seules ses fins de ligne changent. Les autres fichiers de l'interface sont en LF dans l'exe
comme dans le dépôt.

L'option `-c core.autocrlf=false` compte sous Windows : par défaut, Git y convertit les fins de ligne
à l'extraction, et tous les fichiers de l'interface seraient signalés `DIFFÉRENT`. Sous Linux et macOS, elle ne change rien.

L'archive des sources proposée sur https://helloptimizer.fr/code-source contient les fichiers exactement tels qu'ils
ont servi à la compilation : la vérification y réussit sans conversion. L'archive « Source code » de la Release
contient les fichiers du dépôt : appliquez-lui la même conversion de `ui/app.js`.

La branche `main` contient le même code remis en forme (indentation, guillemets, retours à la ligne),
sans changement de comportement. Comme la vérification compare les fichiers de l'interface octet par octet, elle ne réussit
que sur l'étiquette `v4.0.0`. `git diff v4.0.0 main` montre les différences.

## Lancer la vérification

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
et vérifie qu'ils reviennent exactement à leur état d'origine. Il écrit son rapport dans `tests/e2e-report.txt`.
Le rapport de la version publiée (Windows 11, build 26300 : 31 contrôles, tous réussis) se trouve dans l'étiquette `v4.0.0`.

## Composants tiers présents dans l'exe

Python 3.12 (licence PSF), pywebview (BSD), et le chargeur de PyInstaller (GPL avec exception, qui autorise la diffusion de l'exe).
L'interface s'affiche avec Microsoft Edge WebView2, fourni par Windows.
