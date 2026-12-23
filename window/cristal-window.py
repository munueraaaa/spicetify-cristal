#!/usr/bin/env python3
"""Servicio local para la barra de título del tema Cristal (KDE Plasma).

El tema quita la barra de KWin a Spotify y dibuja la suya. Sus botones, el
doble clic, el arrastre y los bordes piden aquí
(http://127.0.0.1:47811/<token>/<acción>) que KWin actúe sobre la ventana:

  min · max · close           minimizar / maximizar-restaurar / cerrar
  move                        empezar a mover (sigue al ratón)
  resize-n|s|e|w|ne|nw|se|sw  empezar a redimensionar desde ese borde
  end                         soltar (fin de mover / redimensionar)

Mover y redimensionar cargan un script de KWin que sigue la posición real del
cursor (workspace.cursorPosChanged) hasta que llega "end" al soltar el ratón.

Seguridad: solo escucha en 127.0.0.1, exige un token aleatorio (generado por
install.sh) y solo actúa sobre la ventana de Spotify.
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
EDGES = ("n", "s", "e", "w", "ne", "nw", "se", "sw")
SLOTS = {
    "min": "slotWindowMinimize",
    "max": "slotWindowMaximize",
    "close": "slotWindowClose",
}
SESSIONS = {"move"} | {f"resize-{e}" for e in EDGES}
ACTIONS = set(SLOTS) | SESSIONS | {"end"}

FIND = """
let win = null;
for (const w of workspace.windowList()) {
  // Wayland: "spotify"; XWayland: "Spotify"
  if (String(w.resourceClass).toLowerCase() === "%(cls)s" && w.normalWindow) { win = w; break; }
}
"""
# Acción puntual. (Los atajos globales "Window ..." actúan sobre la ventana
# activa, que puede no ser Spotify; así se apunta siempre a la correcta.)
SLOT_SCRIPT = FIND + """
if (win) {
  if (win.minimized && "%(slot)s" !== "slotWindowMinimize") win.minimized = false;
  workspace.activeWindow = win;
  workspace.%(slot)s();
}
"""
# Sesión de mover / redimensionar: sigue al cursor hasta que se descarga.
SESSION_SCRIPT = FIND + """
if (win) {
  const mode = "%(mode)s";
  const edge = "%(edge)s";
  // copiar por valor: workspace.cursorPos es un objeto vivo que se actualiza solo
  const p0 = workspace.cursorPos;
  const c0 = { x: p0.x, y: p0.y };
  let g = win.frameGeometry;
  if (mode === "move" && win.maximizeMode !== 0) {
    // arrastrar una ventana maximizada la restaura bajo el cursor
    const rx = (c0.x - g.x) / g.width;
    win.setMaximize(false, false);
    g = win.frameGeometry;
    win.frameGeometry = { x: Math.round(c0.x - rx * g.width), y: c0.y - 20, width: g.width, height: g.height };
    g = win.frameGeometry;
  }
  const s = { x: g.x, y: g.y, width: g.width, height: g.height };
  const minW = Math.max(win.minSize.width || 0, 400);
  const minH = Math.max(win.minSize.height || 0, 300);
  workspace.activeWindow = win;
  // Al ritmo del cliente: no se pide un tamaño nuevo hasta que Spotify ha pintado
  // el anterior (frameGeometryChanged). Si no, se acumulan peticiones, Spotify va
  // por detrás y se ven fotogramas cortados. Mover es instantáneo: va directo.
  let busy = false, sentAt = 0, pending = null;
  function apply(g) { busy = true; sentAt = Date.now(); win.frameGeometry = g; }
  win.frameGeometryChanged.connect(function () {
    busy = false;
    if (pending) { const g = pending; pending = null; apply(g); }
  });
  workspace.cursorPosChanged.connect(function () {
    const c = workspace.cursorPos;
    const dx = c.x - c0.x, dy = c.y - c0.y;
    let x = s.x, y = s.y, width = s.width, height = s.height;
    if (mode === "move") {
      win.frameGeometry = { x: s.x + dx, y: s.y + dy, width: s.width, height: s.height };
      return;
    }
    if (edge.indexOf("e") >= 0) width = Math.max(minW, s.width + dx);
    if (edge.indexOf("s") >= 0) height = Math.max(minH, s.height + dy);
    if (edge.indexOf("w") >= 0) { width = Math.max(minW, s.width - dx); x = s.x + s.width - width; }
    if (edge.indexOf("n") >= 0) { height = Math.max(minH, s.height - dy); y = s.y + s.height - height; }
    const g = { x: x, y: y, width: width, height: height };
    if (!busy || Date.now() - sentAt > 120) { pending = null; apply(g); } else pending = g;
  });
}
"""
counter = itertools.count()
lock = threading.Lock()
TMP = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir(), "spicetify-cristal")
os.makedirs(TMP, exist_ok=True)
for _f in os.listdir(TMP):
    os.remove(os.path.join(TMP, _f))
session = {"name": None, "path": None, "timer": None}


def qdbus(*args: str) -> str:
    return subprocess.run(["qdbus6", "org.kde.KWin", *args],
                          capture_output=True, text=True, timeout=5).stdout.strip()


def unload(name: str, path: str) -> None:
    qdbus("/Scripting", "org.kde.kwin.Scripting.unloadScript", name)
    if path and os.path.exists(path):
        os.remove(path)


def load(code: str, tag: str):
    n = next(counter)
    path = f"{TMP}/{tag}-{n}.js"
    with open(path, "w") as f:
        f.write(code)
    name = f"spicetifycristal{os.getpid()}x{n}"
    sid = qdbus("/Scripting", "org.kde.kwin.Scripting.loadScript", path, name)
    if sid.lstrip("-").isdigit() and int(sid) >= 0:
        qdbus(f"/Scripting/Script{sid}", "org.kde.kwin.Script.run")
    return name, path


def end_session() -> None:
    if session["timer"]:
        session["timer"].cancel()
    if session["name"]:
        unload(session["name"], session["path"])
    session.update(name=None, path=None, timer=None)


def kwin(action: str) -> None:
    with lock:
        if action == "end":
            # deja que se aplique el último tamaño pendiente antes de descargar
            cur = session["name"]
            t = threading.Timer(0.25, lambda: kwin("_unload:" + str(cur)))
            t.daemon = True
            t.start()
        elif action.startswith("_unload:"):
            if session["name"] and action == "_unload:" + session["name"]:
                end_session()  # (si ya empezó otra sesión, no se toca)
        elif action in SLOTS:
            end_session()
            name, path = load(SLOT_SCRIPT % {"cls": WINDOW_CLASS, "slot": SLOTS[action]}, action)
            threading.Timer(1.0, unload, args=(name, path)).start()
        elif action in SESSIONS:
            end_session()
            mode, _, edge = action.partition("-")
            name, path = load(SESSION_SCRIPT % {"cls": WINDOW_CLASS, "mode": mode, "edge": edge}, action)
            # por si nunca llega "end" (p. ej. Spotify se cierra a mitad)
            t = threading.Timer(30.0, lambda: kwin("end"))
            t.daemon = True
            t.start()
            session.update(name=name, path=path, timer=t)


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        parts = self.path.split("?")[0].strip("/").split("/")
        ok = len(parts) == 2 and parts[0] == TOKEN and parts[1] in ACTIONS
        self.send_response(204 if ok else 404)
        self.end_headers()
        if ok:
            threading.Thread(target=kwin, args=(parts[1],), daemon=True).start()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
