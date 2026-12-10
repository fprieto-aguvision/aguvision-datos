# Aguvisión · datos públicos

Análisis interactivos con datos públicos de Chile, por [Aguvisión](https://aguvision.cl/).

| Carpeta | Análisis | Fuente |
|---|---|---|
| `compras-publicas/` | ¿Cómo compra el Estado? | Datos abiertos de ChileCompra |

Cada análisis se cuadra contra la cifra oficial antes de publicarse. El detalle de las reglas y supuestos está en el `MODELO.md` de cada carpeta.

## Actualización automática

`.github/workflows/actualizar-compras.yml` corre todos los días a las 07:00 (hora de Chile en verano). Baja el mes anterior y el mes en curso desde ChileCompra, rehace el modelo, verifica el cuadre y, solo si cuadra, actualiza `compras-publicas/web/datos/compras.json`. Los meses ya procesados se guardan como archivos parquet en la release `historico`.
