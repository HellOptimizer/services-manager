# Services Manager 4.0 — HellOptimizer.fr

Services Manager explique les services Windows simplement et permet de désactiver, un par un, ceux dont vous n'avez pas besoin. Chaque modification est sauvegardée et se rétablit en un clic.

- Page publique : https://helloptimizer.fr/download/ServiceManager
- Fiche détaillée : https://helloptimizer.fr/software/pack-details-2
- Version publiée : [Release v4.1.0](https://github.com/HellOptimizer/services-manager/releases/tag/v4.1.0), exécutable identique à celui du site (voir `VERIFIER.md`)

## Utilisation

| Méthode | Commande |
|---|---|
| Exécutable (recommandé) | `ServicesManager-4.1.0.exe` téléchargé sur le site, ou `dist\ServicesManager.exe` après `python build.py` : il demande lui-même les droits administrateur |
| Depuis les sources | `python ServicesManager.py` (relance automatique en administrateur) |
| Sans élévation | `python ServicesManager.py --no-elevate` (mode limité : consultation seulement) |
| Outils de développement | `python ServicesManager.py --no-elevate --debug` |

- **Accueil** : l'état des services expliqués présents sur le PC et l'accès aux catégories.
- **Services expliqués** (6 catégories, 44 services) : pour chacun, à quoi il sert, ce que vous perdez en le désactivant et dans quel cas c'est sans regret. Un interrupteur par service, avec une étiquette « Sans risque » ou « À vérifier » ; ces derniers demandent une confirmation.
- **Tous les services** : la liste complète du PC, avec recherche et filtres (en cours, arrêtés, désactivés), pour démarrer, arrêter ou redémarrer un service sans changer son type de démarrage.
- **Sauvegarde** : les services modifiés avec leur réglage d'origine, **Rétablir** service par service, **Tout rétablir**, un script `.cmd` de rétablissement utilisable sans le logiciel, l'export de l'état de tous les services en JSON et l'historique. **Importer** relit un état exporté (après une réinstallation de Windows ou sur un autre PC) et propose de désactiver les mêmes services expliqués ; les services « À vérifier » restent à cocher et les services protégés ne sont jamais touchés.
- **Services réactivés sans vous** : si une mise à jour de Windows ou un autre logiciel remet en service un service que vous aviez désactivé, un bandeau le signale sur l'accueil et dans la sauvegarde, avec **Désactiver de nouveau**.
- **À propos** : version, licence, liens, et **Rechercher une mise à jour**. La recherche n'a lieu que sur demande : une requête à l'API publique de GitHub, sans rien envoyer sur le PC.

Il n'y a pas de profil tout fait : vous décidez service par service. Les deux seules actions groupées reprennent vos propres choix (un état que vous avez exporté, ou les services que vous aviez désactivés) et affichent la liste avant de modifier quoi que ce soit.

## Fonctionnement d'un interrupteur

1. **Désactiver** : le type de démarrage d'origine (avec le démarrage différé) et l'état d'exécution sont sauvegardés, puis le service passe en « Désactivé » et s'arrête. S'il ne peut pas s'arrêter tout de suite (un autre service en dépend), il ne redémarrera plus avec Windows.
2. **Réactiver** : le réglage d'origine est rétabli et le service redémarre s'il tournait. Si aucune sauvegarde n'existe (service désactivé par un autre outil), Services Manager rétablit le réglage par défaut de Windows indiqué dans le catalogue.
3. **Tout rétablir** : chaque service modifié revient à son réglage d'origine.

Les services indispensables à Windows (RPC, journal d'événements, pare-feu, Windows Update, Defender…) ne sont jamais proposés et restent verrouillés dans « Tous les services ».

## Architecture

| Élément | Rôle |
|---|---|
| `ServicesManager.py` | Contrôleur (file de travail unique pour les modifications) et API exposée à l'interface |
| `smcore/services.py` | Accès aux services par l'API Windows (advapi32) : liste, configuration, démarrage, arrêt. Ni `sc.exe` ni `net.exe` |
| `smcore/catalog.py` | Les 44 services expliqués, leur niveau de prudence, leur réglage par défaut, et la liste des services protégés |
| `smcore/backup.py` | Sauvegarde des réglages d'origine et script de rétablissement `.cmd` |
| `smcore/system.py` | Droits administrateur, relance avec élévation, version et thème de Windows |
| `smcore/partage.py` | Lecture d'un état exporté (« Exporter l'état ») pour l'importer |
| `smcore/miseajour.py` | Recherche de mise à jour à la demande (dernière version publiée sur GitHub) |
| `ui/` | Interface HTML/CSS/JS (même base que RegTweaker) |
| `tools/make_logo.py`, `assets/` | Logo vectoriel et icône multi-tailles |
| `tests/test_e2e.py` | Test réel en administrateur sur deux services inoffensifs, avec retour à l'état d'origine |
| `tests/ui_preview.py` | Aperçu de l'interface avec les vraies données du PC, sans rien modifier |
| `tools/verify_release.py` | Vérifie que l'exe publié correspond à ces sources (voir `VERIFIER.md`) |

Fichiers de l'utilisateur : `%APPDATA%\Hell Optimizer\ServicesManager\sauvegarde.json` pour la sauvegarde et `…\journaux\` pour les journaux.

## Construire l'exécutable

```
pip install -r requirements.txt
python build.py
```

> L'exécutable n'est pas signé, donc SmartScreen avertit au premier lancement.

## Licence

Code publié sous **licence MIT** (fichier `LICENSE`) : vous pouvez le lire, le compiler, le modifier et le réutiliser,
y compris dans un projet commercial, à condition de conserver la mention de copyright. Le logiciel est fourni tel quel, sans garantie.

## Soutenir le projet

Le logiciel est gratuit, sans publicité ni collecte de données. S’il vous rend service, vous pouvez soutenir
son développement sur [Ko-fi](https://ko-fi.com/helloptimizer) (carte bancaire ou soutien mensuel)
ou par [PayPal](https://paypal.me/HellOptimizerFR). Tout reste gratuit, avec ou sans don.
