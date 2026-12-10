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

Lista de `{anio, indicador, oficial, calculado}`. `oficial` es la cifra publicada por ChileCompra y `calculado` la nuestra (`null` mientras no haya datos reales). La página marca "Cuadra" si la diferencia es de 1% o menos y "Revisar" si es mayor.
