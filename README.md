## Paquet Debian prêt à installer

La version **Desktop 1.2.2** est disponible pour **Ubuntu 26.04 amd64 (Python 3.14)** :

**[⬇ Télécharger le paquet .deb 1.2.2](https://github.com/F4HXN/ic7300-scope/releases/download/desktop-v1.2.2/ic7300-scope-desktop_1.2.2-1ubuntu26.04_amd64.deb)**

[Release et empreinte SHA-256](https://github.com/F4HXN/ic7300-scope/releases/tag/desktop-v1.2.2).

Auteur : **F4HXN**. Le code de l’application est sous **[licence MIT](LICENSE)**.
Les composants tiers conservent leurs licences et crédits.

Le paquet inclut **DeepCW, son modèle et ONNX Runtime CPU**. Les bibliothèques
système sont installées par APT. La station est vierge au premier lancement :
choisir la connexion USB ou distante et renseigner ses propres informations.
Le profil `~/.config/ic7300-scope-desktop/` est séparé de celui de développement.

```bash
sudo apt install ./ic7300-scope-desktop_1.2.2-1ubuntu26.04_amd64.deb
ic7300-scope-desktop
```

### AppImage : un seul fichier, sans installation

Pour Ubuntu **22.04 et plus récent**, Linux Mint 21+, Debian 12+, Fedora et les autres
distributions récentes en 64 bits. Tout est inclus (Python, Qt, DeepCW, outils de son) : ni `apt` ni `sudo`.

**[⬇ Télécharger l'AppImage 1.2.2](https://github.com/F4HXN/ic7300-scope/releases/download/desktop-v1.2.2/IC-7300-Scope-1.2.2-x86_64.AppImage)** (152 Mo)

```bash
chmod +x IC-7300-Scope-1.2.2-x86_64.AppImage
./IC-7300-Scope-1.2.2-x86_64.AppImage             # l'application
./IC-7300-Scope-1.2.2-x86_64.AppImage --serveur   # le serveur, sur le PC relié à la radio
```

- L'utilisateur doit avoir accès au port série : `sudo usermod -aG dialout $USER` (Fedora aussi), puis rouvrir la session.
- FT8 et FT4 demandent **WSJT-X**, à installer à part.
- Si le message parle de FUSE : ajouter `--appimage-extract-and-run` à la commande.
- Les réglages sont dans `~/.config/ic7300-scope-desktop/`, les mêmes que pour le `.deb`.

L'AppImage contient PyQt5 : le fichier pris comme un tout est sous **GPL v3** ; le code de l'application reste sous MIT.

### Windows : un installateur, tout est inclus

Pour **Windows 10 et 11 en 64 bits**. Python, Qt, le décodage FT8/FT4 (`jt9` et `ft8code` de WSJT-X Improved)
et DeepCW sont dans le fichier : ni Internet ni droits d'administrateur pour l'installer.

**[⬇ Télécharger l'installateur Windows 1.3](https://github.com/F4HXN/ic7300-scope/releases/download/windows-v1.3/IC-7300-Scope-1.3-Setup.exe)** (94 Mo) ·
[Release et empreinte SHA-256](https://github.com/F4HXN/ic7300-scope/releases/tag/windows-v1.3)

- Au lancement, choisir la radio : en **USB** sur ce PC, ou sur un **autre PC du réseau** qui fait tourner le serveur (Linux).
- L'indicatif, le prénom, le QTH et le locator se règlent dans **Paramètres…**.
- Le fichier n'est pas signé : si Windows affiche « Windows a protégé votre ordinateur », choisir « Informations complémentaires » puis « Exécuter quand même ».
- Si aucun port COM n'apparaît, installer le pilote USB de la [page Icom du poste](https://www.icomjapan.com/lineup/products/IC-7300EUR/?open=1).
- La CW à la pioche n'est pas possible par le réseau.

**Première version Windows :** essayée sous Wine avec une radio simulée, pas encore sur un vrai Windows ni avec une vraie radio.
Faire le premier essai d'émission à faible puissance, sur charge.

L'installateur contient des composants GPL : pris comme un tout, il est sous **GPL v3** ; le code de l'application reste sous MIT.

**Discover 6.6.6 :** si le bouton Installer est absent, élargir ou maximiser
la fenêtre : son libellé avec le chemin complet peut manquer de place. Sa fiche
de fichier `.deb` local peut afficher un auteur vide et une licence inconnue,
car elle ne lit pas les métadonnées AppStream embarquées. Le paquet inclut bien
l’auteur F4HXN et la licence MIT. Voir les [détails du diagnostic](desktop/README.md).

Le bouton **Paramètres…** rouvre la configuration ; il est aligné juste avant
**À propos…**. Relancer l’application après un changement de connexion.

Les [sources de distribution et instructions de mise à jour](desktop/README.md)
sont dans `desktop/`. La construction se lance avec
`./desktop/packaging/build-deb.sh` après préparation des artefacts.
Les tests CW, le démarrage de l'interface, l'installation, la réinstallation et
la suppression dans une racine temporaire ont été vérifiés. La réception réelle
sur radio reste à valider pour cette version empaquetée.

---

<div align="center">

# 📻 IC-7300 Scope

**Le poste de trafic complet pour l'Icom IC-7300, sous Linux.**

Spectre, waterfall, décodeurs numériques, émission CW, RTTY, FT8 et FT4, carnet de trafic
et pilotage à distance,
dans une seule fenêtre.

![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![PyQt5](https://img.shields.io/badge/PyQt5-pyqtgraph-41CD52?logo=qt&logoColor=white)
![Linux](https://img.shields.io/badge/Linux-PipeWire%20%2F%20PulseAudio-FCC624?logo=linux&logoColor=black)
![Indicatif](https://img.shields.io/badge/Indicatif-F4HXN-c62828)

</div>

---

**Sous Windows :** un [installateur autonome](#windows--un-installateur-tout-est-inclus) est disponible.

## Sommaire

- [Aperçu](#aperçu)
- [Fonctions](#fonctions)
- [Installation](#installation)
- [Utilisation](#utilisation)
- [Trafic en CW](#trafic-en-cw)
- [Piloter la radio depuis un autre PC](#piloter-la-radio-depuis-un-autre-pc)
- [Organisation du code](#organisation-du-code)
- [Manuel complet](MANUEL.md)
- [Historique des modifications](CHANGELOG.md)

---

## Aperçu

![IC-7300 Scope en trafic FT8 sur 20 m](docs/capture-ft8.webp)

IC-7300 Scope se branche sur l'IC-7300 par **un seul câble USB**, qui porte à
la fois la commande **CI-V** et la **carte son** intégrée à la radio. Il n'y a
ni interface externe ni logiciel de pilotage à installer.

```
 IC-7300 ──USB──┬── CI-V (CP2102) ───── fréquence, mode, S-mètre, scope RF, PTT, CW
                └── USB Audio CODEC ─── son reçu → spectre, waterfall, décodeurs
                                        son émis ← FT8, FT4, SSTV, RTTY, micro, fichier
```

---

## Fonctions

### 🔭 Affichage

| | |
|---|---|
| **Scope RF** | Le spectre de la radio elle-même, lu en CI-V : clic pour aller à la fréquence exacte de la souris, glisser comme un VFO, molette au pas choisi |
| **Spectre audio** | FFT du son reçu, jusqu'à 3,5 kHz par défaut (`--fmax`) |
| **Waterfall** | Hauteur réglable **à la souris** en tirant la séparation avec le spectre |
| **S-mètre** | En bargraph, lu en continu |
| **Mesures TX** | Puissance, **ROS** et **ALC** pendant l'émission |

### 🎛️ Commandes de la radio

| | |
|---|---|
| **Bandes** | De 160 m à 4 m, fréquence et mode de départ pour chacune |
| **Mémoires** | Celles du PC et les 99 canaux de la radio : lecture au démarrage, envoi, modification, effacement |
| **Presets** | Mode, filtre, largeur, puissance, USB MOD Level et décodeur d'un clic (FT8, FT4, RTTY, CW au départ, et les siens) |
| **Réglages** | Volume, AF, **RF GAIN**, **SQL**, puissance, niveau TX |
| **Boutons** | `TUNE`, `ATU`, filtres `FIL1-3` et leur largeur, VFO A/B, marche/arrêt `⏻` |
| **Filtres de réception** | `NB` et `NR` avec leur niveau, notch auto ou manuel, préampli, `ATT`, `IP+` |
| **Sécurité** | L'écoute sur le PC se coupe pendant toute émission (pas de larsen) |

### 🔤 Décodeurs

| Mode | Principe |
|---|---|
| **CW** | Démodulation à la note, seuil adaptatif, vitesse suivie automatiquement |
| **RTTY 45** | 45,45 bauds, écart 170 Hz, Baudot ITA2 |
| **RTTY 50 météo** | 50 bauds, écart 450 Hz : bulletins de la météo allemande (DWD) |
| **FT8 / FT4** | Créneaux calés sur l'heure UTC, décodage par `jt9` (moteur de WSJT-X), anticipé avant la fin du créneau pour répondre au suivant |
| **SSTV** | Réception et émission : Martin, Scottie, Robot, PD ; 4 lignes de texte en couleur sur l'image |
| **Fax météo** | Cartes WEFAX 120 lignes/min, IOC 576 (DWD Pinneberg…), calage et pente automatiques |

### 📡 Émission

- **CW** tapée au clavier, envoyée par le manipulateur interne de la radio (CI-V),
  avec vitesse réglable et arrêt immédiat ; en **direct** (chaque lettre part
  aussitôt) ou **à la pioche** (rythme humain, ligne DTR) ; texte émis en rouge
- **RTTY** 45 bauds en AFSK (USB-D / LSB-D), sur les tonalités du décodeur
- **FT8 / FT4** au créneau UTC pair ou impair, fréquence choisie au clic ;
  QSO automatique (réponses toutes seules, CQ relancé après chaque QSO),
  double-clic sur un CQ décodé pour appeler la station
- **SSTV** par la carte son de la radio, avec 4 lignes de texte sur l'image
- **Micro du PC** ou **fichier audio** au choix, pour passer un message enregistré
- **Enregistrement** de la réception en WAV

### 📒 Trafic

- Messages pré-enregistrés CW, RTTY et FT, modifiables, remplis avec sa station et le correspondant
- Prénom du correspondant trouvé sur qrz.com, double-clic sur un indicatif décodé
- **Noter le QSO** : copie ADIF locale, envoi à Wavelog et au carnet qrz.com

---

## Installation

### Installation avec le paquet `.deb` — recommandée

Pour **Ubuntu 26.04 amd64 (Python 3.14)** :

1. **[Télécharger le .deb 1.2.2 sur GitHub](https://github.com/F4HXN/ic7300-scope/releases/download/desktop-v1.2.2/ic7300-scope-desktop_1.2.2-1ubuntu26.04_amd64.deb)**.
2. Ouvrir un terminal dans le dossier du fichier téléchargé et installer :

   ```bash
   sudo apt install ./ic7300-scope-desktop_1.2.2-1ubuntu26.04_amd64.deb
   ```

3. Lancer **IC-7300 Scope Desktop** depuis le menu, ou :

   ```bash
   ic7300-scope-desktop
   ```

DeepCW et son modèle sont inclus ; APT installe les dépendances système manquantes.
Au premier lancement, renseigner la station et choisir la connexion USB ou distante.
Le bouton **Paramètres…** permet de revenir sur ces choix.
Les sections ci-dessous décrivent l’installation depuis les sources.

> 📗 Manuel complet du logiciel, écran par écran : [MANUEL.md](MANUEL.md)
>
> 📘 Guide pas à pas pour un PC Ubuntu (paquets, radio, son, pilotage à distance, dépannage) : [INSTALLATION.md](INSTALLATION.md)

### Dépendances pour l’installation depuis les sources

```bash
sudo apt install python3-pyqt5 python3-pyqtgraph python3-numpy python3-scipy \
                 python3-serial pulseaudio-utils wsjtx
```

> `wsjtx` n'est nécessaire que pour le FT8 / FT4 (il fournit `jt9`, `ft8code` et `ft4code`).

### Récupérer le projet

```bash
git clone https://github.com/F4HXN/ic7300-scope.git
cd ic7300-scope
./install.sh          # ajoute « IC-7300 Scope » au menu des applications
```

### Réglages de la radio

| Menu de l'IC-7300 | Valeur |
|---|---|
| `CI-V USB Port` | `Unlink from [REMOTE]` |
| `CI-V USB Baud Rate` | `115200` |
| `USB MOD Level` | à ajuster avec l'ALC affiché pendant l'émission |
| `DATA MOD` | `USB` |

---

## Utilisation

```bash
python3 ic7300_scope.py                 # radio branchée sur ce PC
python3 ic7300_scope.py --no-cat        # sans CI-V (port pris par un autre logiciel)
python3 ic7300_scope.py --remote <IP>   # radio branchée sur un autre PC
```

| Option | Rôle |
|---|---|
| `--port` | Port série CI-V (par défaut le CP2102 de la radio dans `/dev/serial/by-id`) |
| `--source` | Entrée son de la radio (PipeWire / PulseAudio) |
| `--sink` | Sortie son vers la radio, pour l'émission |
| `--baud` | Vitesse CI-V, `115200` par défaut |
| `--fmax` | Fréquence audio maximale affichée, en Hz |

> ⏱️ Pour **FT8 / FT4**, l'horloge du PC doit être juste à moins d'une seconde
> près (`timedatectl` doit indiquer `System clock synchronized: yes`).

---

## Décodage CW amélioré (DeepCW, facultatif)

Sur Linux, depuis le dossier du dépôt :

```sh
./install-cw.sh
```

L'installation crée `.venv-cw` (avec accès aux dépendances système de
l'interface) et télécharge un modèle versionné dont l'empreinte SHA-256 est
vérifiée. Python 3.10+ et une version d'ONNX Runtime compatible sont nécessaires.
Les lancements habituels, y compris les raccourcis PC principal/portable,
utilisent ensuite cet environnement automatiquement. Redémarrer l'application
et choisir **CW** : la ligne d'état affiche **DeepCW**. Aucun audio n'est envoyé
sur Internet ; le décodage tourne sur le CPU local, dans un fil séparé.

La note automatique ou le clic sur le spectre sélectionne la station, filtrée
sur environ 200 Hz utiles puis recentrée pour le modèle. L'affichage arrive
avec quelques secondes de retard (environ 3–5 s). Le texte n'est pas réécrit par
un dictionnaire : aucun indicatif n'est volontairement deviné. Des erreurs
restent possibles, particulièrement avec des stations voisines ou du fading.

Si le modèle manque, le décodeur classique reste utilisé. En cas d'erreur de
chargement ou d'inférence, le statut indique le retour au décodeur classique.
Pour forcer celui-ci :

```sh
IC7300_CW_ENGINE=classic ./ic7300_scope.py
```

Validation automatisée (les essais neuronaux sont ignorés sans le modèle) :

```sh
.venv-cw/bin/python -m unittest discover -s tests -v
```

Première comparaison sur un message synthétique à 12/20/30 mots/min et quatre
niveaux de bruit blanc : DeepCW amont a décodé exactement 11 cas sur 12, contre
2/12 pour l'ancien décodeur. Ce petit échantillon ne mesure pas les performances
en réception réelle. Le décodeur classique a depuis été corrigé pour inclure
les silences numériques dans son estimation du bruit.

## Trafic en CW

La ligne d'émission CW se trouve **juste sous le texte reçu** : on lit, puis on
répond. Les boutons de macros préparent un message complet dans le champ CW,
qu'on relit avant de l'envoyer avec **Entrée**.

| Bouton | Message préparé |
|---|---|
| **CQ** | `CQ CQ CQ DE F4HXN F4HXN F4HXN PSE K` |
| **QRZ?** | `QRZ? DE F4HXN K` |
| **Répondre** | `F1ABC F1ABC DE F4HXN F4HXN K` |
| **Rapport** | Salutation selon l'heure, RST 599, prénom, QTH, locator |
| **Station 73** | Matériel, puissance, antenne, QSL, 73 et `SK` |
| **Fin** | Remerciements et `SK` en réponse à la fin du correspondant |

- **Mon indicatif** est mémorisé ; **Ma station…** enregistre prénom, QTH,
  locator, radio, puissance et antenne (`~/.config/ic7300-scope/indicatif.json`).
- Le **correspondant** (indicatif et prénom) change à chaque QSO.
- Le bouton **🔎** ouvre sa fiche sur [qrz.com](https://www.qrz.com).

---

## Piloter la radio depuis un autre PC

Le PC relié à la radio partage son **son** et son **port CI-V** sur le réseau
local. Un autre PC, sur le canapé ou dans la maison, pilote la radio comme s'il
y était branché.

```
 ┌───────────── PC de la radio ─────────────┐          ┌──── PC distant ────┐
 │  IC-7300 ⇄ cat_server.py  (TCP 7300)     │ ◀──────▶ │  ic7300_scope.py   │
 │          ⇄ PipeWire-Pulse (TCP 4713)     │  réseau  │     --remote <IP>  │
 └──────────────────────────────────────────┘          └────────────────────┘
```

**Sur le PC de la radio :**

```bash
./install-serveur.sh
```

Ce script installe le service `ic7300-cat-server` et ajoute **IC-7300 Serveur**
au menu. Sa fenêtre montre si le serveur tourne, le démarre ou l'arrête d'un
clic, indique le PC distant connecté et liste en direct les **commandes
transmises** à la radio (fréquence, mode, PTT, texte CW…), avec leur trame
CI-V. Les interrogations automatiques (S-mètre, scope…) sont masquées par défaut.

**Sur le PC distant :**

```bash
python3 ic7300_scope.py --remote <IP-du-PC-de-la-radio>
```

Le serveur accepte **jusqu'à six programmes à la fois**, par exemple IC-7300 Scope et
[SDR Modulaire](https://github.com/F4HXN/sdr-modulaire). Le premier arrivé pilote la radio ; les autres
règlent la fréquence et le mode, sans pouvoir émettre ni éteindre la radio.

> Le service cherche le serveur dans `~/git/ic7300-scope` : cloner le dépôt à cet endroit.
> Après une mise à jour (`git pull`) : `systemctl --user restart ic7300-cat-server`.

> 🛡️ **Sécurité** : si la liaison se coupe (Wi-Fi, câble, PC planté), le
> serveur remet la radio **en réception** en moins de 10 secondes. Seules les
> adresses du réseau local sont acceptées.

---

## Organisation du code

| Fichier | Rôle |
|---|---|
| `ic7300_scope.py` | Fenêtre principale, CI-V, son, spectre, waterfall, émission |
| `cw_decoder.py` | Décodeur CW |
| `cw_pioche.py` | CW à la pioche : rythme d'une main |
| `rtty_decoder.py` | Décodeur et modulateur RTTY |
| `ft8_decoder.py` | FT8 / FT4 via `jt9` |
| `ft8_encoder.py` | Émission FT8 / FT4 (`ft8code`, `ft4code`) |
| `sstv.py` · `sstv_window.py` | SSTV : codage, décodage et fenêtre |
| `wefax.py` | Fax météo : réception des cartes |
| `memory_window.py` | Fenêtre des mémoires (PC et radio) |
| `carnet.py` · `qrz.py` | Carnet ADIF, Wavelog, qrz.com |
| `cat_server.py` | Serveur CI-V réseau pour `--remote` |
| `serveur_gui.py` | Fenêtre IC-7300 Serveur : marche/arrêt et commandes transmises |
| `install.sh` · `install-serveur.sh` | Entrées du menu des applications |
| `reseau/` | Service systemd et partage du son en réseau |

Toutes les modifications depuis la première version : [CHANGELOG.md](CHANGELOG.md)

---

<div align="center">

**73 de F4HXN** · JN33KW · Puget-Théniers

</div>
