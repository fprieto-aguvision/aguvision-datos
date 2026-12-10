# Modelo, cuadre y exportación

## Orden de ejecución

```
cd "H:\Mi unidad\Ejemplos Bi\compras-publicas"
python scripts/01_descargar.py excluidas
python scripts/01_descargar.py 2025
python scripts/03_modelo.py 2025
python scripts/04_verificar.py
python scripts/05_exportar.py
```

- `03_modelo.py` carga los CSV en `datos/plata/compras.duckdb` (bronce, plata y oro). Se puede repetir: reemplaza los meses que vuelve a cargar. `rehacer` reconstruye plata y oro sin volver a leer los CSV (sirve después de cambiar `reglas.py`).
- `04_verificar.py` escribe `docs/cuadre_2025.md` y termina con error si no cuadra.
- `05_exportar.py` solo exporta si el cuadre dio OK. Con `--borrador` exporta igual, marcado como borrador, para avanzar con el diseño de la página.

## Archivos

| Archivo | Qué hace |
|---|---|
| `scripts/reglas.py` | Todas las decisiones: nombres de columnas, estados válidos, procedimientos, dólar, cifras oficiales y tolerancias |
| `scripts/comun.py` | Lectura de números y fechas, y traducción de las reglas a SQL |
| `scripts/03_modelo.py` | Bronce: líneas tal cual. Plata: una fila por orden (dedup por Codigo), montos en pesos, exclusiones. Oro: agregados |
| `scripts/04_verificar.py` | Cuadre contra el balance 2025 de ChileCompra y prueba de 72 combinaciones de reglas |
| `scripts/05_exportar.py` | `datos/oro/compras.json` para la página y un CSV por tabla para descargas |

## Supuestos por confirmar con el perfil real de 2025-1

1. **Nombres de columnas.** Salen de la documentación de ChileCompra. Si falta una obligatoria, el script se detiene y muestra las columnas reales para agregarla en `reglas.COLUMNAS_OBLIGATORIAS`.
2. **Monto en pesos.** Se asume que el archivo trae `MontoTotalOC_PesosChilenos`. Si no, las órdenes en pesos se toman tal cual, las en dólares se convierten con el dólar del mes y las demás monedas (UF, euro) quedan sin convertir hasta cargar sus valores en `reglas.OTRAS_MONEDAS_MENSUAL`.
3. **Estados.** Cuentan todas menos canceladas, eliminadas, guardadas y en cancelación. El reporte muestra cada estado con su monto para ajustar.
4. **Fecha.** El año se define por la fecha de envío al proveedor.
5. **Dólar.** El total en pesos del año se divide por el dólar observado promedio del año (SII). Lo respalda el balance 2024: US$ 17.643 millones equivalen a $16.653.131 millones, o sea 943,9 pesos por dólar, casi igual al promedio 2024 (943,7).
6. **Monto total o neto.** ChileCompra no dice si informa con o sin impuestos. La regla principal usa el total; el cuadre prueba ambos.
7. **Procedimiento.** Se clasifica por banderas EsCompraAgil y EsTratoDirecto, y si no existen, por texto de procedencia y tipo de OC. Hay que revisar la tabla "Tipos de orden" del reporte.
8. **Mipymes.** Solo se calcula si el archivo trae el tamaño del proveedor. Si no, ese KPI necesita otra fuente.
9. **Duplicados.** Si una orden aparece en más de un archivo mensual, se usa la versión del archivo más reciente.
10. **Rubro.** Una orden puede tener varias líneas de distintos rubros; se asigna el rubro de la línea de mayor monto.
11. **Dólar 2026.** Revisar los últimos meses de `reglas.DOLAR_MENSUAL[2026]` antes de publicar, porque pueden ser parciales.

Probado con datos sintéticos (12 meses, órdenes con varias líneas, órdenes repetidas entre meses, moneda en dólares, lista de excluidas, separador `;` y codificación latin-1). Falta la prueba con datos reales.

## Criterio de cuadre (decidido por Felipe el 10-dic-2026)

Se publica el monto **sin todas** las órdenes que ChileCompra marca como erróneas (listas de incoherencia de monto y moneda). En 2025 eso deja el monto 11,8% bajo el balance oficial (US$ 19.355 MM vs 21.953 MM), porque el balance sí cuenta la mayoría de esas órdenes y solo descarta las extremas (como la de Las Condes, 43% del año). `04_verificar.py` da el cuadre por bueno, como "OK (conciliado)", si el monto publicado más las órdenes erróneas no extremas (cada una bajo el 5% del año) queda dentro del 1% de la cifra oficial. La página muestra las dos cifras.

Órdenes: la tolerancia se subió a 1%. El modelo queda -0,8% en 2025 y esa diferencia no está explicada. Una hipótesis, sin verificar: el archivo es una foto actual y no trae las órdenes canceladas después del balance.
