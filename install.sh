#!/usr/bin/env bash
# Caelestia ControlCenter — Installer (Arch Linux / Hyprland / Caelestia Shell)
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_ID="caelestia-controlcenter"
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

info()  { printf "\033[1;35m[Caelestia-CC]\033[0m %s\n" "$*"; }
ok()    { printf "\033[1;32m[OK]\033[0m %s\n" "$*"; }
warn()  { printf "\033[1;33m[WARN]\033[0m %s\n" "$*"; }
err()   { printf "\033[1;31m[ERROR]\033[0m %s\n" "$*" >&2; }

if [[ "$EUID" -eq 0 ]]; then
    err "Ne lance pas install.sh en root directement : lance-le avec ton utilisateur normal (sudo sera demandé automatiquement)."
    exit 1
fi

info "Vérification des dépendances..."
missing=()
for dep in python3 git; do
    command -v "$dep" >/dev/null 2>&1 || missing+=("$dep")
done
if ! command -v qs >/dev/null 2>&1 && ! command -v quickshell >/dev/null 2>&1; then
    missing+=("quickshell")
fi
if (( ${#missing[@]} > 0 )); then
    err "Dépendances manquantes : ${missing[*]}"
    echo "Installez-les sous Arch Linux, par ex. : sudo pacman -S python git && paru -S quickshell-git"
    exit 1
fi
ok "Dépendances présentes (python3, quickshell, git)."

# Check wheel group membership for passwordless Unix socket access
if ! id -nG "$USER" | grep -qw wheel; then
    warn "L'utilisateur '$USER' ne fait pas partie du groupe 'wheel'."
    warn "Ajoutez-le avec : sudo usermod -aG wheel $USER (puis reconnectez-vous) pour contrôler le matériel sans mot de passe."
fi

info "Installation des exécutables dans /usr/local/bin (pointant vers $REPO_DIR pour les mises à jour Git)..."
tmp_cli="$(mktemp)"
cat > "$tmp_cli" <<EOF
#!/usr/bin/env bash
export CAELESTIA_CC_ROOT="$REPO_DIR"
export PYTHONPATH="$REPO_DIR/backend\${PYTHONPATH:+:\$PYTHONPATH}"
exec /usr/bin/python3 -m caelestia_cc.cli "\$@"
EOF

tmp_daemon="$(mktemp)"
cat > "$tmp_daemon" <<EOF
#!/usr/bin/env bash
export CAELESTIA_CC_ROOT="$REPO_DIR"
export PYTHONPATH="$REPO_DIR/backend\${PYTHONPATH:+:\$PYTHONPATH}"
exec /usr/bin/python3 -m caelestia_cc.daemon "\$@"
EOF

sudo install -Dm755 "$tmp_cli" "$BIN_CLI"
sudo install -Dm755 "$tmp_daemon" "$BIN_DAEMON"
rm -f "$tmp_cli" "$tmp_daemon"
ok "Installé $BIN_CLI et $BIN_DAEMON."

info "Installation du daemon matériel systemd et du hook de reprise de veille..."
sudo install -Dm644 "$REPO_DIR/systemd/caelestia-controlcenterd.service" "$SERVICE_DST"
sudo install -Dm755 "$REPO_DIR/systemd/caelestia-controlcenter-sleep.sh" "$SLEEP_HOOK_DST"
sudo systemctl daemon-reload
sudo systemctl enable --now caelestia-controlcenterd.service
ok "Service caelestia-controlcenterd.service actif."

info "Installation du lanceur .desktop, de l'icône et du timer de mise à jour Git..."
install -Dm644 "$REPO_DIR/packaging/caelestia-controlcenter.desktop" "$APPS_DIR/caelestia-controlcenter.desktop"
install -Dm644 "$REPO_DIR/packaging/caelestia-controlcenter.svg" "$ICONS_DIR/caelestia-controlcenter.svg"
install -Dm644 "$REPO_DIR/systemd/caelestia-controlcenter-update.service" "$USER_SYSTEMD_DIR/caelestia-controlcenter-update.service"
install -Dm644 "$REPO_DIR/systemd/caelestia-controlcenter-update.timer" "$USER_SYSTEMD_DIR/caelestia-controlcenter-update.timer"
systemctl --user daemon-reload
systemctl --user enable --now caelestia-controlcenter-update.timer
ok "Lanceur et timer quotidien activés."

info "Génération des raccourcis ASUS / FN pour Hyprland (Caelestia Lua)..."
mkdir -p "$CAELESTIA_CONF_DIR"
"$BIN_CLI" sync-binds

touch "$HYPR_USER_LUA"
if ! grep -Fq "$MARKER_START" "$HYPR_USER_LUA"; then
    cat >> "$HYPR_USER_LUA" <<EOF

$MARKER_START
local cc_binds = os.getenv("HOME") .. "/.config/caelestia/control-center-binds.lua"
local cc_f = io.open(cc_binds, "r")
if cc_f then
    cc_f:close()
    dofile(cc_binds)
end
$MARKER_END
EOF
    ok "Bloc raccourcis ajouté proprement dans $HYPR_USER_LUA."
else
    ok "Bloc raccourcis déjà présent dans $HYPR_USER_LUA."
fi

if command -v hyprctl >/dev/null 2>&1 && [[ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]]; then
    hyprctl reload >/dev/null 2>&1 || true
    ok "Hyprland rechargé."
fi

echo
ok "Caelestia ControlCenter installé avec succès !"
echo "  • Lancer l'interface : caelestia-cc (ou touche Armoury Crate)"
echo "  • État matériel      : caelestia-cc status"
echo "  • Mise à jour Git    : caelestia-cc update"
echo "  • Désinstallation    : $REPO_DIR/uninstall.sh"
