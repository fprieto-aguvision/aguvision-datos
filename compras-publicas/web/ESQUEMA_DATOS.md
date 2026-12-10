# Esquema de `datos/compras.json` (capa oro)

La página solo lee este archivo. El script de exportación real (`05_exportar.py`, pendiente) debe escribir exactamente esta estructura. Hoy el archivo lo genera `scripts/generar_ejemplo.py` con datos inventados.

## `meta`

| Campo | Ejemplo | Uso |
|---|---|---|
| `es_ejemplo` | `true` | Si es `true`, la página muestra la franja "Prototipo con datos de ejemplo" y el CSV lo advierte. Con datos reales va `false`. |
| `actualizado` | `"2026-12-10"` | Fecha de la última corrida, se muestra en la portada. |
| `periodo` | `"Enero 2022 a noviembre 2026"` | Texto de la portada. |
| `anio_en_curso` | `2026` | Año incompleto: se marca con asterisco y no se compara con el anterior. |
| `meses_anio_en_curso` | `11` | Último mes con datos del año en curso. |
| `fecha_corte` | `"2026-12-10"` | Último día con órdenes del año en curso (AAAA-MM-DD). Opcional: si falta, la página usa el último mes. |
| `moneda`, `fuente`, `titulo` | | Textos. |

## `dim` (diccionarios)

`anio`, `region` (`cod`, `nombre`), `rubro` (todos los rubros de primer nivel, de mayor a menor monto en el período, con `Sin rubro` al final si hay órdenes sin rubro; no hay "Otros rubros": la página decide cuántos graficar), `rubro_corto` (mismo orden que `rubro`, nombres de hasta 35 caracteres para gráficos), `tipo` (modalidad de compra) y `tamano` (`MiPyme`, `Grande` y, si hay proveedores sin tamaño en la nómina del SII, `Sin clasificar`). Las filas de `cubo` y `mensual` guardan la posición en estas listas, no el texto, para que el archivo pese poco. `tipo` debe incluir el texto exacto `"Trato directo"` y `tamano` debe tener `MiPyme` en la posición 0.

## `cubo`

Una fila por combinación año × región compradora × rubro × modalidad × tamaño del proveedor:

`[anio, region, rubro, tipo, tamano, monto, ordenes]`

- `monto`: US$ millones, ya excluidas las órdenes que ChileCompra saca de sus cifras oficiales.
- `ordenes`: número de órdenes distintas. Ojo: si una orden tiene líneas de varios rubros, se asigna al rubro de la línea de mayor monto, así las órdenes suman bien.

## `comparable`

Mismo período del año anterior, para comparar el año en curso sin ponerlo contra un año completo. `null` si no hay año en curso.

`{"anio": 2025, "hasta": "2025-12-10", "cubo": [...]}`: `cubo` tiene el mismo formato e índices de `dim` que `cubo`, pero solo con las órdenes de `anio` entre el 1 de enero y `hasta` (el mismo día y mes de `meta.fecha_corte`).

## `mensual`

`[anio, mes, region, tamano, monto, ordenes]`. Alimenta el gráfico mensual. No tiene rubro para mantener el archivo liviano.

## `proveedores`

Proveedores distintos por año a nivel país. No se puede sumar entre regiones (un proveedor vende en varias), por eso va aparte. Hoy no se muestra.

## `proveedores_top`

Los 10 proveedores con más monto, por año, en tres cortes: todo el país (`region` = -1, `rubro` = -1), cada región con todos los rubros (`rubro` = -1) y cada rubro en todo el país (`region` = -1). No hay región + rubro. El año en curso va con el mismo corte que `cubo`.

`{"campos": ["anio","region","rubro","prov","monto","ordenes"], "filas": [...], "dim": [{"nombre": "...", "fantasia": "...", "tamano": 0}]}`. `nombre` es la razón social según la nómina del SII (`referencias/sii_razon_social.parquet`); si el RUT no está ahí, es el nombre que informa ChileCompra. `fantasia` (opcional) es el nombre que informa ChileCompra (sucursal o nombre de fantasía) cuando difiere de la razón social. `anio`, `region` y `rubro` usan los índices de `dim`; `prov` es la posición en `proveedores_top.dim`; `tamano` usa los índices de `dim.tamano`. Se agrupa por RUT (todas las sucursales juntas), pero el RUT no se publica. Con RUT bajo 50.000.000 o ilegible el proveedor se trata como persona natural y sale como "Persona natural", sin nombre.

## `cuadre`

Lista de `{anio, indicador, oficial, calculado, estado, nota}`. `oficial` es la cifra publicada por ChileCompra y `calculado` la nuestra. `estado`:

- `cuadra`: la diferencia está dentro de la tolerancia (1% en monto y órdenes, 3% relativo en los porcentajes).
- `explicada`: hay diferencia, pero tiene una causa conocida y comprobada, que va en `nota`.
- `revisar`: hay diferencia sin explicación conocida.

`nota` es un texto para mostrar al lado de la fila.

Si `estado` no viene, la página usa "Cuadra" con diferencia de 1% o menos, "Diferencia explicada" si hay `nota` y "En revisión" si no.

## Cómo usa la página estos datos

- El gráfico de rubros muestra los 12 de mayor monto, y el subtítulo dice cuánto suman los demás. El filtro y la tabla de la pestaña Datos muestran todos. Si no viene `rubro_corto`, la página recorta los nombres.
- Con `comparable`, los KPI del año en curso se comparan contra el mismo período. Sin él, muestran "Sin comparación".
- Las regiones sin compras en el corte (por ejemplo "Sin región" en 0) no aparecen en gráficos ni en el filtro. `cod: "ND"` nunca va al mapa.

## Mapa

`geo/regiones-chile.json`, derivado de Natural Earth (dominio público). Cada región usa en `name` el mismo `cod` de `dim.region`. Detalle en `geo/FUENTE.md`.

## `proveedores_top` (opcional)

```
{"campos": ["anio","region","rubro","prov","monto","ordenes"], "filas": [...], "dim": [{"nombre": "...", "tamano": 0}]}
```

Top 10 de proveedores por monto, por cada año, en tres cortes: todo el país (`region` = -1, `rubro` = -1), cada región (`rubro` = -1) y cada rubro (`region` = -1). `region` y `rubro` usan los índices de `dim`, y `prov` es el índice en `proveedores_top.dim`, cuyo `tamano` es el índice en `dim.tamano`. Las personas naturales van como "Persona natural", sin nombre ni RUT. No se publica ningún RUT. Si la vista tiene región y rubro a la vez, la página muestra el top de la región. Si este campo no viene, la pestaña "A quién se compra" avisa que el gráfico todavía no está disponible.
