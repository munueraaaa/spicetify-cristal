#!/usr/bin/env python3
"""Servicio local para la barra de título del tema Cristal (KDE Plasma).

El tema quita la barra de KWin a Spotify y dibuja la suya. Sus botones, el
doble clic, el arrastre y los bordes piden aquí
(http://127.0.0.1:47811/<token>/<acción>) que KWin actúe sobre la ventana:

  min · max · close           minimizar / maximizar-restaurar / cerrar
  move                        empezar a mover (sigue al ratón)
  resize-n|s|e|w|ne|nw|se|sw  empezar a redimensionar desde ese borde
  end                         soltar (fin de mover / redimensionar)

Mover y redimensionar:
  · Spotify en XWayland (lo que configura install.sh): se le pide a KWin el gesto
    NATIVO con el mensaje estándar _NET_WM_MOVERESIZE, igual que hacen GTK o
    Electron con sus ventanas sin marco. KWin sigue al ratón, sincroniza cada
    fotograma con Spotify (XSync), suelta al soltar el botón y ofrece snap a los
    bordes y ajuste en mosaico como con cualquier otra ventana.
  · Spotify en Wayland (respaldo): en Wayland solo la propia app puede pedir ese
    gesto, así que se carga un script de KWin que sigue la posición del cursor
    (workspace.cursorPosChanged) hasta que llega "end" al soltar el ratón.

Seguridad: solo escucha en 127.0.0.1, exige un token aleatorio (generado por
install.sh) y solo actúa sobre la ventana de Spotify.
"""
import ctypes
import ctypes.util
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

# ── Vía nativa (X11 / XWayland): _NET_WM_MOVERESIZE ──
# Dirección según la especificación EWMH.
MOVERESIZE_DIR = {"nw": 0, "n": 1, "ne": 2, "e": 3, "se": 4, "s": 5, "sw": 6, "w": 7, "move": 8}


class _XClientMessage(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong),
                ("format", ctypes.c_int), ("data", ctypes.c_long * 5)]


class _XEvent(ctypes.Union):
    _fields_ = [("xclient", _XClientMessage), ("pad", ctypes.c_long * 24)]


def _load_x11():
    name = ctypes.util.find_library("X11")
    if not name:
        return None
    x = ctypes.CDLL(name)
    vp, ul, i, ui = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_uint
    P = ctypes.POINTER
    x.XOpenDisplay.restype = vp; x.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x.XCloseDisplay.argtypes = [vp]
    x.XDefaultRootWindow.restype = ul; x.XDefaultRootWindow.argtypes = [vp]
    x.XInternAtom.restype = ul; x.XInternAtom.argtypes = [vp, ctypes.c_char_p, i]
    x.XGetWindowProperty.argtypes = [vp, ul, ul, ctypes.c_long, ctypes.c_long, i, ul,
                                     P(ul), P(i), P(ul), P(ul), P(vp)]
    x.XFree.argtypes = [vp]
    x.XQueryPointer.argtypes = [vp, ul, P(ul), P(ul), P(i), P(i), P(i), P(i), P(ui)]
    x.XSendEvent.argtypes = [vp, ul, i, ctypes.c_long, vp]
    x.XFlush.argtypes = [vp]
    return x


X11 = _load_x11()


def _x_env(fresh: bool = False) -> dict:
    """DISPLAY/XAUTHORITY: del entorno, o del gestor de sesión (si el servicio
    arrancó antes que la sesión gráfica o se ha vuelto a iniciar sesión)."""
    env = {} if fresh else {k: os.environ[k] for k in ("DISPLAY", "XAUTHORITY") if os.environ.get(k)}
    if "DISPLAY" not in env:
        out = subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True, text=True).stdout
        for line in out.splitlines():
            k, _, v = line.partition("=")
            if k in ("DISPLAY", "XAUTHORITY"):
                env[k] = v
    return env


def x11_moveresize(kind: str) -> bool:
    """Pide a KWin mover/redimensionar de forma nativa. False si Spotify no es una ventana X11."""
    if X11 is None:
        return False
    d = None
    for fresh in (False, True):  # 2º intento: entorno recién leído (p. ej. tras volver a iniciar sesión)
        env = _x_env(fresh)
        if "DISPLAY" not in env:
            continue
        if env.get("XAUTHORITY"):
            os.environ["XAUTHORITY"] = env["XAUTHORITY"]
        os.environ["DISPLAY"] = env["DISPLAY"]
        d = X11.XOpenDisplay(env["DISPLAY"].encode())
        if d:
            break
    if not d:
        return False
    try:
        root = X11.XDefaultRootWindow(d)
        atom = lambda n: X11.XInternAtom(d, n.encode(), 0)

        def prop(w, name):
            at, fmt, n, rest, data = ctypes.c_ulong(), ctypes.c_int(), ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_void_p()
            ok = X11.XGetWindowProperty(d, w, atom(name), 0, 4096, 0, 0, ctypes.byref(at), ctypes.byref(fmt),
                                        ctypes.byref(n), ctypes.byref(rest), ctypes.byref(data)) == 0
            return (data, n.value) if ok and data.value else (None, 0)

        data, n = prop(root, "_NET_CLIENT_LIST")
        if not data:
            return False
        wins = [ctypes.cast(data, ctypes.POINTER(ctypes.c_ulong))[k] for k in range(n)]
        X11.XFree(data)
        target = None
        for w in wins:
            data, n = prop(w, "WM_CLASS")
            if data:
                classes = ctypes.string_at(data, n).split(b"\0")
                X11.XFree(data)
                if any(c.lower() == WINDOW_CLASS.encode() for c in classes):
                    target = w
                    break
        if target is None:
            return False
        r, ch = ctypes.c_ulong(), ctypes.c_ulong()
        rx, ry, wx, wy, mask = ctypes.c_int(), ctypes.c_int(), ctypes.c_int(), ctypes.c_int(), ctypes.c_uint()
        X11.XQueryPointer(d, root, ctypes.byref(r), ctypes.byref(ch), ctypes.byref(rx), ctypes.byref(ry),
                          ctypes.byref(wx), ctypes.byref(wy), ctypes.byref(mask))
        ev = _XEvent()
        ev.xclient.type = 33  # ClientMessage
        ev.xclient.window = target
        ev.xclient.message_type = atom("_NET_WM_MOVERESIZE")
        ev.xclient.format = 32
        ev.xclient.data[:] = [rx.value, ry.value, MOVERESIZE_DIR[kind], 1, 1]  # botón 1, origen: aplicación
        X11.XSendEvent(d, root, 0, (1 << 19) | (1 << 20), ctypes.byref(ev))  # SubstructureRedirect|Notify
        X11.XFlush(d)
        return True
    finally:
        X11.XCloseDisplay(d)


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
            # (vía nativa: KWin ya soltó solo; aquí no hay nada que hacer)
            # respaldo Wayland: un instante para el último tamaño pendiente y fuera
            cur = session["name"]
            if cur:
                t = threading.Timer(0.06, lambda: kwin("_unload:" + str(cur)))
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
            if x11_moveresize(edge or mode):
                return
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
