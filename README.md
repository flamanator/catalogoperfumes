# Catálogo de perfumes al mayoreo

Sitio: https://flamanator.github.io/catalogoperfumes/

- `sync.py` descarga los perfumes del proveedor y calcula el precio de venta (`MARKUP = 1.7`, redondeado hacia arriba a la siguiente decena con `ROUND_TO = 10`).
- `site/index.html` es la página. Arriba del script están `WHATSAPP` (tu número) y `MIN_PIEZAS`.
- `.github/workflows/actualizar.yml` corre todos los días a las 5:13 a.m. (CDMX) y publica en la rama `gh-pages`.
  Para actualizar a mano: pestaña Actions → "Actualizar catálogo" → Run workflow.

## Diseño

`diseno/filosofia.md` y `diseno/estela.png`: la obra de portada, hecha con la skill canvas-design.
