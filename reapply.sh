#!/usr/bin/env bash
# Spicetify Cristal — volver a aplicar tras una actualización de Spotify
set -euo pipefail
DATA="$HOME/.local/share/spicetify-cristal"
PY="/usr/bin/python3"; [ -x "$PY" ] || PY="python3"
SPICETIFY="$(command -v spicetify || echo "$HOME/.spicetify/spicetify")"

pkill -f 'extra/share/spotif[y]/spotify' 2>/dev/null && sleep 2 || true
"$SPICETIFY" backup apply || "$SPICETIFY" apply
if [ -f "$DATA/build-icon.py" ] && "$PY" -c "import cairo, PIL" 2>/dev/null; then
  "$PY" "$DATA/build-icon.py" --only-app
fi
echo "✓ Cristal vuelto a aplicar. Abre Spotify."
