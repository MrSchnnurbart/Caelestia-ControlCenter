#!/usr/bin/env bash
# Caelestia ControlCenter — Clean Uninstaller
set -euo pipefail

PURGE=false
if [[ "${1:-}" == "--purge" ]]; then
    PURGE=true
fi

BIN_CLI="/usr/local/bin/caelestia-cc"
BIN_DAEMON="/usr/local/bin/caelestia-controlcenterd"
SERVICE_DST="/etc/systemd/system/caelestia-controlcenterd.service"
SLEEP_HOOK_DST="/usr/lib/systemd/system-sleep/caelestia-controlcenter"
USER_SYSTEMD_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"
CAELESTIA_CONF_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/caelestia"
HYPR_USER_LUA="$CAELESTIA_CONF_DIR/hypr-user.lua"
HYPR_BINDS_LUA="$CAELESTIA_CONF_DIR/control-center-binds.lua"
MARKER_START="-- >>> caelestia-controlcenter >>>"
MARKER_END="-- <<< caelestia-controlcenter <<<"

info() { printf "\033[1;35m[Caelestia-CC]\033[0m %s\n" "$*"; }
ok()   { printf "\033[1;32m[OK]\033[0m %s\n" "$*"; }

info "Arrêt et suppression du timer utilisateur..."
systemctl --user disable --now caelestia-controlcenter-update.timer 2>/dev/null || true
rm -f "$USER_SYSTEMD_DIR/caelestia-controlcenter-update.service" \
      "$USER_SYSTEMD_DIR/caelestia-controlcenter-update.timer"
systemctl --user daemon-reload 2>/dev/null || true

info "Arrêt et suppression du daemon matériel système..."
sudo systemctl disable --now caelestia-controlcenterd.service 2>/dev/null || true
sudo rm -f "$SERVICE_DST" "$SLEEP_HOOK_DST" "$BIN_CLI" "$BIN_DAEMON"
sudo systemctl daemon-reload 2>/dev/null || true

info "Suppression du lanceur .desktop et de l'icône..."
rm -f "$APPS_DIR/caelestia-controlcenter.desktop" \
      "$ICONS_DIR/caelestia-controlcenter.svg" \
      "$HYPR_BINDS_LUA" \
      "$CAELESTIA_CONF_DIR/.touchpad-disabled" \
      "$CAELESTIA_CONF_DIR/.display-mode"

if [[ -f "$HYPR_USER_LUA" ]] && grep -Fq "$MARKER_START" "$HYPR_USER_LUA"; then
    python3 - "$HYPR_USER_LUA" "$MARKER_START" "$MARKER_END" <<'PY'
import sys
from pathlib import Path

p = Path(sys.argv[1])
start, end = sys.argv[2], sys.argv[3]
lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
out = []
skip = False
for line in lines:
    if start in line:
        skip = True
        continue
    if skip:
        if end in line:
            skip = False
        continue
    out.append(line)
p.write_text("".join(out).rstrip() + "\n", encoding="utf-8")
PY
    ok "Bloc raccourcis retiré de $HYPR_USER_LUA."
fi

if command -v hyprctl >/dev/null 2>&1 && [[ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]]; then
    hyprctl reload >/dev/null 2>&1 || true
fi

if [[ "$PURGE" == "true" ]]; then
    info "Suppression des profils et fichiers de configuration (--purge)..."
    sudo rm -rf /etc/caelestia-controlcenter
    rm -f "$CAELESTIA_CONF_DIR/control-center.json"
    ok "Configuration purgée."
else
    info "Profils conservés (/etc/caelestia-controlcenter & ~/.config/caelestia/control-center.json). Relancez avec --purge pour tout effacer."
fi

ok "Caelestia ControlCenter a été désinstallé proprement."
