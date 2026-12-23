#!/usr/bin/env bash
# Spicetify Cristal — instalador
# https://github.com/munueraaaa/spicetify-cristal
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
DATA="$HOME/.local/share/spicetify-cristal"
CONF="$HOME/.config/spicetify-cristal"
UNIT="spicetify-cristal-window.service"
RULE="spicetify-cristal"
PY="/usr/bin/python3"; [ -x "$PY" ] || PY="python3"

TITLEBAR=1
ICON=1
XWAYLAND=1
TITLE=""

usage() {
  cat <<EOF
Uso: ./install.sh [opciones]

  --titulo "texto"   texto de la barra de título (por defecto: follow the m3tk0d)
  --sin-barra        no instalar la barra de título propia (deja la de tu escritorio)
  --sin-icono        no cambiar el icono de Spotify
  --wayland          no pasar Spotify (flatpak) a XWayland; mover y redimensionar
                     usarán el método de respaldo, menos fino
  -h, --help         esta ayuda
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --titulo) TITLE="${2:?falta el texto}"; shift 2 ;;
    --sin-barra) TITLEBAR=0; shift ;;
    --sin-icono) ICON=0; shift ;;
    --wayland) XWAYLAND=0; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Opción desconocida: $1"; usage; exit 1 ;;
  esac
done

say()  { printf '\033[1;37m▸ %s\033[0m\n' "$*"; }
ok()   { printf '\033[32m✓\033[0m %s\n' "$*"; }
warn() { printf '\033[33m!\033[0m %s\n' "$*"; }
die()  { printf '\033[31m✗ %s\033[0m\n' "$*"; exit 1; }

# ── Comprobaciones ──
SPICETIFY="$(command -v spicetify || true)"
[ -z "$SPICETIFY" ] && [ -x "$HOME/.spicetify/spicetify" ] && SPICETIFY="$HOME/.spicetify/spicetify"
[ -n "$SPICETIFY" ] || die "No encuentro Spicetify. Instálalo primero: https://spicetify.app/docs/getting-started"
"$SPICETIFY" config spotify_path >/dev/null 2>&1 || die "Spicetify no está configurado (spotify_path). Mira el README."
SPICETIFY_DIR="$(dirname "$("$SPICETIFY" -c)")"
THEME_DIR="$SPICETIFY_DIR/Themes/Cristal"

IS_KDE=0
case "${XDG_CURRENT_DESKTOP:-}" in *KDE*) IS_KDE=1 ;; esac
if [ "$TITLEBAR" = 1 ]; then
  if [ "$IS_KDE" = 1 ] && command -v qdbus6 >/dev/null && command -v kwriteconfig6 >/dev/null; then :; else
    warn "La barra de título propia necesita KDE Plasma 6 (qdbus6, kwriteconfig6). Me la salto."
    TITLEBAR=0
  fi
fi
if [ "$ICON" = 1 ] && ! "$PY" -c "import cairo, PIL" 2>/dev/null; then
  warn "Para el icono cromado hacen falta python3-cairo y python3-pil (sudo apt install python3-cairo python3-pil). Me lo salto."
  ICON=0
fi

# ── Tema ──
say "Instalando el tema en $THEME_DIR"
mkdir -p "$THEME_DIR" "$DATA"
cp "$HERE/theme/Cristal/color.ini" "$HERE/theme/Cristal/user.css" "$THEME_DIR/"
cp "$HERE/theme/Cristal/theme.js" "$THEME_DIR/theme.js"
if [ -n "$TITLE" ]; then
  "$PY" - "$THEME_DIR/theme.js" "$TITLE" <<'PYEOF'
import json, re, sys
p, title = sys.argv[1], sys.argv[2]
s = open(p, encoding="utf-8").read()
s = re.sub(r'const CRISTAL_TITLE = ".*?";', "const CRISTAL_TITLE = " + json.dumps(title, ensure_ascii=False) + ";", s, count=1)
open(p, "w", encoding="utf-8").write(s)
PYEOF
fi
ok "Tema copiado"

# ── Barra de título (KDE) ──
if [ "$TITLEBAR" = 1 ]; then
  say "Barra de título propia"
  mkdir -p "$CONF"
  if [ ! -s "$CONF/token" ]; then
    "$PY" -c "import secrets; print(secrets.token_hex(16))" > "$CONF/token"
  fi
  chmod 600 "$CONF/token"
  sed -i "s/__CRISTAL_TOKEN__/$(cat "$CONF/token")/" "$THEME_DIR/theme.js"

  cp "$HERE/window/cristal-window.py" "$DATA/"
  mkdir -p "$HOME/.config/systemd/user"
  cp "$HERE/window/$UNIT" "$HOME/.config/systemd/user/"
  systemctl --user daemon-reload
  systemctl --user enable "$UNIT" >/dev/null 2>&1
  systemctl --user restart "$UNIT"
  ok "Servicio local de ventana ($UNIT, solo 127.0.0.1)"

  # Regla de KWin: Spotify sin la barra de la ventana (la dibuja el tema)
  kwriteconfig6 --file kwinrulesrc --group "$RULE" --key Description "Spotify sin barra de KWin (Spicetify Cristal)"
  kwriteconfig6 --file kwinrulesrc --group "$RULE" --key noborder --type bool true
  kwriteconfig6 --file kwinrulesrc --group "$RULE" --key noborderrule 2
  # Wayland nativo: clase "spotify"; XWayland: "Spotify" -> expresión regular
  kwriteconfig6 --file kwinrulesrc --group "$RULE" --key wmclass '^[Ss]potify$'
  kwriteconfig6 --file kwinrulesrc --group "$RULE" --key wmclassmatch 3
  RULES="$(kreadconfig6 --file kwinrulesrc --group General --key rules 2>/dev/null || true)"
  case ",$RULES," in
    *",$RULE,"*) ;;
    *) RULES="${RULES:+$RULES,}$RULE" ;;
  esac
  kwriteconfig6 --file kwinrulesrc --group General --key rules "$RULES"

  # Spotify (flatpak) en XWayland: así KWin puede mover y redimensionar la
  # ventana sin marco de forma nativa (_NET_WM_MOVERESIZE), igual que cualquier
  # otra app: sigue al ratón sincronizado con Spotify, suelta al instante y
  # ofrece snap a los bordes. En Wayland solo la propia app podría pedirlo.
  OVR="$HOME/.local/share/flatpak/overrides/com.spotify.Client"
  if [ "$XWAYLAND" = 1 ] && command -v flatpak >/dev/null && flatpak info com.spotify.Client >/dev/null 2>&1; then
    mkdir -p "$DATA/backup"
    if [ ! -e "$DATA/backup/flatpak-override.done" ]; then
      [ -f "$OVR" ] && cp "$OVR" "$DATA/backup/flatpak-override" || rm -f "$DATA/backup/flatpak-override"
      touch "$DATA/backup/flatpak-override.done"
    fi
    flatpak override --user --socket=x11 --nosocket=wayland com.spotify.Client
    ok "Spotify (flatpak) usará XWayland: mover y redimensionar nativos de KWin (efecto al reabrir Spotify)"
  fi
  kwriteconfig6 --file kwinrulesrc --group General --key count "$(echo "$RULES" | tr ',' '\n' | grep -c .)"
  qdbus6 org.kde.KWin /KWin org.kde.KWin.reconfigure >/dev/null 2>&1 || true
  ok "Regla de ventana «Spotify sin barra de KWin (Spicetify Cristal)»"
fi

# ── Spicetify ──
say "Aplicando con Spicetify"
"$SPICETIFY" config current_theme Cristal color_scheme Base inject_css 1 replace_colors 1 inject_theme_js 1 >/dev/null
if ! "$SPICETIFY" apply >/dev/null 2>&1; then
  "$SPICETIFY" backup apply >/dev/null 2>&1 || die "spicetify apply ha fallado. Prueba: spicetify backup apply"
fi
ok "Spicetify aplicado"

# ── Icono cromado ──
cp "$HERE/icon/build-icon.py" "$HERE/reapply.sh" "$DATA/"
chmod +x "$DATA/reapply.sh"
if [ "$ICON" = 1 ]; then
  say "Icono cromado"
  "$PY" "$DATA/build-icon.py"
  if [ "$IS_KDE" = 1 ]; then
    systemctl --user restart plasma-plasmashell.service 2>/dev/null && ok "Panel de Plasma recargado (parpadea un momento)" || true
  fi
fi

echo
ok "Listo. Abre (o reinicia) Spotify."
echo "  Tras cada actualización de Spotify: $DATA/reapply.sh"
echo "  Desinstalar: ./uninstall.sh"
