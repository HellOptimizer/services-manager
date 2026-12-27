# Services Manager

Services Manager explique les services Windows un par un et vous laisse décider lesquels couper. Pour chacun des 44 services qu’il connaît, il dit à quoi il sert, ce que vous perdez en le désactivant et dans quel cas c’est sans regret. Il n’y a pas de profil tout fait : c’est vous qui choisissez, et chaque changement se rétablit en un clic. Il est testé sous Windows 11 26H2 ; Windows 10 est visé, sans essai publié.

![Services Manager 5.0.0, l’accueil](docs/accueil.webp)

*L’accueil sur mon PC : la surface de chaque bloc est la mémoire que le service utilise. En ambre, ceux que vous pouvez désactiver.*

## Télécharger

Prenez l’exe de la [dernière Release](https://github.com/HellOptimizer/services-manager/releases/latest) ou celui de la [page du site](https://helloptimizer.fr/download/ServiceManager), c’est le même fichier. Il n’y a rien à installer : il se lance tel quel et demande les droits administrateur.

L’exe n’est pas signé, donc SmartScreen affiche un avertissement au premier lancement (« Informations complémentaires », puis « Exécuter quand même »). Si vous voulez vérifier avant de le lancer, [VERIFIER.md](VERIFIER.md) explique comment le comparer aux sources de ce dépôt.

L’interface s’affiche avec WebView2, déjà présent sur un Windows 10 ou 11 à jour. Elle suit le thème clair ou sombre de Windows, et tout se fait aussi au clavier.

## Ce qu’il fait

L’**accueil** est une carte de la mémoire. Un bloc par processus de service en cours, d’une surface égale à la mémoire vive qu’il occupe (la plage de travail privée, le chiffre du Gestionnaire des tâches). Quand Windows range plusieurs services dans le même processus, ils partagent un bloc : leur mémoire n’est ni répartie au hasard, ni comptée deux fois. Les plus petits sont réunis dans un seul bloc.

![Services Manager 5.0.0, la fiche d’un service](docs/fiche.webp)

La page **Services expliqués** met la liste à gauche et la fiche à droite : à quoi sert le service, ce que vous perdez, dans quel cas le couper, la mémoire qu’il utilise, les services qui ont besoin de lui et ceux dont il a besoin.

La fiche dit aussi ce que **ce PC** possède. Services Manager regarde, sans rien modifier, s’il y a du Bluetooth, un lecteur d’empreintes ou une caméra Windows Hello, un lecteur de carte à puce, un scanner, des capteurs, une imprimante, et si le disque système est un SSD. Le filtre **Sans matériel ici** réunit les services qui n’ont rien à gérer. C’est un constat, pas une consigne : un appareil absent aujourd’hui peut être branché demain.

Les services expliqués sont rangés en 6 catégories : Jeux et Xbox, Confidentialité, Réseau et partage, Impression, Matériel, Performances. Chacun a son interrupteur et une étiquette, « Sans risque » ou « À vérifier ». Pour les seconds, et pour tout service dont un autre dépend en ce moment, Services Manager demande une confirmation avant de couper.

La page **Tous les services** montre la liste complète du PC, avec une recherche (Ctrl + F), des filtres (en cours, arrêtés, désactivés) et un tri par nom ou par mémoire. Vous pouvez y démarrer, arrêter ou redémarrer un service sans toucher à son type de démarrage. Les services dont Windows ne peut pas se passer (RPC, journal d’événements, pare-feu, Windows Update, Defender…) n’apparaissent jamais dans les catégories et restent verrouillés ici.

La page **Sauvegarde** garde la trace de tout ce que vous avez changé :

- chaque service modifié avec son réglage d’origine, **Rétablir** service par service, ou **Tout rétablir** ;
- un script `.cmd` qui remet tout en place, même sans le logiciel ;
- l’export de l’état de tous les services en JSON, et l’historique ;
- **Importer**, qui relit un état exporté (après une réinstallation de Windows ou sur un autre PC) et propose de couper les mêmes services expliqués. Les services « À vérifier » restent à cocher, et les services protégés ne sont jamais touchés.

Si une mise à jour de Windows ou un autre logiciel remet en route un service que vous aviez désactivé, un bandeau le signale sur l’accueil et dans la sauvegarde, avec **Désactiver de nouveau**.

À chaque lancement, Services Manager compare aussi la liste des services avec celle de votre dernier passage. Un logiciel qui a installé un service, un service supprimé, un type de démarrage changé : l’accueil le signale, et la page Sauvegarde en garde l’historique dans **Changements faits par d’autres**. Vos propres modifications n’y figurent pas. BITS et TrustedInstaller sont écartés : Windows change leur démarrage sans arrêt.

Les deux seules actions groupées (l’import, et le bandeau ci-dessus) reprennent vos propres choix, et elles affichent la liste avant de modifier quoi que ce soit.

La page **À propos** propose **Rechercher une mise à jour**. Rien ne part tant que vous ne cliquez pas : c’est une requête à l’API publique de GitHub, et aucune information sur votre PC n’est envoyée.

## Ce qui se passe quand vous coupez un service

1. Le type de démarrage d’origine (démarrage différé compris) et l’état du service sont sauvegardés.
2. Le service passe en « Désactivé » et s’arrête. S’il ne peut pas s’arrêter tout de suite, parce qu’un autre service en dépend, il ne redémarrera plus avec Windows.
3. Quand vous le réactivez, le réglage d’origine revient et le service redémarre s’il tournait. S’il n’y a pas de sauvegarde (service coupé par un autre outil), Services Manager remet le réglage par défaut de Windows noté dans son catalogue.

La sauvegarde est dans `%APPDATA%\Hell Optimizer\ServicesManager\sauvegarde.json`, et les journaux dans le dossier `journaux\` juste à côté. Le fichier `passage.json`, au même endroit, garde la liste des services du dernier passage.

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
- `smcore/memoire.py` : la mémoire de chaque processus, en une seule lecture.
- `smcore/materiel.py` : le matériel présent, par le Gestionnaire de périphériques et le registre, en lecture seule.
- `smcore/suivi.py` : les changements d’un passage à l’autre.
- `smcore/backup.py` : la sauvegarde des réglages d’origine et le script `.cmd` de rétablissement.
- `smcore/partage.py`, `smcore/miseajour.py` et `smcore/system.py` : l’import d’un état exporté, la recherche de mise à jour, les droits et le thème.
- `ui/` : l’interface, en HTML, CSS et JavaScript. La police est tirée de [Mona Sans](https://github.com/github/mona-sans), réduite aux caractères utiles et renommée, sous licence OFL (`ui/fonts/OFL.txt`).
- `tests/test_moteur.py` et `tests/test_controleur.py` : les calculs et les enchaînements, avec un faux gestionnaire de services.
- `tests/test_e2e.py` : un vrai test, en administrateur, sur deux services inoffensifs, qui remet tout dans l’état d’origine à la fin.
- `tests/ui_preview.py` : ouvre l’interface avec les vraies données du PC, sans rien modifier.
- `tools/verify_release.py` : la vérification décrite dans [VERIFIER.md](VERIFIER.md).

## Un problème, une idée ?

Ouvrez une issue ici, ou écrivez-moi depuis [helloptimizer.fr/contact](https://helloptimizer.fr/contact).

## Licence

MIT, voir [LICENSE](LICENSE). Vous pouvez lire le code, le modifier et le réutiliser, y compris dans un projet commercial, tant que la mention de copyright reste. Le logiciel est fourni tel quel, sans garantie.

## Soutenir

Services Manager est gratuit, sans publicité, et il ne collecte rien. S’il vous a rendu service, un don sur [Ko-fi](https://ko-fi.com/helloptimizer) (carte bancaire ou soutien mensuel) ou par [PayPal](https://paypal.me/HellOptimizerFR) m’aide à continuer. Avec ou sans don, tout reste gratuit.
