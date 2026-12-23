# Cristal · Spotify en cristal

**Tema para [Spicetify](https://spicetify.app) que deja Spotify limpio, translúcido y centrado en la música, sin cambiarle la personalidad.**
Hecho para Linux con KDE Plasma (funciona también fuera de KDE, sin la barra de título propia).

![Cristal en una página de artista](docs/screenshots/artista.png)

<p align="center"><img src="docs/screenshots/barra-titulo.png" width="520" alt="Barra de título cromada: follow the m3tk0d"></p>

> Las capturas tienen difuminados los nombres de la biblioteca y del usuario.

---

## Qué cambia respecto a Spotify normal

**Look**
- La **portada de la canción que suena, muy difuminada, detrás de toda la app**. Cambia con un fundido al pasar de canción. Si no hay nada sonando, el fondo es una aurora suave en verde y azul.
- **Paneles de cristal** semitransparentes (biblioteca, vista principal, panel derecho), con un canto claro y una sombra suave que los despega del fondo.
- **Bordes de ventana definidos:** un filo claro por fuera y oscuro por dentro.
- Se mantienen el verde, la tipografía y la distribución de Spotify, así que la sensación sigue siendo la original.
- **Icono cromado:** el logo de Spotify de siempre, en metal gris en vez de verde. Sale en la barra de tareas, el menú y la ventana.

**Menos ruido**
- **Tu biblioteca es la pantalla principal.** Spotify arranca con la biblioteca desplegada a pantalla completa y la casa vuelve a ella; al elegir algo se recoge sola y lo abre.
- **Botón ✦ Novedades** junto a la casa: solo *New releases for you*, tus artistas favoritos y lo escuchado hace poco (lista blanca). Recomendaciones, éxitos, moods, "Made For", podcasts y promos fuera, incluidos los bloques nuevos que Spotify vaya añadiendo.
- **Se quedan** tus accesos rápidos, "Recommended for today", tus artistas favoritos, tus playlists, tus mixes ("Made For…") y las novedades de artistas que escuchas.
- **Anuncios visuales y promos ocultos:** el anuncio grande de Inicio, los del panel derecho, encuestas, promos de conciertos y botones de Premium y "descargar la app".
- **Fuera botones que sobran:** novedades (la campana), actividad de amigos, explorar y la lista de primeros pasos. En el panel derecho se quita "Related music videos".

**Barra de título propia (KDE Plasma)**
- Sustituye la barra de la ventana, que en Linux pone **"Spotify Free"** y no se puede cambiar.
- En su lugar va un texto cromado, por defecto **`follow the m3tk0d`** (se cambia con `--titulo`), y tres botones grises: minimizar, maximizar y cerrar.
- Funciona como una ventana normal: **doble clic** maximiza o restaura, también en los huecos vacíos de la barra de Spotify; **arrastrar** mueve la ventana (y si está maximizada, la restaura bajo el cursor); y los **bordes y esquinas se estiran** para cambiar el tamaño.

## Lo que NO hace (para que no haya sorpresas)

- **No bloquea los anuncios de audio de Spotify Free.** Solo oculta los anuncios *visuales*. Bloquear el audio va contra las condiciones de Spotify y es lo que más riesgo tiene de que te suspendan la cuenta, así que queda fuera a propósito. Sin anuncios de ningún tipo solo hay Spotify Premium.
- **No descarga música ni toca el DRM.** Usa el cliente oficial de Spotify; Spicetify solo cambia la interfaz.
- **No hace la ventana transparente hasta el escritorio.** Spotify en Linux dibuja la ventana opaca; el efecto cristal lo hace la portada difuminada.

## Qué se ha revisado

- **Cliente oficial + Spicetify, y no un cliente no oficial.** Se descartaron clientes de terceros que descifran el audio por su cuenta, por ejemplo emulando *PlayPlay*, el sistema de claves de Spotify. Spotify persigue esa vía con avisos DMCA y bloqueos, y la cuenta queda en riesgo. Spicetify solo modifica la interfaz del cliente oficial.
- Los scripts de instalación de Spicetify y Marketplace se leyeron antes de ejecutarlos. El CLI se instaló desde las releases oficiales de GitHub.
- **El servicio de la barra de título** escucha solo en `127.0.0.1` y exige un token aleatorio de 128 bits (en `~/.config/spicetify-cristal/token`, con permisos 600). Solo actúa sobre la ventana de Spotify: minimizar, maximizar, cerrar, mover y redimensionar.
- **No se distribuye el logo de Spotify.** `build-icon.py` lo genera en tu PC a partir del icono oficial que ya tienes instalado.
- **Probado en** Ubuntu 26.04, KDE Plasma 6 (Wayland), Spotify 1.2.95 (Flatpak) y Spicetify 2.46.7, con Spotify en Wayland nativo y en XWayland. También se probaron la instalación, la reinstalación (las copias de los iconos originales se conservan) y la desinstalación (todo vuelve a como estaba, sin tocar otras reglas de ventana).

## Requisitos

- Spotify de **Flathub instalado para tu usuario** (`--user`), para que Spicetify pueda escribir en él.
- [Spicetify](https://spicetify.app/docs/getting-started) configurado y aplicado al menos una vez.
- Para el icono: `python3-cairo` y `python3-pil`.
- Para la barra de título: KDE Plasma 6 (`qdbus6`, `kwriteconfig6`) y systemd de usuario.

## Instalación

Si aún no tienes Spotify + Spicetify:

```bash
# 1. Spotify (Flathub, para tu usuario)
flatpak --user install -y flathub com.spotify.Client
flatpak run com.spotify.Client   # ábrelo una vez y ciérralo

# 2. Spicetify
curl -fsSL https://raw.githubusercontent.com/spicetify/cli/main/install.sh | sh
spicetify config \
  spotify_path ~/.local/share/flatpak/app/com.spotify.Client/current/active/files/extra/share/spotify \
  prefs_path  ~/.var/app/com.spotify.Client/config/spotify/prefs
spicetify backup apply
```

Cristal:

```bash
git clone https://github.com/munueraaaa/spicetify-cristal
cd spicetify-cristal
./install.sh
```

Opciones:

| Opción | Qué hace |
|---|---|
| `--titulo "texto"` | Pone tu propio texto en la barra de título |
| `--sin-barra` | No instala la barra de título propia (deja la de tu escritorio) |
| `--wayland` | No pasar Spotify a XWayland (mover/redimensionar con el método de respaldo) |
| `--sin-icono` | No cambia el icono de Spotify |

Recomendado aparte: [Marketplace](https://github.com/spicetify/marketplace) y **Lyrics Plus**, que viene con Spicetify (`spicetify config custom_apps lyrics-plus && spicetify apply`).

## Después de cada actualización de Spotify

Las actualizaciones de Spotify borran los cambios de Spicetify y el icono interno de la ventana. Para volver a ponerlos:

```bash
~/.local/share/spicetify-cristal/reapply.sh
```

## Personalizar

Al principio de `~/.config/spicetify/Themes/Cristal/user.css` hay cuatro valores:

```css
--cristal-blur: 70px;        /* desenfoque de la portada de fondo */
--cristal-dim: 0.55;         /* brillo de la portada (0 = negro) */
--cristal-panel: 0.30;       /* opacidad de los paneles */
--cristal-radius: 12px;      /* esquinas de los paneles */
```

Después de cambiarlos, ejecuta `spicetify apply`. El texto de la barra de título está en `CRISTAL_TITLE`, al principio de `theme.js`, o se elige al instalar con `--titulo`.

## Desinstalar

```bash
./uninstall.sh
```

Quita el tema, el servicio y la regla de ventana. También devuelve los iconos originales (los de tu tema de iconos y los de la ventana de Spotify) y el lanzador.

## Cómo funciona

| Archivo | Qué hace |
|---|---|
| `theme/Cristal/color.ini` | Paleta de Spotify original |
| `theme/Cristal/user.css` | Cristal, fondo, bordes, ocultar anuncios y ruido, estilo de la barra de título |
| `theme/Cristal/theme.js` | Portada de fondo, biblioteca como pantalla principal, botón Novedades, barra de título, doble clic, arrastre y bordes para redimensionar |
| `window/cristal-window.py` | Servicio local: pide a KWin, con un script de un solo uso, que minimice, maximice, cierre, mueva o redimensione la ventana de Spotify |
| `window/spicetify-cristal-window.service` | Servicio de usuario de systemd que arranca con tu sesión |
| `icon/build-icon.py` | Genera el icono cromado desde el SVG oficial de Spotify (cairo) y lo instala, guardando copia de los originales |
| `install.sh` · `uninstall.sh` · `reapply.sh` | Instalar, quitar y volver a aplicar tras una actualización |

Detalles útiles:
- El texto de la barra de KWin ("Spotify Free") lo pone Spotify por dentro y no se puede renombrar. Por eso hay una regla de ventana (*Spotify sin barra de KWin (Spicetify Cristal)*) que quita la barra solo a Spotify, y el tema dibuja una dentro de la app.
- Spotify bloquea el `fetch()` a localhost desde la app, pero las peticiones de imagen sí llegan: los botones llaman al servicio con `new Image().src`.
- El arrastre empieza solo cuando el ratón se ha movido unos píxeles con el botón pulsado. Si empezara al pulsar, el segundo clic se perdería y el doble clic no funcionaría.
- Sin marco de KWin no hay bordes para estirar. El tema pone franjas invisibles de 5 px en los bordes (12 px en las esquinas). Al pulsarlas, el servicio carga un script de KWin que sigue la posición real del cursor (`workspace.cursorPosChanged`) y ajusta el tamaño hasta que sueltas. Mover desde el título funciona igual.
- **Mover y redimensionar son los nativos de KDE.** El instalador pasa Spotify (flatpak) a XWayland y la barra y los bordes del tema le piden a KWin el gesto estándar `_NET_WM_MOVERESIZE`, como hacen GTK o Electron con sus ventanas sin marco. KWin sigue al ratón sincronizado con Spotify (XSync), suelta en el instante en que sueltas el botón y ofrece *snap* a los bordes y mosaico como con cualquier ventana. Con `--wayland` no se toca y se usa un método de respaldo (un script de KWin que sigue al cursor), menos fino.
- Mientras estiras, el contenido de la vista principal se congela y se recoloca una vez al soltar; la biblioteca, el panel derecho y el reproductor siguen vivos.
- Límite conocido: en **Inicio** Spotify tarda ~30-50 ms en recolocar sus estanterías en cada cambio de tamaño, así que ahí estirar va a unos 20 fps. No es del tema: con la barra normal de KDE y sin tema va igual o peor (medido).

## Problemas conocidos

- Si arrastrar o estirar falla en tu sistema, los atajos de KDE funcionan siempre: **Meta + arrastrar** mueve y **Meta + clic derecho + arrastrar** redimensiona.
- Spotify cambia sus clases internas de vez en cuando. Si tras una actualización reaparece algún anuncio o bloque, abre un *issue* con una captura.
- Los bloques de Inicio se filtran por su título, en inglés y español (lista blanca: si Spotify cambia el nombre de uno de los que se quedan, desaparece y hay que añadirlo a `KEEP_SHELVES` en theme.js). Inicio abre directamente el feed *Música* y los bloques se clasifican antes de pintarse, así que no hay parpadeo ni saltos de contenido. Las reglas CSS con `:has()` (caras de evaluar) se sustituyeron por una clase que pone theme.js.
- Rendimiento medido con el protocolo de DevTools (scroll, reposo, clics, 45 navegaciones). En reposo el tema no hace trabajo: no hay temporizadores permanentes. Con el tema el scroll recalcula menos estilos que Spotify sin él (46 frente a 84 ms en 4 s de scroll por Inicio).

## Créditos

Mira [CREDITS.md](CREDITS.md). Resumen: [Spicetify](https://github.com/spicetify/cli), [Spicetify Marketplace](https://github.com/spicetify/marketplace), KDE Plasma/KWin, pycairo y Pillow. La idea de la portada difuminada de fondo es la popularizada por temas como [Hazy](https://github.com/Astromations/Hazy) y [Lucid](https://github.com/sanoojes/spicetify-lucid), con código propio.

## Aviso

Proyecto independiente, **sin relación con Spotify AB**. Spotify y su logo son marcas de Spotify AB. Este repositorio no incluye el logo: el script lo genera en tu equipo a partir del icono oficial instalado. Modificar el cliente va contra las condiciones de uso de Spotify; hasta hoy no se conocen suspensiones por usar temas de Spicetify, pero úsalo bajo tu responsabilidad.

---

### English (short)

**Cristal** is a [Spicetify](https://spicetify.app) theme for the official Spotify desktop client on Linux, built for KDE Plasma:

- a blurred cover-art backdrop behind translucent glass panels with defined edges;
- a music-only Home: no podcasts, audiobooks or filler shelves, and visual ads and promos hidden;
- a chrome version of the Spotify icon, generated locally from your installed icon and never redistributed;
- an optional custom title bar replacing "Spotify Free", with your own text plus minimize, maximize and close buttons, double-click to maximize, drag to move and resizable edges.

It does **not** block audio ads and does not touch DRM. Install with `./install.sh` (options: `--titulo "text"`, `--sin-barra`, `--sin-icono`), remove with `./uninstall.sh`, and run `~/.local/share/spicetify-cristal/reapply.sh` after Spotify updates. Not affiliated with Spotify AB.

## Licencia

[MIT](LICENSE) © 2026 munueraaaa · *follow the m3tk0d*
