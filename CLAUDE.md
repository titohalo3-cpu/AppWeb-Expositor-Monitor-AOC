# Expositor Monitor AOC

Landing 3D del monitor AOC 24G42E: el monitor se gira 360° arrastrándolo y se abre por capas al hacer scroll para explicar cada especificación.

## Datos

- Stack: un solo `index.html` (HTML, CSS y JS sin build). Librerías por CDN: GSAP 3.12.2 + ScrollTrigger, Three.js r128 y su GLTFLoader.
- Servidor local: `preview_start` → `expositor` (en `Proyectos/.claude/launch.json`). Hace falta servidor: el GLB no carga desde `file://`.
- Publicación: GitHub Pages — https://titohalo3-cpu.github.io/AppWeb-Expositor-Monitor-AOC/ (repo `AppWeb-Expositor-Monitor-AOC`).

## Estructura

- `index.html` — página, estilos y lógica (estados del despiece en `STATES`, modelo en `initThree()`).
- `models/monitor.glb` — exterior del monitor (marco, carcasa, aro rojo, soporte y base), hecho en Blender.
- `tools/blender/monitor_24g42e.py` — genera el GLB y renders de comprobación:
  `blender -b --factory-startup --python tools/blender/monitor_24g42e.py -- models/monitor.glb <carpeta_renders>`
- Las capas internas (panel, filtro, difusores, placa) siguen siendo procedurales en Three.js; si el GLB no carga, el exterior procedural hace de respaldo.

## Interacción principal

Lo que `probador-web` debe poder hacer para dar el proyecto por bueno:
- Arrastrar el monitor y girarlo 360° en la portada y en los capítulos.
- Bajar por los 9 capítulos y ver el despiece con sus etiquetas.
- Cambiar entre Competitivo y Color, y entre modo oscuro y claro.

## Reglas del proyecto

- Rutas relativas siempre (GitHub Pages sirve bajo `/<repo>/`).
- Datos técnicos solo de la ficha oficial de AOC.
- Móvil primero: sin scroll horizontal a 375 px.
