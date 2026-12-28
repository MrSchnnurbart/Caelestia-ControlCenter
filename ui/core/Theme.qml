pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id: root

    property string schemeName: "Caelestia"
    property string mode: "dark"

    // Material 3 colour tokens — live-synced from ~/.local/state/caelestia/scheme.json
    property color background: "#130d0e"
    property color surface: "#130d0e"
    property color surfaceDim: "#130d0e"
    property color surfaceBright: "#36292c"
    property color surfaceContainerLowest: "#0a0607"
    property color surfaceContainerLow: "#191113"
    property color surfaceContainer: "#21171a"
    property color surfaceContainerHigh: "#271d20"
    property color surfaceContainerHighest: "#2f2226"

    property color m3onSurface: "#f6e0e4"
    property color m3onSurfaceVariant: "#baa6aa"
    property color outline: "#827175"
    property color outlineVariant: "#534448"

    property color primary: "#f3b6c7"
    property color m3onPrimary: "#5e3341"
    property color primaryContainer: "#734554"
    property color m3onPrimaryContainer: "#ffdae3"

    property color secondary: "#e3bdc6"
    property color m3onSecondary: "#533941"
    property color secondaryContainer: "#4e343c"
    property color m3onSecondaryContainer: "#dbb6bf"

    property color tertiary: "#ffe7fc"
    property color m3onTertiary: "#6f4d70"
    property color tertiaryContainer: "#fed2fd"
    property color m3onTertiaryContainer: "#664568"

    property color error: "#f97386"
    property color m3onError: "#490013"
    property color errorContainer: "#871c34"
    property color m3onErrorContainer: "#ff97a3"

    property color success: "#b5ccba"
    property color m3onSuccess: "#213528"
    property color successContainer: "#374b3e"
    property color m3onSuccessContainer: "#d1e9d6"

    property color warning: "#ffb77c"
    property color warningContainer: "#5d3b18"

    // Typography & Material 3 Expressive geometry tokens
    readonly property string fontSans: googleSansLoader.status === FontLoader.Ready ? googleSansLoader.name : "Sans"
    readonly property string fontMono: "JetBrainsMono Nerd Font, monospace"
    readonly property string fontIcons: "Material Symbols Rounded"

    readonly property int rSmall: 10
    readonly property int rMedium: 16
    readonly property int rLarge: 22
    readonly property int rExtraLarge: 28
    readonly property int rFull: 999

    readonly property int animFast: 160
    readonly property int animNormal: 260
    readonly property int animSlow: 420

    function hex(c) {
        return c ? ("#" + c.toString().replace(/^#/, "")) : "#f3b6c7";
    }

    function primaryHex() {
        return Qt.color(root.primary).toString();
    }

    function _applyColours(obj) {
        if (!obj)
            return;
        const c = obj.colours || obj;
        if (obj.name)
            root.schemeName = obj.name;
        if (obj.mode)
            root.mode = obj.mode;

        const map = [
            "background", "surface", "surfaceDim", "surfaceBright",
            "surfaceContainerLowest", "surfaceContainerLow", "surfaceContainer",
            "surfaceContainerHigh", "surfaceContainerHighest",
            "onSurface", "onSurfaceVariant", "outline", "outlineVariant",
            "primary", "onPrimary", "primaryContainer", "onPrimaryContainer",
            "secondary", "onSecondary", "secondaryContainer", "onSecondaryContainer",
            "tertiary", "onTertiary", "tertiaryContainer", "onTertiaryContainer",
            "error", "onError", "errorContainer", "onErrorContainer",
            "success", "onSuccess", "successContainer", "onSuccessContainer"
        ];
        for (let i = 0; i < map.length; ++i) {
            const k = map[i];
            const prop = k.startsWith("on") ? ("m3" + k) : k;
            if (c[k] && root[prop] !== undefined)
                root[prop] = root.hex(c[k]);
        }
    }

    FontLoader {
        id: googleSansLoader
        source: "file:///etc/xdg/quickshell/caelestia/assets/google-sans-flex/GoogleSansFlex-VariableFont_GRAD,ROND,opsz,slnt,wdth,wght.ttf"
    }

    FileView {
        id: schemeWatcher
        path: (Quickshell.env("XDG_STATE_HOME") || (Quickshell.env("HOME") + "/.local/state")) + "/caelestia/scheme.json"
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: {
            try {
                root._applyColours(JSON.parse(text()));
            } catch (e) {
                console.warn("Caelestia ControlCenter: unable to parse scheme.json:", e);
            }
        }
    }
}
