# Nómina de empresas personas jurídicas (SII) — perfil y cruce con OC 2025-1

Generado el 2026-12-10. Fuente: `https://www.sii.cl/estadisticas/nominas/` (descarga pública, sin registro).
Archivos en `compras-publicas/datos/externos/sii/`.

## 1. Archivos descargados

| Zip | Tamaño | Contenido (descomprimido) |
|---|---|---|
| PUB_EMPRESAS_PJ_2025.zip | 48.672.743 B (46 MB) | PUB_EMPRESAS_PJ_2025.txt — 406.174.387 B |
| PUB_EMPRESAS_PJ_2020_A_2024.zip | 201.486.304 B (192 MB) | PUB_EMPRESAS_PJ_2020.txt — 277.845.685 B · 2021 — 316.155.382 B · 2022 — 341.203.587 B · 2023 — 359.599.597 B · 2024 — 379.267.252 B |

Total descomprimido ≈ 2,08 GB.

## 2. Formato (igual en los 6 archivos)

- **Codificación:** UTF-8. El 2025 es UTF-8 válido completo. Los de 2020–2024 son UTF-8 pero traen 41–48 bytes inválidos cada uno: razones sociales cortadas a mitad de un carácter acentuado (ej. `...CONCEPC\xc3`). No son cp1252 (falla con cp1252). Leer con UTF-8 y reemplazar errores (DuckDB los lee sin problema).
- **Separador:** tabulador. **Fin de línea:** CRLF. **Comillas:** no usa; leer con `quote=''`.
- **Encabezado:** sí, una fila. Los nombres vienen truncados a 32 caracteres.
- **Columnas (22):** `Año comercial`, `RUT`, `DV`, `Razón social`, `Tramo según ventas`, `Número de trabajadores dependie`, `Fecha inicio de actividades vige`, `Fecha término de giro`, `Fecha primera inscripción de ac`, `Tipo término de giro`, `Tipo de contribuyente`, `Subtipo de contribuyente`, `Tramo capital propio positivo`, `Tramo capital propio negativo`, `Rubro económico`, `Subrubro económico`, `Actividad económica`, `Región`, `Provincia`, `Comuna`, `R_PRESUNTA`, `OTROS_REGIMENES`.
- **RUT y DV:** columnas separadas. RUT solo dígitos, sin puntos ni guion (100 % de filas); DV en columna aparte (0-9 o K, 100 % válido). Rango de RUT: 50.000.100 – 99.599.860 (solo personas jurídicas; no hay personas naturales).
- **Año comercial:** un solo valor por archivo, igual al año del nombre.
- **Fechas:** `AAAA-MM-DD`. Ojo: la fecha de término de giro está actualizada a hoy aun en los archivos antiguos (en el de 2020 aparecen términos de giro de 2025), o sea los atributos de giro no son históricos.

### Filas por archivo

| Archivo | Filas | RUT distintos | RUT repetidos |
|---|---|---|---|
| 2020 | 723.691 | 723.668 | 23 filas |
| 2021 | 824.690 | 824.667 | 23 |
| 2022 | 893.452 | 893.433 | 19 |
| 2023 | 945.056 | 945.038 | 18 |
| 2024 | 997.969 | 997.955 | 14 |
| 2025 | 1.068.981 | 1.068.980 | 1 |

### Ejemplo (2025, primeras columnas)

| Año | RUT | DV | Razón social | Tramo | Trab. | Inicio act. | Tipo contribuyente | Subtipo | Rubro | Región | Comuna |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2025 | 50000100 | 3 | FUNDACION ARTURO IRARRAZAVAL CORREA | 1 | 5 | 1993-01-01 | SIN PER. JURIDICA | SOCIEDADES DE HECHO | Salud humana y asistencia social | XIII RM | LAS CONDES |
| 2025 | 50000510 | 6 | TORREJON CASTRO LUIS Y JOSE | 1 | 0 | 1993-01-01 | SIN PER. JURIDICA | SOCIEDADES DE HECHO | Transporte y almacenamiento | IV COQUIMBO | OVALLE |
| 2025 | 50000710 | 9 | PONCE PONCE MANUEL E HIJOS | 2 | 0 | 1993-01-01 | SIN PER. JURIDICA | SOCIEDADES DE HECHO | Industria manufacturera | IV COQUIMBO | COQUIMBO |
| 2025 | 50001570 | 5 | GARCIA MARTINEZ MARIA MILAGRO Y OTRO | 1 | 0 | 1993-01-01 | SIN PER. JURIDICA | SOCIEDADES DE HECHO | Alojamiento y comidas | XIII RM | SAN MIGUEL |
| 2025 | 50001700 | 7 | COMUNIDAD EDIFICIO MOSQUETO 520 | 1 | 1 | (vacío) | SIN PER. JURIDICA | COMUNIDADES DE EDIFICIOS | Otras actividades de servicios | XIII RM | SANTIAGO |

## 3. Tramo según ventas

Códigos 1 a 13, sin vacíos ni otros valores en ningún año. Agrupación usada (tramos SII en UF de ventas anuales):
1 = sin ventas / sin información · 2–4 = micro · 5–7 = pequeña · 8–9 = mediana · 10–13 = grande.

| Tramo | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|
| 1 | 173.923 | 191.577 | 201.114 | 217.649 | 230.941 | 242.998 |
| 2 | 139.641 | 157.449 | 171.928 | 191.465 | 205.114 | 225.223 |
| 3 | 85.614 | 95.503 | 106.001 | 114.112 | 120.773 | 132.936 |
| 4 | 132.734 | 150.824 | 167.531 | 176.876 | 186.252 | 202.240 |
| 5 | 64.283 | 74.484 | 81.828 | 83.747 | 87.920 | 93.487 |
| 6 | 45.544 | 54.836 | 59.569 | 59.740 | 61.925 | 64.988 |
| 7 | 38.975 | 47.859 | 50.787 | 49.483 | 51.493 | 52.451 |
| 8 | 17.475 | 21.259 | 22.881 | 21.956 | 22.577 | 22.848 |
| 9 | 10.752 | 13.057 | 13.475 | 12.878 | 13.250 | 13.473 |
| 10 | 6.262 | 7.650 | 7.793 | 7.307 | 7.592 | 7.855 |
| 11 | 5.157 | 6.141 | 6.366 | 5.956 | 6.102 | 6.263 |
| 12 | 1.177 | 1.458 | 1.490 | 1.315 | 1.379 | 1.455 |
| 13 | 2.154 | 2.593 | 2.689 | 2.572 | 2.651 | 2.764 |

## 4. Cruce con órdenes de compra enero 2025 (`datos/bronce/oc_utf8/2025-1/2025-1.csv`)

- El CSV de OC **no trae columna RutProveedor**: el RUT del proveedor está en `RutSucursal` (es lo que ya usa `reglas.py`). Formato `76.432.529-K`; se quitaron puntos y se tomó la parte antes del guion (sin DV).
- 360.196 líneas → 139.431 OC (`Codigo`). Cada OC tiene un solo RUT y un solo monto. Se excluyeron 2560-3-SE25 y 2667-1450-SE24 → **139.429 OC, $2.594.652 millones**, sumando `MontoTotalOC_PesosChilenos` una vez por OC.
- Se contaron **todas las OC del archivo** (no se filtró por estado; el archivo trae Aceptada, Recepción conforme, Enviada a proveedor, En proceso y Cancelación solicitada).
- 52 OC (11 identificadores) no tienen RUT chileno: `NA`, códigos extranjeros (`B-83231858`, `OTR1004124F6`) o números sin guion. Van aparte.
- Primero se cruza con la nómina 2025; los no calzados, con la 2024.

### Cobertura

Proveedores distintos: 21.642 RUT válidos + 11 identificadores no válidos = 21.653.

| Grupo | Proveedores | % | OC | % | Monto (mil millones $) | % |
|---|---|---|---|---|---|---|
| Calza nómina 2025 | 14.299 | 66,0 % | 123.401 | 88,5 % | 2.512,0 | 96,82 % |
| Calza solo nómina 2024 | 92 | 0,4 % | 244 | 0,2 % | 2,0 | 0,08 % |
| No calza, RUT < 50.000.000 (probables personas naturales) | 7.214 | 33,3 % | 15.667 | 11,2 % | 75,7 | 2,92 % |
| No calza, RUT ≥ 50.000.000 | 37 | 0,2 % | 65 | 0,05 % | 0,2 | 0,01 % |
| RUT no válido / extranjero | 11 | 0,1 % | 52 | 0,04 % | 4,7 | 0,18 % |

**Calza (2025 + 2024): 66,4 % de proveedores, 88,7 % de OC, 96,9 % del monto.** Prácticamente todo lo que no calza son personas naturales, que la nómina de personas jurídicas no cubre por diseño.

### Reparto por tamaño (tramo 2025; si solo calza en 2024, tramo 2024)

"Sin información" = tramo 1 (sin ventas / sin información). "Sin clasificar" = no calza en la nómina (personas naturales, RUT ≥ 50M no encontrados y RUT no válidos).

| Tamaño | Proveedores | % | OC | % | Monto (mil millones $) | % |
|---|---|---|---|---|---|---|
| Micro | 4.312 | 19,9 % | 8.915 | 6,4 % | 23,0 | 0,9 % |
| Pequeña | 6.344 | 29,3 % | 27.342 | 19,6 % | 159,4 | 6,1 % |
| Mediana | 2.140 | 9,9 % | 23.118 | 16,6 % | 231,4 | 8,9 % |
| Grande | 1.556 | 7,2 % | 64.208 | 46,1 % | 2.098,8 | 80,9 % |
| Sin información | 39 | 0,2 % | 62 | 0,04 % | 1,4 | 0,1 % |
| Sin clasificar | 7.251 | 33,5 % | 15.784 | 11,3 % | 80,6 | 3,1 % |

Solo el tramo 13 (grande, > 1.000.000 UF) concentra 392 proveedores, 30.040 OC y $1.545.237 millones (59,6 % del monto del mes).

## 5. Notas para usarla

- La nómina cubre solo personas jurídicas. Las personas naturales con giro (RUT < 50M, ~1/3 de los proveedores) quedan "sin clasificar"; su monto es chico (2,9 %) pero son muchos proveedores. El SII no publica tamaño de personas naturales en esta nómina.
- Para enero 2025 conviene la nómina 2025 (99,4 % de los proveedores calzados y 99,9 % del monto calzado); la 2024 suma muy poco.
- Los tramos son de ventas anuales del año comercial, no de ventas al Estado.
- Scripts de este perfil (fuera del proyecto, en el scratchpad de la sesión): `sii_unzip.py`, `sii_perfil.py`, `sii_check.py`. No se modificó ningún script del proyecto.
