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

`anio`, `region` (`cod`, `nombre`), `rubro`, `tipo` (modalidad de compra) y `tamano` (`MiPyme`, `Grande` y, si hay proveedores sin tamaño en la nómina del SII, `Sin clasificar`). Las filas de `cubo` y `mensual` guardan la posición en estas listas, no el texto, para que el archivo pese poco. `tipo` debe incluir el texto exacto `"Trato directo"` y `tamano` debe tener `MiPyme` en la posición 0.

## `cubo`

Una fila por combinación año × región compradora × rubro × modalidad × tamaño del proveedor:

`[anio, region, rubro, tipo, tamano, monto, ordenes]`

- `monto`: US$ millones, ya excluidas las órdenes que ChileCompra saca de sus cifras oficiales.
- `ordenes`: número de órdenes distintas. Ojo: si una orden tiene líneas de varios rubros, hay que decidir a qué rubro se asigna (por ejemplo, al de mayor monto) para que las órdenes sumen bien. **Decisión pendiente.**

## `mensual`

`[anio, mes, region, tamano, monto, ordenes]`. Alimenta el gráfico mensual. No tiene rubro para mantener el archivo liviano.

## `proveedores`

Proveedores distintos por año a nivel país. No se puede sumar entre regiones (un proveedor vende en varias), por eso va aparte. Hoy no se muestra.

## `cuadre`

Lista de `{anio, indicador, oficial, calculado, nota?, estado?}`. `oficial` es la cifra publicada por ChileCompra y `calculado` la nuestra (`null` mientras no haya datos reales).

- `nota` (opcional): explicación de la diferencia, se muestra bajo el indicador.
- `estado` (opcional): `"cuadra"`, `"explicada"` o `"revisar"`. Si no viene, la página usa "Cuadra" con diferencia de 1% o menos, "Diferencia explicada" si hay `nota` y "En revisión" si no.

## Campos opcionales que usa la página

- `meta.fecha_corte` (`"AAAA-MM-DD"`): último día con datos del año en curso. La página dice "1 de enero al 10 de diciembre". Sin él, usa `meses_anio_en_curso`.
- `comparable`: `{"anio": 2025, "hasta": "2025-12-10", "cubo": [...]}`. Mismo formato e índices de `dim` que `cubo`, con las órdenes del año anterior entre el 1 de enero y el mismo día de `fecha_corte`. Con él, los KPI del año en curso se comparan contra el mismo período. Sin él, muestran "Sin comparación".
- `dim.rubro_corto`: nombres cortos de rubro (hasta unos 35 caracteres), en el mismo orden que `dim.rubro`. Sin él, la página recorta los nombres en los gráficos.
- El gráfico de rubros muestra los 12 de mayor monto y agrupa el resto en "Resto (n rubros)". El filtro y la tabla muestran todos.
- Las regiones sin compras en el corte (por ejemplo "Sin región" en 0) no aparecen en gráficos ni en el filtro. `cod: "ND"` nunca va al mapa.

## Mapa

`geo/regiones-chile.json`, derivado de Natural Earth (dominio público). Cada región usa en `name` el mismo `cod` de `dim.region`. Detalle en `geo/FUENTE.md`.
