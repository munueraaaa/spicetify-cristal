#!/usr/bin/env bash
# Spicetify Cristal — desinstalador: deja Spotify, el escritorio y los iconos como estaban.
set -uo pipefail

DATA="$HOME/.local/share/spicetify-cristal"
CONF="$HOME/.config/spicetify-cristal"
BACKUP="$DATA/backup"
UNIT="spicetify-cristal-window.service"
RULE="spicetify-cristal"

ok()   { printf '\033[32m✓\033[0m %s\n' "$*"; }

SPICETIFY="$(command -v spicetify || true)"
[ -z "$SPICETIFY" ] && [ -x "$HOME/.spicetify/spicetify" ] && SPICETIFY="$HOME/.spicetify/spicetify"

# ── Spicetify: quitar el tema ──
if [ -n "$SPICETIFY" ]; then
  SPICETIFY_DIR="$(dirname "$("$SPICETIFY" -c)")"
  if [ -d "$SPICETIFY_DIR/Themes/marketplace" ]; then NEXT=marketplace; else NEXT=SpicetifyDefault; fi
  if [ "$("$SPICETIFY" config current_theme 2>/dev/null)" = "Cristal" ]; then
    "$SPICETIFY" config current_theme "$NEXT" >/dev/null
    "$SPICETIFY" apply >/dev/null 2>&1 || true
  fi
  rm -rf "$SPICETIFY_DIR/Themes/Cristal"
  ok "Tema quitado (tema activo: $NEXT)"
fi

# ── Barra de título ──
if systemctl --user list-unit-files "$UNIT" >/dev/null 2>&1; then
  systemctl --user disable --now "$UNIT" >/dev/null 2>&1 || true
  rm -f "$HOME/.config/systemd/user/$UNIT"
  systemctl --user daemon-reload
  ok "Servicio de ventana quitado"
fi
if command -v kwriteconfig6 >/dev/null; then
  for k in Description noborder noborderrule wmclass wmclassmatch; do
    kwriteconfig6 --file kwinrulesrc --group "$RULE" --key "$k" --delete
  done
  RULES="$(kreadconfig6 --file kwinrulesrc --group General --key rules 2>/dev/null | tr ',' '\n' | grep -vx "$RULE" | grep . | paste -sd, -)"
  kwriteconfig6 --file kwinrulesrc --group General --key rules "$RULES"
  kwriteconfig6 --file kwinrulesrc --group General --key count "$(echo "$RULES" | tr ',' '\n' | grep -c .)"
  qdbus6 org.kde.KWin /KWin org.kde.KWin.reconfigure >/dev/null 2>&1 || true
  ok "Regla de ventana quitada"
fi
# Spotify (flatpak) vuelve a Wayland: se restaura el override que hubiera antes
if [ -e "$BACKUP/flatpak-override.done" ]; then
  OVR="$HOME/.local/share/flatpak/overrides/com.spotify.Client"
  if [ -f "$BACKUP/flatpak-override" ]; then cp "$BACKUP/flatpak-override" "$OVR"; else rm -f "$OVR"; fi
  rm -f "$BACKUP/flatpak-override" "$BACKUP/flatpak-override.done"
  ok "Ajustes de flatpak de Spotify restaurados"
fi

# ── Iconos ──
# Solo se regenera una caché de iconos que ya existiera y en un tema completo
# (con index.theme). Con "-t" sobre una carpeta sin index.theme (lo normal en
# ~/.local/share/icons/hicolor) sale una caché casi vacía que esconde iconos.
refresh_icon_cache() {
  if [ -f "$1/index.theme" ] && [ -f "$1/icon-theme.cache" ]; then
    gtk-update-icon-cache -f "$1" >/dev/null 2>&1 || rm -f "$1/icon-theme.cache"
  elif [ ! -f "$1/index.theme" ]; then
    rm -f "$1/icon-theme.cache"
  fi
}
SP="$([ -n "$SPICETIFY" ] && "$SPICETIFY" config spotify_path 2>/dev/null || true)"
if [ -d "$BACKUP/app-icons" ] && [ -n "$SP" ] && [ -d "$SP/icons" ]; then
  cp -a "$BACKUP/app-icons/." "$SP/icons/"
  ok "Icono de la ventana de Spotify restaurado"
fi
if [ -d "$BACKUP/icon-theme" ]; then
  for tdir in "$BACKUP/icon-theme"/*; do
    theme="$(basename "$tdir")"
    dest="$HOME/.local/share/icons/$theme"
    (cd "$tdir" && find . \( -type f -o -type l \) -print) | while read -r rel; do
      rm -f "$dest/$rel"
      mkdir -p "$(dirname "$dest/$rel")"
      cp -a "$tdir/$rel" "$dest/$rel"
    done
    refresh_icon_cache "$dest"
    ok "Tema de iconos «$theme» restaurado"
  done
fi
find "$HOME/.local/share/icons/hicolor" \( -name 'spicetify-cristal.*' -o -name 'com.spotify.Client.png' \) -delete 2>/dev/null
refresh_icon_cache "$HOME/.local/share/icons/hicolor"
if [ -f "$BACKUP/desktop/com.spotify.Client.desktop" ]; then
  cp -a "$BACKUP/desktop/com.spotify.Client.desktop" "$HOME/.local/share/applications/"
else
  rm -f "$HOME/.local/share/applications/com.spotify.Client.desktop"
fi
rm -f "$HOME/.cache/icon-cache.kcache"
ok "Iconos y lanzador restaurados"

rm -rf "$DATA" "$CONF"
case "${XDG_CURRENT_DESKTOP:-}" in
  *KDE*) systemctl --user restart plasma-plasmashell.service 2>/dev/null || true ;;
esac
ok "Desinstalado. Reinicia Spotify."
