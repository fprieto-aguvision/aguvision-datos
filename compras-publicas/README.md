# ¿Cómo compra el Estado? · Datos con visión aguda (Aguvisión)

Análisis interactivo de las compras públicas de Chile con los datos abiertos de ChileCompra.

## Estructura

- `scripts/`: código Python (descarga, perfil, modelo, verificación, exportación).
- `datos/bronce/`: archivos tal como los publica ChileCompra (no se editan).
- `datos/plata/`: base DuckDB limpia.
- `datos/oro/`: agregados verificados que usa la página web.
- `docs/`: perfiles de datos y reportes de cuadre.
- `web/`: la página interactiva (HTML + Apache ECharts). Hoy usa datos de ejemplo. Esquema de datos en `web/ESQUEMA_DATOS.md`.

## Puesta en marcha (una vez)

```
cd "H:\Mi unidad\Ejemplos Bi\compras-publicas"
python -m pip install -r requirements.txt
```

## Paso 1: bajar un mes de prueba y revisar su estructura

```
python scripts/01_descargar.py 2025 1
python scripts/02_perfil.py 2025-1
```

El perfil queda en `docs/perfil_2025-1.md`.

## Fuentes

- Descarga masiva de órdenes de compra: https://datos-abiertos.chilecompra.cl/descargas
- Órdenes excluidas de las cifras oficiales: https://datos-abiertos.chilecompra.cl/descargas/complementos

Nota: la carpeta `datos/` puede pesar varios GB. Conviene excluirla de la sincronización de Google Drive si se llena el espacio.

## Ver la página en tu PC

La página carga `datos/compras.json` con `fetch`, y el navegador lo bloquea si abres `index.html` con doble clic. Levanta un servidor local:

```
cd "H:\Mi unidad\Ejemplos Bi\compras-publicas\web"
python -m http.server 8000
```

y abre http://localhost:8000 en el navegador.

Para regenerar los datos de ejemplo: `python scripts/generar_ejemplo.py`.

## Notas de diseño de la página

- Colores y tipografías copiados del sitio aguvision.cl (tema oscuro por defecto y claro con el botón).
- Los dos colores de serie (MiPyme y grandes empresas) pasaron una validación de contraste y daltonismo en ambos temas.
- ECharts 5.6.0 va dentro de `web/vendor/`, sin depender de un CDN. Las tipografías se cargan desde Google Fonts, igual que en el sitio.
- Los filtros quedan en la dirección de la página (por ejemplo `#anio=2025&region=V`), así que se puede compartir una vista filtrada.
