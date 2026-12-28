pragma Singleton

import QtQuick
import Quickshell

Singleton {
    id: root

    property string lang: "fr"

    readonly property var dict: ({
        // Navigation
        "nav.dashboard": { fr: "Tableau de bord", en: "Dashboard" },
        "nav.fans": { fr: "Ventilateurs", en: "Fans & Curves" },
        "nav.rgb": { fr: "Clavier RGB", en: "Keyboard RGB" },
        "nav.power": { fr: "Batterie & Écran", en: "Battery & Display" },
        "nav.hotkeys": { fr: "Touches FN", en: "FN Hotkeys" },
        "nav.settings": { fr: "Paramètres", en: "Settings" },

        // Common
        "common.apply": { fr: "Appliquer", en: "Apply" },
        "common.reset": { fr: "Réinitialiser", en: "Reset" },
        "common.save": { fr: "Enregistrer", en: "Save" },
        "common.cancel": { fr: "Annuler", en: "Cancel" },
        "common.delete": { fr: "Supprimer", en: "Delete" },
        "common.create": { fr: "Créer", en: "Create" },
        "common.duplicate": { fr: "Dupliquer", en: "Duplicate" },
        "common.rename": { fr: "Renommer", en: "Rename" },
        "common.enabled": { fr: "Activé", en: "Enabled" },
        "common.disabled": { fr: "Désactivé", en: "Disabled" },
        "common.on": { fr: "Actif", en: "On" },
        "common.off": { fr: "Inactif", en: "Off" },
        "common.daemon_on": { fr: "Daemon matériel actif", en: "Hardware daemon active" },
        "common.daemon_off": { fr: "Mode aperçu (lancez ./install.sh pour activer le daemon)", en: "Preview mode (run ./install.sh to enable daemon)" },
        "common.theme_synced": { fr: "Thème synchronisé", en: "Theme synced" },

        // Dashboard
        "dash.title": { fr: "Tableau de bord", en: "System Dashboard" },
        "dash.subtitle": { fr: "Télémétrie temps réel et accès rapide ASUS TUF", en: "Real-time telemetry & quick ASUS TUF controls" },
        "dash.cpu_temp": { fr: "Température CPU", en: "CPU Temperature" },
        "dash.cpu_load": { fr: "Charge CPU", en: "CPU Load" },
        "dash.fans": { fr: "Ventilateurs", en: "Cooling Fans" },
        "dash.battery": { fr: "Batterie", en: "Battery" },
        "dash.memory": { fr: "Mémoire & Stockage", en: "Memory & Storage" },
        "dash.quick_controls": { fr: "Contrôles rapides", en: "Quick Controls" },
        "dash.active_profile": { fr: "Profil ventilation", en: "Fan Profile" },
        "dash.rgb_effect": { fr: "Effet clavier RGB", en: "Keyboard RGB Effect" },
        "dash.kbd_brightness": { fr: "Luminosité clavier", en: "Keyboard Brightness" },
        "dash.battery_limit": { fr: "Limite charge batterie", en: "Battery Charge Limit" },
        "dash.panel_overdrive": { fr: "Panel Overdrive (3 ms)", en: "Panel Overdrive (3 ms)" },
        "dash.update_banner": { fr: "Mise à jour Git disponible", en: "Git update available" },
        "dash.update_now": { fr: "Mettre à jour", en: "Update now" },

        // Fans
        "fans.title": { fr: "Ventilateurs & Courbes", en: "Fans & Thermal Curves" },
        "fans.subtitle": { fr: "Profils de refroidissement et courbes matérielles 8 points CPU / GPU", en: "Cooling profiles and 8-point hardware CPU / GPU fan curves" },
        "fans.profiles": { fr: "Profils de ventilation", en: "Fan Profiles" },
        "fans.new_profile": { fr: "Nouveau profil", en: "New profile" },
        "fans.profile_name": { fr: "Nom du profil personnalisé", en: "Custom profile name" },
        "fans.base_acpi": { fr: "Mode ACPI de base", en: "Base ACPI profile" },
        "fans.custom_curve_toggle": { fr: "Activer les courbes matérielles personnalisées", en: "Enable custom hardware fan curves" },
        "fans.custom_curve_hint": { fr: "Glissez les 8 points sur le graphe pour ajuster la vitesse (%) selon la température (°C). Garde-fou thermique actif.", en: "Drag the 8 control points on the graph to tune fan speed (%) vs temperature (°C). Thermal safety floor active." },
        "fans.cpu_fan": { fr: "Ventilateur CPU", en: "CPU Fan" },
        "fans.gpu_fan": { fr: "Ventilateur GPU", en: "GPU Fan" },
        "fans.auto_info": { fr: "En mode Auto, le firmware ASUS pilote automatiquement les ventilateurs.", en: "In Auto mode, ASUS firmware manages fan speeds automatically." },
        "fans.apply_curve": { fr: "Appliquer la courbe", en: "Apply curve" },
        "fans.reset_default": { fr: "Courbe par défaut", en: "Default curve" },

        // RGB
        "rgb.title": { fr: "Clavier RGB & Effets", en: "Keyboard RGB & Effects" },
        "rgb.subtitle": { fr: "Contrôle luminosité, couleurs, effets matériels et effets logiciels dynamiques", en: "Brightness, custom color, hardware effects & dynamic software modes" },
        "rgb.brightness": { fr: "Luminosité du rétroéclairage", en: "Backlight Brightness" },
        "rgb.hw_modes": { fr: "Effets matériels (ASUS WMI)", en: "Hardware Effects (ASUS WMI)" },
        "rgb.sw_modes": { fr: "Effets logiciels avancés (sans usure EEPROM)", en: "Advanced Software Effects (EEPROM-safe)" },
        "rgb.mode.static": { fr: "Statique", en: "Static" },
        "rgb.mode.breathing": { fr: "Respiration", en: "Breathing" },
        "rgb.mode.color_cycle": { fr: "Cycle Couleurs", en: "Color Cycle" },
        "rgb.mode.strobe": { fr: "Stroboscope", en: "Strobe" },
        "rgb.mode.caelestia_sync": { fr: "Synchro Caelestia", en: "Caelestia Sync" },
        "rgb.mode.temp_reactive": { fr: "Température CPU", en: "CPU Temperature" },
        "rgb.mode.rainbow_smooth": { fr: "Arc-en-ciel fluide", en: "Smooth Rainbow" },
        "rgb.color_picker": { fr: "Couleur personnalisée", en: "Custom Color" },
        "rgb.use_caelestia": { fr: "Couleur Caelestia", en: "Use Caelestia Color" },
        "rgb.speed": { fr: "Vitesse de l'animation", en: "Animation Speed" },
        "rgb.speed.slow": { fr: "Lente", en: "Slow" },
        "rgb.speed.medium": { fr: "Moyenne", en: "Medium" },
        "rgb.speed.fast": { fr: "Rapide", en: "Fast" },
        "rgb.power_states": { fr: "États d'alimentation du rétroéclairage", en: "Backlight Power States" },
        "rgb.state.boot": { fr: "Démarrage", en: "Boot" },
        "rgb.state.awake": { fr: "Éveillé", en: "Awake" },
        "rgb.state.sleep": { fr: "Veille", en: "Sleep" },
        "rgb.state.shutdown": { fr: "Extinction", en: "Shutdown" },
        "rgb.save_nvram": { fr: "Sauvegarder en mémoire clavier", en: "Save to Keyboard NVRAM" },

        // Battery & Display
        "power.title": { fr: "Batterie & Écran ASUS", en: "Battery Care & Display" },
        "power.subtitle": { fr: "Préservation de la batterie et réglages de la dalle TUF F16", en: "Battery lifespan protection and TUF F16 display controls" },
        "power.battery_care": { fr: "Battery Care — Limite de charge", en: "Battery Care — Charge Limit" },
        "power.battery_desc": { fr: "Limiter la charge à 60% ou 80% sur secteur réduit fortement l'usure chimique des cellules Li-Ion.", en: "Capping charge at 60% or 80% while plugged in significantly extends Li-Ion battery lifespan." },
        "power.preset_60": { fr: "60% · Secteur permanent", en: "60% · Max Lifespan" },
        "power.preset_80": { fr: "80% · Équilibré", en: "80% · Balanced" },
        "power.preset_100": { fr: "100% · Voyage", en: "100% · Full Travel" },
        "power.health": { fr: "Santé batterie", en: "Battery Health" },
        "power.draw": { fr: "Puissance", en: "Power Draw" },
        "power.voltage": { fr: "Tension", en: "Voltage" },
        "power.display_title": { fr: "Écran intégré ASUS TUF F16", en: "ASUS TUF F16 Built-in Display" },
        "power.overdrive_desc": { fr: "Réduit le temps de réponse de la dalle (3 ms) pour limiter le ghosting en jeu (désactivé automatiquement sur batterie si souhaité).", en: "Reduces panel pixel response time (3 ms) to minimize gaming ghosting." },

        // Hotkeys
        "hotkeys.title": { fr: "Touches spéciales & FN", en: "Special & FN Hotkeys" },
        "hotkeys.subtitle": { fr: "Compatibilité Armoury Crate, Aura et touches FN intégrées à Hyprland", en: "Armoury Crate, Aura, and FN keys seamlessly bound in Hyprland" },
        "hotkeys.sync": { fr: "Synchroniser avec Hyprland", en: "Sync with Hyprland" },
        "hotkeys.test": { fr: "Tester", en: "Test" },
        "hotkeys.hint": { fr: "Les raccourcis sont écrits dans ~/.config/caelestia/control-center-binds.lua et chargés automatiquement par hypr-user.lua.", en: "Keybinds are written to ~/.config/caelestia/control-center-binds.lua and automatically sourced by hypr-user.lua." },

        // Settings
        "settings.title": { fr: "Paramètres & Mises à jour", en: "Settings & Updates" },
        "settings.subtitle": { fr: "Mises à jour automatiques Git, langue et informations système", en: "Automatic Git updates, language, and system info" },
        "settings.updates": { fr: "Versionnage & Mises à jour Git", en: "Git Versioning & Auto-Updates" },
        "settings.check_now": { fr: "Vérifier les mises à jour", en: "Check for updates" },
        "settings.up_to_date": { fr: "Application à jour", en: "Up to date" },
        "settings.silent_auto": { fr: "Mise à jour automatique silencieuse", en: "Silent background auto-update" },
        "settings.silent_hint": { fr: "Applique automatiquement git pull lors de la vérification quotidienne systemd.", en: "Automatically runs git pull during the daily systemd user timer check." },
        "settings.language": { fr: "Langue de l'interface", en: "Interface Language" },
        "settings.about": { fr: "À propos", en: "About" },
        "settings.license": { fr: "Licence GNU GPL v3.0 — Logiciel libre et open source", en: "GNU GPL v3.0 License — Free and open source software" }
    })

    function t(key) {
        const entry = dict[key];
        if (!entry)
            return key;
        return entry[lang] || entry["fr"] || key;
    }
}
