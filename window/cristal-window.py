#!/usr/bin/env python3
"""Servicio local para la barra de título del tema Cristal (KDE Plasma).

El tema dibuja su propia barra dentro de Spotify; sus botones, el doble clic
y el arrastre piden aquí (http://127.0.0.1:47811/<token>/<acción>) que KWin
minimice, maximice, cierre o empiece a mover la ventana de Spotify.

Seguridad: solo escucha en 127.0.0.1, exige un token aleatorio (generado por
install.sh) y solo sabe hacer esas cuatro acciones sobre la ventana de Spotify.
"""
import http.server
import itertools
import os
import subprocess
import tempfile
import threading

PORT = int(os.environ.get("CRISTAL_WINDOW_PORT", "47811"))
TOKEN_FILE = os.path.expanduser("~/.config/spicetify-cristal/token")
TOKEN = open(TOKEN_FILE).read().strip()
WINDOW_CLASS = "spotify"
SLOTS = {
    "min": "slotWindowMinimize",
    "max": "slotWindowMaximize",
    "close": "slotWindowClose",
    "move": "slotWindowMove",
}
# Script de KWin de un solo uso: activa la ventana de Spotify y lanza la acción.
# (Los atajos globales "Window ..." actúan sobre la ventana activa, que puede no
# ser Spotify; así se apunta siempre a la correcta.)
KWIN_SCRIPT = """
for (const w of workspace.windowList()) {
  // Wayland: "spotify"; XWayland: "Spotify"
  if (String(w.resourceClass).toLowerCase() === "%(cls)s" && w.normalWindow) {
    if (w.minimized && "%(slot)s" !== "slotWindowMinimize") w.minimized = false;
    workspace.activeWindow = w;
    workspace.%(slot)s();
    break;
  }
}
"""
counter = itertools.count()
lock = threading.Lock()
TMP = tempfile.mkdtemp(prefix="spicetify-cristal-")


def qdbus(*args: str) -> str:
    return subprocess.run(["qdbus6", "org.kde.KWin", *args],
                          capture_output=True, text=True, timeout=5).stdout.strip()


def cleanup(name: str, path: str) -> None:
    qdbus("/Scripting", "org.kde.kwin.Scripting.unloadScript", name)
    if os.path.exists(path):
        os.remove(path)


def kwin(action: str) -> None:
    with lock:
        n = next(counter)
        path = f"{TMP}/{action}-{n}.js"
        with open(path, "w") as f:
            f.write(KWIN_SCRIPT % {"cls": WINDOW_CLASS, "slot": SLOTS[action]})
        name = f"spicetifycristal{os.getpid()}x{n}"
        sid = qdbus("/Scripting", "org.kde.kwin.Scripting.loadScript", path, name)
        if sid.lstrip("-").isdigit() and int(sid) >= 0:
            qdbus(f"/Scripting/Script{sid}", "org.kde.kwin.Script.run")
        threading.Timer(1.0, cleanup, args=(name, path)).start()


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        parts = self.path.split("?")[0].strip("/").split("/")
        ok = len(parts) == 2 and parts[0] == TOKEN and parts[1] in SLOTS
        self.send_response(204 if ok else 404)
        self.end_headers()
        if ok:
            threading.Thread(target=kwin, args=(parts[1],), daemon=True).start()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
