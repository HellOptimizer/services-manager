# Services Manager

Services Manager explique les services Windows un par un et vous laisse décider lesquels couper. Pour chacun des 44 services qu’il connaît, il dit à quoi il sert, ce que vous perdez en le désactivant et dans quel cas c’est sans regret. Il n’y a pas de profil tout fait : c’est vous qui choisissez, et chaque changement se rétablit en un clic. Il marche sous Windows 10 et 11.

![Services Manager 4.1.0, l’accueil](docs/accueil.webp)

*L’accueil sur mon PC.*

## Télécharger

Prenez l’exe de la [dernière Release](https://github.com/HellOptimizer/services-manager/releases/latest) ou celui de la [page du site](https://helloptimizer.fr/download/ServiceManager), c’est le même fichier. Il n’y a rien à installer : il se lance tel quel et demande les droits administrateur.

L’exe n’est pas signé, donc SmartScreen affiche un avertissement au premier lancement (« Informations complémentaires », puis « Exécuter quand même »). Si vous voulez vérifier avant de le lancer, [VERIFIER.md](VERIFIER.md) explique comment le comparer aux sources de ce dépôt.

L’interface s’affiche avec WebView2, déjà présent sur un Windows 10 ou 11 à jour.

## Ce qu’il fait

Les services expliqués sont rangés en 6 catégories : Jeux et Xbox, Confidentialité, Réseau et partage, Impression, Matériel, Performances. Chacun a son interrupteur et une étiquette, « Sans risque » ou « À vérifier ». Pour les seconds, Services Manager demande une confirmation avant de les couper.

La page **Tous les services** montre la liste complète du PC, avec une recherche et des filtres (en cours, arrêtés, désactivés). Vous pouvez y démarrer, arrêter ou redémarrer un service sans toucher à son type de démarrage. Les services dont Windows ne peut pas se passer (RPC, journal d’événements, pare-feu, Windows Update, Defender…) n’apparaissent jamais dans les catégories et restent verrouillés ici.

La page **Sauvegarde** garde la trace de tout ce que vous avez changé :

- chaque service modifié avec son réglage d’origine, **Rétablir** service par service, ou **Tout rétablir** ;
- un script `.cmd` qui remet tout en place, même sans le logiciel ;
- l’export de l’état de tous les services en JSON, et l’historique ;
- **Importer**, qui relit un état exporté (après une réinstallation de Windows ou sur un autre PC) et propose de couper les mêmes services expliqués. Les services « À vérifier » restent à cocher, et les services protégés ne sont jamais touchés.

Si une mise à jour de Windows ou un autre logiciel remet en route un service que vous aviez désactivé, un bandeau le signale sur l’accueil et dans la sauvegarde, avec **Désactiver de nouveau**.

Les deux seules actions groupées (l’import, et le bandeau ci-dessus) reprennent vos propres choix, et elles affichent la liste avant de modifier quoi que ce soit.

La page **À propos** propose **Rechercher une mise à jour**. Rien ne part tant que vous ne cliquez pas : c’est une requête à l’API publique de GitHub, et aucune information sur votre PC n’est envoyée.

## Ce qui se passe quand vous coupez un service

1. Le type de démarrage d’origine (démarrage différé compris) et l’état du service sont sauvegardés.
2. Le service passe en « Désactivé » et s’arrête. S’il ne peut pas s’arrêter tout de suite, parce qu’un autre service en dépend, il ne redémarrera plus avec Windows.
3. Quand vous le réactivez, le réglage d’origine revient et le service redémarre s’il tournait. S’il n’y a pas de sauvegarde (service coupé par un autre outil), Services Manager remet le réglage par défaut de Windows noté dans son catalogue.

La sauvegarde est dans `%APPDATA%\Hell Optimizer\ServicesManager\sauvegarde.json`, et les journaux dans le dossier `journaux\` juste à côté.

## Lancer depuis les sources

Il faut Python 3.12, sous Windows :

```
pip install -r requirements.txt
python ServicesManager.py
```

Il se relance tout seul en administrateur. Avec `--no-elevate`, il s’ouvre sans les droits, en consultation seulement ; `--debug` ajoute les outils de développement.

Pour construire l’exe, `python build.py` le crée dans `dist\ServicesManager.exe`.

## Où est quoi

- `ServicesManager.py` : la fenêtre et la file de travail, qui passe les modifications une par une.
- `smcore/services.py` : l’accès aux services par l’API de Windows (advapi32), pour la liste, la configuration, le démarrage et l’arrêt. Ni `sc.exe` ni `net.exe`.
- `smcore/catalog.py` : les 44 services expliqués, leur niveau de prudence, leur réglage par défaut, et la liste des services protégés.
- `smcore/backup.py` : la sauvegarde des réglages d’origine et le script `.cmd` de rétablissement.
- `smcore/partage.py`, `smcore/miseajour.py` et `smcore/system.py` : l’import d’un état exporté, la recherche de mise à jour, les droits et le thème.
- `ui/` : l’interface, en HTML, CSS et JavaScript (la même base que RegTweaker).
- `tests/test_e2e.py` : un vrai test, en administrateur, sur deux services inoffensifs, qui remet tout dans l’état d’origine à la fin.
- `tests/ui_preview.py` : ouvre l’interface avec les vraies données du PC, sans rien modifier.
- `tools/verify_release.py` : la vérification décrite dans [VERIFIER.md](VERIFIER.md).

## Un problème, une idée ?

Ouvrez une issue ici, ou écrivez-moi depuis [helloptimizer.fr/contact](https://helloptimizer.fr/contact).

## Licence

MIT, voir [LICENSE](LICENSE). Vous pouvez lire le code, le modifier et le réutiliser, y compris dans un projet commercial, tant que la mention de copyright reste. Le logiciel est fourni tel quel, sans garantie.

## Soutenir

Services Manager est gratuit, sans publicité, et il ne collecte rien. S’il vous a rendu service, un don sur [Ko-fi](https://ko-fi.com/helloptimizer) (carte bancaire ou soutien mensuel) ou par [PayPal](https://paypal.me/HellOptimizerFR) m’aide à continuer. Avec ou sans don, tout reste gratuit.
