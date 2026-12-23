#!/usr/bin/env python3
"""Logo de Spotify cromado: lo genera a partir del icono oficial instalado y lo instala.

No se distribuye el logo de Spotify: este script lee el SVG del icono que ya
tienes (Flatpak de Spotify), cambia el verde por un acabado cromado y lo dibuja
con cairo. Luego lo coloca donde lo busca el escritorio:

  · ~/.local/share/icons/hicolor        (menú, barra de tareas)
  · tu tema de iconos local, si trae su propio icono de Spotify (con copia)
  · los iconos internos de Spotify       (icono de la ventana; con copia)

Uso:
  build-icon.py                 genera e instala
  build-icon.py --only-app      solo vuelve a poner el icono interno de Spotify
                                (tras una actualización de Spotify)
  build-icon.py --preview f.png solo genera la imagen
Requisitos: python3-cairo (pycairo) y python3-pil (Pillow).
"""
import configparser
import glob
import math
import os
import re
import shutil
import subprocess
import sys

import cairo
from PIL import Image

HOME = os.path.expanduser("~")
DATA = os.path.join(HOME, ".local/share/spicetify-cristal")
BACKUP = os.path.join(DATA, "backup")
ICON_NAME = "spicetify-cristal"
SPOTIFY_ICON_NAMES = ("spotify", "spotify-client", "com.spotify.Client", "Spotify",
                      "spotify-linux-48x48", "spotify-linux-512x512")
SOURCES = [
    f"{HOME}/.local/share/flatpak/exports/share/icons/hicolor/scalable/apps/com.spotify.Client.svg",
    "/var/lib/flatpak/exports/share/icons/hicolor/scalable/apps/com.spotify.Client.svg",
]


# ── Mini lector de trazados SVG (M L H V C Z, absolutos y relativos) ──
TOKEN = re.compile(r"[MmLlHhVvCcZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def draw_path(ctx, d):
    toks = TOKEN.findall(d)
    i, cmd = 0, None
    x = y = sx = sy = 0.0

    def num():
        nonlocal i
        v = float(toks[i])
        i += 1
        return v

    while i < len(toks):
        if re.match(r"[A-Za-z]", toks[i]):
            cmd = toks[i]
            i += 1
            if cmd in "Zz":
                ctx.close_path()
                x, y = sx, sy
                continue
        rel = cmd.islower()
        c = cmd.upper()
        if c == "M":
            nx, ny = num(), num()
            x, y = (x + nx, y + ny) if rel else (nx, ny)
            ctx.move_to(x, y)
            sx, sy = x, y
            cmd = "l" if rel else "L"  # pares siguientes = líneas
        elif c == "L":
            nx, ny = num(), num()
            x, y = (x + nx, y + ny) if rel else (nx, ny)
            ctx.line_to(x, y)
        elif c == "H":
            nx = num()
            x = x + nx if rel else nx
            ctx.line_to(x, y)
        elif c == "V":
            ny = num()
            y = y + ny if rel else ny
            ctx.line_to(x, y)
        elif c == "C":
            p = [num() for _ in range(6)]
            if rel:
                p = [p[0] + x, p[1] + y, p[2] + x, p[3] + y, p[4] + x, p[5] + y]
            ctx.curve_to(*p)
            x, y = p[4], p[5]
        else:
            raise ValueError(f"comando SVG no soportado: {cmd}")


def find_source():
    for p in SOURCES:
        if os.path.exists(p):
            return p
    sys.exit("No encuentro el icono de Spotify (¿Spotify instalado con Flatpak?).")


def render(size=1024):
    src = open(find_source()).read()
    waves = re.findall(r'<path\s+id="path477\d"\s+d="([^"]+)"', src)
    m = re.search(r'<path\s+d="(m 1345[^"]+)"', src) or re.search(r'fill:#1ed760[^>]*?d="([^"]+)"', src)
    if len(waves) != 3 or not m:
        sys.exit("El icono de Spotify ha cambiado de formato; no puedo generar el cromado.")
    circle = m.group(1)

    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    ctx = cairo.Context(surf)
    pad = 0.03 * size
    k = (size - 2 * pad) / 113.0          # el círculo ocupa 7..120 en el viewBox de 128
    ctx.translate(pad - 7.25 * k, pad - 7.25 * k)
    ctx.scale(k, k)
    base = ctx.get_matrix()

    def outer():
        ctx.set_matrix(base)
        ctx.transform(cairo.Matrix(0.89062496, 0, 0, 0.89062496, 7, 7))

    # 1) ondas oscuras (se ven a través de los huecos del círculo)
    outer()
    ctx.new_path()
    for d in waves:
        draw_path(ctx, d)
    g = cairo.LinearGradient(0, 0, 0, 128)
    g.add_color_stop_rgb(0, 0x26 / 255, 0x28 / 255, 0x2c / 255)
    g.add_color_stop_rgb(1, 0x0d / 255, 0x0d / 255, 0x0e / 255)
    ctx.set_source(g)
    ctx.fill()

    # 2) círculo con los huecos de las ondas, en cromo
    def circle_path():
        outer()
        ctx.transform(cairo.Matrix(10.666666, 0, 0, -10.666666, 0, 128))
        ctx.transform(cairo.Matrix(0.00716478, 0, 0, 0.00716478, -0.09185512, -0.09186037))
        ctx.new_path()
        draw_path(ctx, circle)
        ctx.set_matrix(base)  # degradados en coordenadas del viewBox 0..128

    ctx.set_fill_rule(cairo.FILL_RULE_WINDING)
    chrome = cairo.LinearGradient(0, 7, 0, 121)
    for off, hexc in ((0, "fbfbfc"), (.35, "d7dadd"), (.62, "aeb2b8"), (.85, "cfd2d6"), (1, "eef0f2")):
        chrome.add_color_stop_rgb(off, *(int(hexc[j:j + 2], 16) / 255 for j in (0, 2, 4)))
    sheen = cairo.LinearGradient(7, 7, 121, 121)
    sheen.add_color_stop_rgba(.18, 1, 1, 1, 0)
    sheen.add_color_stop_rgba(.30, 1, 1, 1, .45)
    sheen.add_color_stop_rgba(.40, 1, 1, 1, 0)
    vig = cairo.RadialGradient(64, 58, 0, 64, 58, 70)
    vig.add_color_stop_rgba(.75, 0, 0, 0, 0)
    vig.add_color_stop_rgba(1, 0, 0, 0, .22)
    for pattern in (chrome, sheen, vig):
        circle_path()
        ctx.set_source(pattern)
        ctx.fill()

    # 3) filo del canto
    ctx.set_matrix(base)
    ctx.arc(64, 64, 56.3, 0, 2 * math.pi)
    ctx.set_source_rgba(0, 0, 0, .35)
    ctx.set_line_width(1)
    ctx.stroke()
    ctx.arc(64, 64, 55.3, 0, 2 * math.pi)
    ctx.set_source_rgba(1, 1, 1, .6)
    ctx.set_line_width(.8)
    ctx.stroke()

    surf.flush()
    w, h = surf.get_width(), surf.get_height()
    return Image.frombuffer("RGBA", (w, h), bytes(surf.get_data()), "raw", "BGRa", 0, 1)


def backup_once(src, dest_dir):
    """Copia el original (también enlaces) solo la primera vez."""
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, os.path.basename(src))
    if not os.path.lexists(dest):
        shutil.copy2(src, dest, follow_symlinks=False)


def spotify_dir():
    try:
        out = subprocess.run(["spicetify", "config", "spotify_path"], capture_output=True, text=True).stdout.strip()
    except FileNotFoundError:
        out = ""
    for p in (out, f"{HOME}/.local/share/flatpak/app/com.spotify.Client/current/active/files/extra/share/spotify"):
        if p and os.path.isdir(os.path.join(p, "icons")):
            return p
    return None


def install_app_icons(img):
    sp = spotify_dir()
    if not sp:
        print("· No encuentro la carpeta de Spotify: me salto el icono de la ventana.")
        return
    icons = os.path.join(sp, "icons")
    if not os.access(icons, os.W_OK):
        print(f"· {icons} no es escribible: me salto el icono de la ventana.")
        return
    for f in glob.glob(os.path.join(icons, "*")):
        backup_once(f, os.path.join(BACKUP, "app-icons"))
    for f in glob.glob(os.path.join(icons, "spotify-linux-*.png")):
        s = int(re.search(r"-(\d+)\.png$", f).group(1))
        img.resize((s, s), Image.LANCZOS).save(f)
    ico = os.path.join(icons, "spotify_icon.ico")
    if os.path.exists(ico):
        img.save(ico, sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
    print("✓ Icono de la ventana de Spotify")


def current_icon_theme():
    for f in (f"{HOME}/.config/kdeglobals", f"{HOME}/.config/kdedefaults/kdeglobals"):
        cp = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            cp.read(f)
            t = cp.get("Icons", "Theme", fallback=None)
            if t:
                return t
        except configparser.Error:
            pass
    return None


def install_desktop_icons(img, svg_png_path):
    H = f"{HOME}/.local/share/icons/hicolor"
    for s in (512, 256, 128, 64, 48, 32, 24, 16):
        d = f"{H}/{s}x{s}/apps"
        os.makedirs(d, exist_ok=True)
        small = img.resize((s, s), Image.LANCZOS)
        for n in (ICON_NAME, "com.spotify.Client"):
            small.save(f"{d}/{n}.png")
    print("✓ Iconos hicolor (menú y barra de tareas)")

    theme = current_icon_theme()
    tdir = f"{HOME}/.local/share/icons/{theme}" if theme else None
    if tdir and os.path.isdir(tdir):
        hits = [p for n in SPOTIFY_ICON_NAMES for p in glob.glob(f"{tdir}/**/{n}.*", recursive=True)]
        for p in hits:
            rel = os.path.relpath(os.path.dirname(p), tdir)
            backup_once(p, os.path.join(BACKUP, "icon-theme", theme, rel))
            os.remove(p)
            base = os.path.splitext(p)[0]
            if p.endswith(".svg"):
                # SVG que envuelve el PNG: sirve como icono escalable
                import base64, io
                buf = io.BytesIO()
                img.resize((256, 256), Image.LANCZOS).save(buf, "PNG", optimize=True)
                b64 = base64.b64encode(buf.getvalue()).decode()
                open(p, "w").write(
                    '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                    f'width="256" height="256" viewBox="0 0 256 256"><image width="256" height="256" '
                    f'href="data:image/png;base64,{b64}" xlink:href="data:image/png;base64,{b64}"/></svg>')
            else:
                m = re.search(r"(\d+)", rel)
                s = int(m.group(1)) if m else 256
                img.resize((s, s), Image.LANCZOS).save(base + ".png")
        if hits:
            print(f"✓ Tema de iconos «{theme}»: {len(hits)} icono(s) de Spotify sustituidos (original en {BACKUP})")
        subprocess.run(["gtk-update-icon-cache", "-f", "-t", tdir], capture_output=True)
    elif theme:
        print(f"· Tu tema de iconos «{theme}» es del sistema: si sigue saliendo el icono verde, "
              "cambia el icono de Spotify a mano (clic derecho en el lanzador → Editar aplicación).")
    subprocess.run(["gtk-update-icon-cache", "-f", "-t", H], capture_output=True)
    try:
        os.remove(f"{HOME}/.cache/icon-cache.kcache")
    except FileNotFoundError:
        pass

    # lanzador .desktop propio con el icono nuevo
    for src in (f"{HOME}/.local/share/flatpak/exports/share/applications/com.spotify.Client.desktop",
                "/var/lib/flatpak/exports/share/applications/com.spotify.Client.desktop"):
        if os.path.exists(src):
            dst = f"{HOME}/.local/share/applications/com.spotify.Client.desktop"
            if os.path.exists(dst):
                backup_once(dst, os.path.join(BACKUP, "desktop"))
            text = re.sub(r"(?m)^Icon=.*$", f"Icon={ICON_NAME}", open(src).read())
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, "w").write(text)
            print("✓ Lanzador de Spotify con el icono nuevo")
            break


def main():
    args = sys.argv[1:]
    img = render()
    os.makedirs(DATA, exist_ok=True)
    png = os.path.join(DATA, f"{ICON_NAME}.png")
    img.save(png)
    if args[:1] == ["--preview"]:
        img.save(args[1])
        print(args[1])
        return
    install_app_icons(img)
    if args[:1] != ["--only-app"]:
        install_desktop_icons(img, png)


if __name__ == "__main__":
    main()
