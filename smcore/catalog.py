# -*- coding: utf-8 -*-
"""Les services expliqués : ce qu'ils font, ce que vous perdez en les désactivant, et dans quel cas c'est sans regret.

Ne figurent ici que des services qu'on peut désactiver sans casser Windows : rien qui touche à Windows Update,
au Microsoft Store, à la connexion (code PIN), au réseau de base ou à la sécurité. Le type de démarrage par défaut
sert uniquement quand aucune sauvegarde n'existe (service désactivé par un autre outil) : Services Manager rétablit
alors la valeur de Windows plutôt qu'une valeur au hasard.
"""
from __future__ import annotations

from dataclasses import dataclass

from .services import AUTO, DEMAND

SAFE, CAREFUL = "safe", "careful"


@dataclass(frozen=True)
class Entry:
    name: str           # nom du service (identifiant Windows)
    category: str
    title: str          # nom lisible
    what: str           # à quoi il sert
    off: str            # ce qui change s'il est désactivé
    when: str           # « Désactivez-le si … »
    level: str = SAFE
    default: int = DEMAND
    delayed: bool = False


CATEGORIES = [
    {"id": "games", "short": "Jeux et Xbox", "name": "Jeux et Xbox", "icon": "i-game",
     "subtitle": "Les services Xbox ne servent qu'aux jeux du Microsoft Store, au Game Pass et aux accessoires Xbox."},
    {"id": "privacy", "short": "Confidentialité", "name": "Confidentialité et diagnostic", "icon": "i-privacy",
     "subtitle": "Télémétrie, rapports d'erreurs et localisation : ce que Windows envoie ou collecte."},
    {"id": "network", "short": "Réseau et partage", "name": "Réseau et partage", "icon": "i-network",
     "subtitle": "Partage de connexion, découverte des appareils et accès à distance. Votre connexion Internet n'est pas concernée."},
    {"id": "print", "short": "Impression", "name": "Impression et numérisation", "icon": "i-print",
     "subtitle": "Imprimantes, scanners et télécopie. À garder si vous imprimez, même en PDF."},
    {"id": "devices", "short": "Matériel", "name": "Matériel et périphériques", "icon": "i-device",
     "subtitle": "Bluetooth, biométrie, cartes à puce et capteurs : utiles seulement si votre PC en possède."},
    {"id": "upkeep", "short": "Performances", "name": "Performances et maintenance", "icon": "i-gauge",
     "subtitle": "Préchargement, indexation et assistants de Windows. Leur effet dépend de votre disque et de vos habitudes."},
]

ENTRIES = [
    # ------------------------------------------------------------------ jeux et Xbox
    Entry("XblAuthManager", "games", "Connexion Xbox Live",
          "Connecte les jeux et l'application Xbox à votre compte Microsoft.",
          "Les jeux du Microsoft Store et du Game Pass ne peuvent plus se connecter à Xbox Live.",
          "vous ne jouez à aucun jeu du Microsoft Store, du Game Pass ou Xbox sur PC."),
    Entry("XblGameSave", "games", "Sauvegardes Xbox dans le cloud",
          "Synchronise les sauvegardes des jeux Xbox avec le cloud.",
          "Les sauvegardes de ces jeux restent sur le PC et ne se synchronisent plus.",
          "vous ne jouez à aucun jeu du Microsoft Store, du Game Pass ou Xbox sur PC."),
    Entry("XboxNetApiSvc", "games", "Réseau Xbox Live",
          "Gère le multijoueur et la connexion réseau des jeux Xbox Live.",
          "Le multijoueur des jeux Xbox Live ne fonctionne plus.",
          "vous ne jouez à aucun jeu du Microsoft Store, du Game Pass ou Xbox sur PC."),
    Entry("XboxGipSvc", "games", "Accessoires Xbox",
          "Gère les accessoires Xbox branchés au PC, dont la mise à jour des manettes.",
          "L'application Accessoires Xbox ne peut plus configurer ni mettre à jour vos manettes.",
          "vous n'utilisez pas de manette ou d'accessoire Xbox.", CAREFUL),

    # ------------------------------------------------------------------ confidentialité et diagnostic
    Entry("DiagTrack", "privacy", "Télémétrie de Windows",
          "Envoie à Microsoft des données d'utilisation et de diagnostic.",
          "Moins de données sont envoyées. Le programme Windows Insider n'est plus utilisable.",
          "vous voulez limiter ce que Windows envoie à Microsoft.", default=AUTO),
    Entry("dmwappushservice", "privacy", "Messages de gestion des appareils",
          "Transmet des messages de gestion à distance et de diagnostic.",
          "Aucun effet visible sur un PC personnel. Il sert aux PC gérés par une entreprise ou une école.",
          "votre PC n'est pas géré par une entreprise ou une école."),
    Entry("WerSvc", "privacy", "Rapports d'erreurs Windows",
          "Prépare et envoie à Microsoft les rapports quand une application plante.",
          "Les plantages ne sont plus signalés à Microsoft et l'historique de fiabilité devient moins complet.",
          "vous ne cherchez pas à diagnostiquer des plantages."),
    Entry("diagnosticshub.standardcollector.service", "privacy", "Collecteur de diagnostic",
          "Enregistre des traces pour les outils de diagnostic, comme ceux de Visual Studio.",
          "Les outils de profilage de Visual Studio ne fonctionnent plus.",
          "vous ne développez pas avec Visual Studio."),
    Entry("RetailDemo", "privacy", "Mode démonstration en magasin",
          "Fait tourner les démonstrations des PC exposés en magasin.",
          "Aucun effet sur un PC personnel.",
          "c'est votre PC personnel : ce mode ne sert qu'en magasin."),
    Entry("lfsvc", "privacy", "Géolocalisation",
          "Indique votre position aux applications qui la demandent.",
          "Météo, Cartes, Localiser mon appareil et le fuseau horaire automatique ne connaissent plus votre position.",
          "aucune application n'a besoin de votre position.", CAREFUL),
    Entry("MapsBroker", "privacy", "Cartes hors connexion",
          "Met à jour les cartes téléchargées dans l'application Cartes.",
          "Les cartes hors connexion ne se mettent plus à jour.",
          "vous n'avez pas téléchargé de cartes hors connexion."),
    Entry("wisvc", "privacy", "Programme Windows Insider",
          "Gère l'inscription aux versions d'essai de Windows.",
          "Vous ne pouvez plus rejoindre ni utiliser le programme Windows Insider.",
          "vous n'installez pas les versions Insider de Windows."),
    Entry("WpcMonSvc", "privacy", "Contrôle parental",
          "Applique les limites de Microsoft Family aux comptes enfants.",
          "Les limites de temps et de contenu ne s'appliquent plus sur ce PC.",
          "aucun compte enfant n'utilise ce PC.", CAREFUL),

    # ------------------------------------------------------------------ réseau et partage
    Entry("icssvc", "network", "Point d'accès mobile",
          "Partage la connexion du PC en Wi-Fi avec d'autres appareils.",
          "Le point d'accès mobile de Windows ne fonctionne plus.",
          "vous ne partagez jamais la connexion du PC."),
    Entry("SharedAccess", "network", "Partage de connexion Internet",
          "Partage une connexion réseau du PC avec d'autres appareils (ICS).",
          "Le partage de connexion ne fonctionne plus. Certains logiciels de machines virtuelles l'utilisent.",
          "vous ne partagez pas la connexion et n'utilisez pas de machine virtuelle.", CAREFUL),
    Entry("SSDPSRV", "network", "Découverte des appareils UPnP",
          "Détecte les appareils multimédias du réseau : téléviseurs, serveurs DLNA, certaines imprimantes.",
          "Ces appareils ne sont plus détectés automatiquement. Les applications qui en dépendent s'arrêtent aussi.",
          "vous n'envoyez pas de vidéo vers une TV et ne partagez pas de médias sur le réseau.", CAREFUL),
    Entry("upnphost", "network", "Hôte des appareils UPnP",
          "Permet à ce PC de se présenter comme un appareil UPnP sur le réseau.",
          "Ce PC ne peut plus servir d'appareil UPnP (partage multimédia).",
          "vous ne partagez pas de médias depuis ce PC."),
    Entry("FDResPub", "network", "Visibilité de ce PC sur le réseau",
          "Annonce ce PC aux autres ordinateurs du réseau local.",
          "Ce PC n'apparaît plus dans la section Réseau de l'Explorateur des autres ordinateurs.",
          "vous ne partagez ni fichiers ni imprimante depuis ce PC."),
    Entry("lltdsvc", "network", "Carte du réseau",
          "Dessine la carte des appareils du réseau local.",
          "La carte du réseau n'est plus disponible. La connexion n'est pas affectée.",
          "vous n'utilisez pas la carte du réseau de Windows."),
    Entry("iphlpsvc", "network", "Assistance IP",
          "Fournit les technologies de transition IPv6 (Teredo, IP-HTTPS).",
          "Certains VPN, accès à distance et le chat de groupe Xbox (Teredo) peuvent ne plus fonctionner.",
          "vous n'utilisez ni VPN d'entreprise ni accès à distance.", CAREFUL, default=AUTO),
    Entry("TermService", "network", "Bureau à distance (accès à ce PC)",
          "Permet de prendre le contrôle de ce PC avec Connexion Bureau à distance.",
          "Plus personne ne peut se connecter à ce PC avec le Bureau à distance de Windows. AnyDesk, TeamViewer "
          "ou Chrome Remote Desktop ne sont pas concernés.",
          "vous ne vous connectez jamais à ce PC à distance avec l'outil de Windows.", CAREFUL),
    Entry("WMPNetworkSvc", "network", "Partage multimédia du Lecteur Windows Media",
          "Partage la bibliothèque du Lecteur Windows Media avec les appareils du réseau.",
          "La bibliothèque n'est plus partagée.",
          "vous ne partagez pas votre musique ou vos vidéos sur le réseau."),
    Entry("PeerDistSvc", "network", "BranchCache",
          "Met en cache des contenus réseau pour les sites d'entreprise.",
          "Aucun effet sur un PC personnel.",
          "votre PC n'est pas dans le réseau d'une entreprise."),

    # ------------------------------------------------------------------ impression et numérisation
    Entry("Spooler", "print", "Spouleur d'impression",
          "Gère la file d'attente de toutes les impressions.",
          "Plus aucune impression n'est possible, même en PDF avec Microsoft Print to PDF.",
          "vous n'imprimez jamais, même en PDF.", CAREFUL, default=AUTO),
    Entry("PrintNotify", "print", "Notifications d'imprimante",
          "Affiche l'état des imprimantes et charge leurs extensions.",
          "Les messages d'état et les panneaux de réglage des imprimantes n'apparaissent plus.",
          "vous n'avez pas d'imprimante."),
    Entry("Fax", "print", "Télécopie",
          "Envoie et reçoit des fax avec un modem.",
          "Télécopie et numérisation Windows ne peuvent plus envoyer de fax.",
          "vous n'envoyez pas de fax depuis ce PC."),
    Entry("StiSvc", "print", "Acquisition d'images (scanners)",
          "Fait fonctionner les scanners et certains appareils photo.",
          "Les scanners et les imprimantes multifonctions ne peuvent plus numériser.",
          "vous n'avez ni scanner ni imprimante multifonction.", CAREFUL, default=AUTO),

    # ------------------------------------------------------------------ matériel et périphériques
    Entry("bthserv", "devices", "Bluetooth",
          "Fait fonctionner tous les appareils Bluetooth.",
          "Plus aucun appareil Bluetooth ne fonctionne : casque, souris, clavier, manette.",
          "votre PC n'a pas de Bluetooth ou vous ne l'utilisez jamais.", CAREFUL),
    Entry("BTAGService", "devices", "Micro des casques Bluetooth",
          "Gère le mode mains libres des casques et écouteurs Bluetooth.",
          "Le micro des casques Bluetooth ne fonctionne plus. L'écoute reste possible.",
          "vous n'utilisez pas le micro d'un casque Bluetooth.", CAREFUL),
    Entry("BthAvctpSvc", "devices", "Commandes audio Bluetooth",
          "Transmet les commandes des casques Bluetooth : lecture, pause, volume.",
          "Les boutons des casques et enceintes Bluetooth peuvent ne plus agir sur le PC.",
          "vous n'utilisez pas de casque ou d'enceinte Bluetooth.", CAREFUL),
    Entry("WbioSrvc", "devices", "Biométrie (Windows Hello)",
          "Gère les lecteurs d'empreintes et la reconnaissance faciale.",
          "La connexion par empreinte ou par visage ne fonctionne plus. Le code PIN reste disponible.",
          "vous ne vous connectez ni par empreinte ni par visage.", CAREFUL),
    Entry("SCardSvr", "devices", "Cartes à puce",
          "Lit les cartes à puce : carte professionnelle, carte d'identité, certificats.",
          "Les lecteurs de cartes à puce ne fonctionnent plus.",
          "vous n'utilisez pas de lecteur de cartes à puce."),
    Entry("ScDeviceEnum", "devices", "Détection des lecteurs de cartes à puce",
          "Détecte les lecteurs de cartes à puce branchés.",
          "Les lecteurs de cartes à puce ne sont plus détectés.",
          "vous n'utilisez pas de lecteur de cartes à puce."),
    Entry("SCPolicySvc", "devices", "Retrait de la carte à puce",
          "Verrouille la session quand on retire la carte à puce, si l'entreprise l'exige.",
          "Aucun effet sans carte à puce.",
          "vous n'utilisez pas de carte à puce."),
    Entry("SensorService", "devices", "Capteurs",
          "Gère les capteurs du PC : orientation, luminosité ambiante, présence.",
          "La rotation automatique de l'écran et la luminosité adaptative ne fonctionnent plus.",
          "c'est un PC fixe, sans écran tactile ni capteur.", CAREFUL),
    Entry("SensrSvc", "devices", "Surveillance des capteurs",
          "Ajuste l'affichage selon les capteurs, par exemple la luminosité ambiante.",
          "La luminosité ne s'adapte plus automatiquement à la lumière.",
          "c'est un PC fixe, sans capteur de luminosité.", CAREFUL),
    Entry("PhoneSvc", "devices", "Téléphonie",
          "Gère l'état téléphonique de l'appareil, utilisé notamment pour les appels via Lien avec Windows.",
          "Les appels passés depuis le PC avec Lien avec Windows peuvent ne plus fonctionner.",
          "vous ne téléphonez pas depuis le PC."),
    Entry("SEMgrSvc", "devices", "Paiements et NFC",
          "Gère les paiements sans contact et les éléments sécurisés NFC.",
          "Les paiements et les fonctions NFC de Windows ne sont plus disponibles.",
          "votre PC n'a pas de puce NFC."),

    # ------------------------------------------------------------------ performances et maintenance
    Entry("SysMain", "upkeep", "Préchargement des applications (SysMain)",
          "Garde en mémoire les applications que vous utilisez souvent pour qu'elles démarrent plus vite.",
          "Sur SSD, l'effet est faible. Sur disque dur, les applications démarrent plus lentement.",
          "votre disque système est un SSD et une activité disque continue vous gêne.", CAREFUL, default=AUTO),
    Entry("WSearch", "upkeep", "Indexation de Windows Search",
          "Indexe vos fichiers pour que la recherche soit rapide et trouve leur contenu.",
          "La recherche dans le menu Démarrer et l'Explorateur devient lente et ne trouve plus le contenu des "
          "fichiers. Outlook peut ne plus chercher dans vos e-mails.",
          "vous ne vous servez pas de la recherche de Windows.", CAREFUL, default=AUTO, delayed=True),
    Entry("PcaSvc", "upkeep", "Assistant Compatibilité des programmes",
          "Détecte les anciens programmes qui posent problème et propose de les corriger.",
          "Windows ne propose plus de corriger les anciens programmes.",
          "vous n'utilisez que des logiciels récents.", default=AUTO, delayed=True),
    Entry("TrkWks", "upkeep", "Suivi des liens distribués",
          "Répare les raccourcis vers des fichiers déplacés sur un autre disque ou sur le réseau.",
          "Un raccourci vers un fichier déplacé peut ne plus le retrouver.",
          "vous n'avez pas de raccourcis vers des fichiers en réseau.", default=AUTO),
    Entry("WalletService", "upkeep", "Portefeuille Windows",
          "Stocke les moyens de paiement des applications Windows.",
          "Les applications qui utilisent le portefeuille Windows ne peuvent plus y accéder.",
          "vous ne payez pas depuis des applications Windows."),
    Entry("AJRouter", "upkeep", "Routeur AllJoyn",
          "Relaie les messages d'objets connectés utilisant AllJoyn, un protocole abandonné.",
          "Aucun effet sur la plupart des PC.",
          "vous n'avez pas d'objet connecté AllJoyn (cas de presque tous les PC)."),
]

# Services indispensables : jamais d'arrêt ni de modification proposés, même dans « Tous les services ».
PROTECTED = {
    "AudioEndpointBuilder", "Audiosrv", "BFE", "BrokerInfrastructure", "CoreMessagingRegistrar", "CryptSvc", "DcomLaunch",
    "Dhcp", "Dnscache", "EventLog", "EventSystem", "gpsvc", "KeyIso", "LanmanWorkstation", "LSM", "mpssvc", "NlaSvc",
    "nsi", "PlugPlay", "Power", "ProfSvc", "RpcEptMapper", "RpcSs", "SamSs", "Schedule", "SecurityHealthService",
    "SENS", "ShellHWDetection", "StateRepository", "SystemEventsBroker", "Themes", "TrustedInstaller", "UserManager",
    "WaaSMedicSvc", "Wcmsvc", "WinDefend", "Winmgmt", "wscsvc", "WdNisSvc", "Sense", "wuauserv", "UsoSvc", "AppXSvc",
    "ClipSVC", "TextInputManagementService", "TimeBrokerSvc", "WpnService", "NgcSvc", "NgcCtnrSvc", "VaultSvc",
    "CDPSvc", "DispBrokerDesktopSvc", "DisplayEnhancementService", "FontCache", "camsvc", "AppInfo", "Appinfo",
}
PROTECTED_LOWER = {name.lower() for name in PROTECTED}


def is_protected(name: str) -> bool:
    base = name.split("_")[0] if "_" in name else name  # instances par utilisateur : Service_1a2b3
    return name.lower() in PROTECTED_LOWER or base.lower() in PROTECTED_LOWER


def public_entry(entry: Entry) -> dict:
    return {"name": entry.name, "category": entry.category, "title": entry.title, "what": entry.what, "off": entry.off,
            "when": entry.when, "level": entry.level, "default": entry.default, "defaultDelayed": entry.delayed}
