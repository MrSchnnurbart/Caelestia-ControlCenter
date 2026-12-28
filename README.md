# Caelestia ControlCenter

**Centre de contrôle matériel Material 3 Expressive pour portables ASUS sous Arch Linux, Hyprland et [Caelestia Shell](https://github.com/caelestia-dots/shell).**

> 🇫🇷 [Français](#-français) · 🇬🇧 [English](#-english)

---

## 🇫🇷 Français

### Présentation

**Caelestia ControlCenter** est une application native **Qt6 / QML (Quickshell)** accompagnée d'un daemon matériel Python léger (`caelestia-controlcenterd`). Elle reprend le même moteur graphique, la typographie (`GoogleSansFlex`), les icônes (`Material Symbols Rounded`) et la palette dynamique **Google Material 3** de **Caelestia Shell** (`~/.local/state/caelestia/scheme.json`) afin de s'intégrer parfaitement à votre bureau.

Conçue et testée sur **ASUS TUF Gaming F16 (`FX607VUR`)**, elle exploite directement les interfaces natives du noyau Linux (`asus-nb-wmi`, `asus_custom_fan_curve`, `asus-armoury`, `acpi/platform_profile`, `BAT0`) — sans aucun outil propriétaire requis.

### Fonctionnalités

- **Tableau de bord & Télémétrie temps réel** : températures CPU, NVMe, RAM DDR5, vitesse en RPM des ventilateurs CPU et GPU, charge CPU/RAM, état/puissance/santé batterie et accès rapides.
- **Ventilateurs & Courbes interactives** :
  - Profils intégrés : **Auto** (courbe firmware usine), **Silencieux**, **Équilibré**, **Performance**.
  - **Profils personnalisés illimités** (créer, éditer, supprimer).
  - **Graphe interactif à 8 points** séparé pour le ventilateur **CPU** et le ventilateur **GPU** avec contrainte de monotonicité et garde-fou anti-surchauffe.
  - Restauration automatique au démarrage et après reprise de veille (`systemd-sleep`).
- **Clavier RGB & Effets** :
  - Contrôle de la luminosité (`0` à `3`), sélecteur de couleur HSV complet + pastilles + bouton *« Couleur Caelestia »*.
  - **4 modes matériels natifs ASUS WMI** : Statique, Respiration (*Breathing*), Cycle Couleurs (*Color Cycle*), Stroboscope (*Strobe*), avec réglage de vitesse et sauvegarde NVRAM optionnelle.
  - **3 effets logiciels avancés (sans usure EEPROM — écriture RAM `cmd=0`)** : **Synchro Caelestia** (suit le fond d'écran/thème en direct), **Réactif Température CPU**, **Arc-en-ciel fluide**.
  - Contrôle des états d'alimentation du rétroéclairage (*Boot*, *Awake*, *Sleep*, *Shutdown*).
- **Batterie & Écran ASUS** :
  - **Battery Care** : limite de charge (`60 %`, `80 %`, `100 %` ou personnalisée `40–100 %`), santé batterie et puissance instantanée.
  - **Panel Overdrive (3 ms)** pour la dalle TUF F16.
- **Touches spéciales & FN intégrées à Hyprland** (avec notifications Toast Caelestia) :

| Touche matérielle | Action par défaut |
|---|---|
| **Armoury Crate** (`M4`) | Ouvrir / fermer *Caelestia ControlCenter* |
| **Aura** (`Fn + F4`) | Changer d'effet RGB clavier en boucle |
| **Ventilateur** (`Fn + F5`) | Changer de profil de ventilation en boucle |
| **Luminosité clavier** (`Fn + F2` / `F3`) | Diminuer / augmenter la luminosité (`0–3`) |
| **Capture de zone** (`Fn + F6`) | Capture d'écran sélective (`caelestia screenshot region -e`) |
| **Multi-écran** (`Fn + F9`) | Basculer Étendu / Miroir / Externe / Interne |
| **Touchpad** (`Fn + F10`) | Activer / désactiver le pavé tactile sous Hyprland |
| **Mode Avion** (`Fn + F12`) | Couper / rétablir Wi-Fi et Bluetooth (`rfkill`) |

- **Mises à jour automatiques Git** : vérification au démarrage + timer systemd utilisateur quotidien, affichage du changelog dans l'application, mise à jour en un clic ou mode automatique silencieux configurable, et commande CLI `caelestia-cc update`.
- **Interface bilingue FR / EN** commutable à chaud dans les paramètres.

### Prérequis (Arch Linux)

- Noyau Linux récent avec `asus-nb-wmi` / `asus-armoury` (testé sur Linux `7.3+`)
- `python` (3.11+, aucune dépendance pip externe requise)
- `quickshell-git` (déjà installé avec `caelestia-shell`)
- `hyprland`, `git`, `rfkill`
- Votre utilisateur dans le groupe `wheel` (pour communiquer avec le daemon sans mot de passe)

### Installation

```bash
git clone https://github.com/MrSchnnurbart/Caelestia-ControlCenter.git
cd Caelestia-ControlCenter
./install.sh
```

Ce que fait `./install.sh` :
1. Installe les commandes `/usr/local/bin/caelestia-cc` et `/usr/local/bin/caelestia-controlcenterd` (pointant vers votre clone Git pour des mises à jour instantanées).
2. Installe et active le service système `caelestia-controlcenterd.service` + le hook `/usr/lib/systemd/system-sleep/caelestia-controlcenter`.
3. Installe le lanceur `.desktop`, l'icône SVG et le timer utilisateur quotidien `caelestia-controlcenter-update.timer`.
4. Génère `~/.config/caelestia/control-center-binds.lua`, l'inclut proprement dans `~/.config/caelestia/hypr-user.lua` et recharge Hyprland.

### Utilisation (GUI & CLI)

```bash
caelestia-cc                       # Ouvrir l'interface graphique (ou touche Armoury Crate)
caelestia-cc status                # Afficher la télémétrie matérielle et l'état actuel
caelestia-cc fan set performance   # Appliquer un profil (auto, quiet, balanced, performance, custom)
caelestia-cc fan cycle             # Passer au profil de ventilation suivant
caelestia-cc rgb --mode caelestia_sync --brightness 3
caelestia-cc rgb --mode static --color "#f3b6c7" --save
caelestia-cc battery 80            # Limiter la charge batterie à 80 %
caelestia-cc display on            # Activer Panel Overdrive
caelestia-cc update --check        # Vérifier les mises à jour Git
caelestia-cc update                # Appliquer la mise à jour Git
```

### Désinstallation

```bash
cd Caelestia-ControlCenter
./uninstall.sh          # Conserve vos profils personnalisés
# ou :
./uninstall.sh --purge  # Supprime également tous les profils et fichiers de configuration
```

---

## 🇬🇧 English

### Overview

**Caelestia ControlCenter** is a native **Qt6 / QML (Quickshell)** hardware control center with a lightweight zero-dependency Python systemd daemon (`caelestia-controlcenterd`), built for **Arch Linux + Hyprland + Caelestia Shell**.

It mirrors Caelestia Shell's **Google Material 3 Expressive** visual language with live reactivity to `~/.local/state/caelestia/scheme.json`, `GoogleSansFlex` typography, and `Material Symbols Rounded` iconography.

Built and verified on the **ASUS TUF Gaming F16 (`FX607VUR`)**, talking directly to mainline Linux kernel interfaces (`asus-nb-wmi`, `asus_custom_fan_curve`, `asus-armoury`, `platform_profile`, `BAT0`).

### Key Features

- **Real-time Telemetry Dashboard**: CPU/NVMe/RAM temperatures, CPU & GPU fan RPM, CPU/RAM usage, battery wattage & health, and quick toggles.
- **Fan Profiles & Interactive 8-Point Curves**: Built-in **Auto**, **Quiet**, **Balanced**, and **Performance** profiles plus unlimited custom profiles, separate draggable CPU & GPU 8-point curves with monotonicity & thermal safety floor, and automatic boot/resume restore.
- **Keyboard RGB & Lighting Effects**: Brightness (`0–3`), HSV color picker with Caelestia theme color sync, 4 native ASUS WMI hardware modes (*Static*, *Breathing*, *Color Cycle*, *Strobe*) + 3 EEPROM-safe (`cmd=0`) software effects (*Caelestia Sync*, *CPU Temp Reactive*, *Smooth Rainbow*), plus Boot/Awake/Sleep/Shutdown power state toggles.
- **Battery Care & Display**: Charge threshold (`60%`, `80%`, `100%`, or custom `40–100%`) and **Panel Overdrive (3 ms)**.
- **Special & FN Hotkey Integration**: Out-of-the-box Hyprland Lua keybinds for **Armoury Crate**, **Aura (`Fn+F4`)**, **Fan (`Fn+F5`)**, **Kbd Brightness (`Fn+F2/F3`)**, **Screenshot (`Fn+F6`)**, **Multi-Display (`Fn+F9`)**, **Touchpad (`Fn+F10`)**, and **Airplane Mode (`Fn+F12`)** with Caelestia Toaster notifications.
- **Git Versioning & Auto-Updates**: Built-in Git update checker, daily user systemd timer, changelog view, 1-click update button, optional silent auto-update mode, and `caelestia-cc update` CLI.
- **Bilingual UI (FR / EN)** switchable live in Settings.

### Install & Uninstall

```bash
git clone https://github.com/MrSchnnurbart/Caelestia-ControlCenter.git
cd Caelestia-ControlCenter
./install.sh
```

To uninstall cleanly:

```bash
./uninstall.sh          # Keeps saved profiles
./uninstall.sh --purge  # Removes everything including saved profiles/configs
```

### Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## Licence / License

Distributed under the **GNU General Public License v3.0 (GPL-3.0)**. See [LICENSE](LICENSE) for full details.
