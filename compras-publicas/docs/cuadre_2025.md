# Cuadre 2025 contra cifras oficiales de ChileCompra

**Resultado: OK (conciliado)**

- Aviso: monto publicado -11,83% bajo la cifra oficial; diferencia explicada por órdenes erróneas (conciliado 0,26%)
- Aviso: la combinación más cercana no es la principal: fecha_envio, estados todos, monto total, con exclusiones, dólar anual

Generado: 2026-12-10 16:08

Regla principal: fecha_envio, estados validos, monto total, con exclusiones, dólar anual.

## 1. Cobertura

- Archivos mensuales de 2025 cargados: 12 de 12
- Meses con órdenes según fecha_envio: 12 de 12

- Órdenes con fecha_envio en 2025 que vienen en archivos de otro año: 0

## 2. Calidad del dato

- Órdenes revisadas: 1.856.012
- Sin fecha de envío legible: 0
- Sin monto legible: 0
- Monto sin convertir a pesos: 0
- Cómo se obtuvo el monto en pesos: columna_pesos_archivo 1.856.012
- Órdenes que aparecen en más de un archivo mensual: 0 (se usa la versión más reciente)
- Órdenes cuyas líneas no suman el neto de la cabecera (más de 1%): 732
- Órdenes con neto mayor que el total o negativo (se usa el total): 4.116
- Órdenes en listas de excluidas de ChileCompra: 187

## 3. Cuadre con la regla principal

| Indicador | Modelo | Oficial | Diferencia | Tolerancia | Resultado |
|---|---|---|---|---|---|
| Monto (US$ millones) | 19.355 | 21.953 | -11,83% | 1,00% | NO CUADRA |
| Órdenes de compra | 1.853.192 | 1.868.361 | -0,81% | 1,00% | OK |
| Organismos compradores (referencia) | 1.165 | 1.165 | 0,00% | informativo | |

### Conciliación del monto

- Monto publicado (sin las órdenes marcadas como erróneas): 19.355
- Órdenes marcadas como erróneas por ChileCompra: 183, por 19.206 US$ MM
- De ellas, extremas (cada una más de 5,00% del año), que el balance oficial tampoco cuenta: 2560-3-SE25, por 16.552 US$ MM
- Publicado + erróneas no extremas: 22.010 vs 21.953 oficial (0,26%): diferencia explicada

## 4. Desgloses

### Por procedimiento

Agrupado como ChileCompra (reglas.AGRUPACION_OFICIAL). Sin agrupar: Compra Coordinada 9.288, Compra Ágil 778.565, Convenio Marco 192.305, Licitación Privada 5.291, Licitación Pública 707.383, Trato Directo 160.360.

| Procedimiento | Órdenes modelo | Órdenes oficial | Dif. | Monto modelo | Monto oficial | Dif. |
|---|---|---|---|---|---|---|
| Compra Ágil | 778.565 | 787.211 | -1,10% | 1.153 | 1.166 | -1,11% |
| Convenio Marco | 192.305 | s/d | | 905 | s/d | |
| Licitación Pública | 721.962 | 721.358 | 0,08% | 14.529 | 16.825 | -13,65% |
| Trato Directo | 160.360 | 161.441 | -0,67% | 2.768 | 2.813 | -1,58% |

### Empresas de menor tamaño

- Órdenes EMT: modelo 920.584, oficial 1.192.390 (-22,80%)
- Monto EMT (US$ millones): modelo 5.384, oficial 7.841 (-31,33%)

### Estados de las órdenes (para revisar reglas.ESTADOS_NO_VALIDOS)

| Estado | Cuenta como válida | Cancelada | Órdenes | Monto total (miles de millones $) |
|---|---|---|---|---|
| Recepcion Conforme | sí | no | 1.290.400 | 8.819,7 |
| Aceptada | sí | no | 544.233 | 26.270,1 |
| Enviada a proveedor | sí | no | 17.890 | 1.566,1 |
| Cancelacion solicitada | no | sí | 2.637 | 9.116,1 |
| En proceso | sí | no | 852 | 25,7 |

### Tipos de orden y procedimiento asignado (para revisar reglas.PROCEDIMIENTOS)

| Procedencia | Tipo OC | Código | Procedimiento asignado | Órdenes |
|---|---|---|---|---|
| Proveniente de licitación pública | Sin emisión automática | SE | Licitación Pública | 708.214 |
| None | Compra Ágil | AG | Compra Ágil | 439.816 |
| Adquisición igual o inferior a 30 UTM (Debe presentar 3 cotizaciones) | Compra Ágil | AG | Compra Ágil | 339.124 |
| Proveniente de convenio marco | Convenio Marco | CM | Convenio Marco | 188.855 |
| Emergencia, urgencia o imprevisto | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 35.738 |
| Orden de Compra para informar | Sin emisión automática | SE | Trato Directo | 27.258 |
| Costo de evaluación desproporcionado, y por monto de contratación inferior a 100 UTM | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 20.141 |
| Adquisiciones inferiores a 30 UTM, que privilegien materias de alto impacto social | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 20.040 |
| Si sólo existe un proveedor del bien o servicio. (Monto igual o inferior a 1.000 utm.) | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 20.003 |
| Proveniente de licitación pública | Compra Coordinada | CC | Compra Coordinada | 9.232 |
| Naturaleza de la negociación - Reposición o complementación de servicios o equipamientos accesorios | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 9.058 |
| licitación pública previa sin ofertas, o con ofertas inadmisibles | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 7.094 |
| Proveniente de licitación privada | Sin emisión automática | SE | Licitación Privada | 5.298 |
| Confianza y seguridad de los proveedores, derivados de su experiencia | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 3.945 |
| Proveniente de convenio marco | Sin emisión automática | SE | Convenio Marco | 3.467 |
| Naturaleza de la negociación - Proveedor con alto grado de especialización | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 3.101 |
| Si solo existe un proveedor del bien o servicio | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 3.017 |
| Prórroga de un contrato de suministro o servicio o contratación de servicios conexos | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 1.917 |
| Reposición o complementación de accesorios compatibles con modelos ya adquiridos | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 1.454 |
| Contratación con titulares de derecho de propiedad intelectual o industrial | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 1.402 |
| Adquisición inferior a 3 UTM (Debe presentar 3 cotizaciones) | Compra Ágil | AG | Compra Ágil | 1.265 |
| Si sólo existe un proveedor del bien o servicio. (Monto superior a 1.000 utm.) | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 1.126 |
| Confianza y seguridad de los proveedores | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 1.083 |
| Bienes o Servicios para implementación por universidades estatales, en virtud del art. 38 de Ley 21.094 | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 768 |
| Bienes o servicios para proyectos de investigación docencia o extensión | Proveniente de Ficha de Trato Directo | TD | Trato Directo | 507 |

### Las 10 órdenes más grandes del año

| Código | Estado | Organismo | Monto (miles de millones $) | Excluida por ChileCompra |
|---|---|---|---|---|
| 2560-3-SE25 | Aceptada | I MUNICIPALIDAD DE LAS CONDES | 15.744,7 | sí (oc_incoherencia_monto + oc_incoherencia_moneda) |
| 2667-1450-SE24 | Cancelacion solicitada | I MUNICIPALIDAD DE VITACURA | 9.093,4 | sí (oc_incoherencia_monto) |
| 85-429-SE24 | Recepcion Conforme | JUNTA NACIONAL DE AUXILIO ESCOLAR Y BECA | 403,6 | no |
| 2667-413-SE25 | Aceptada | I MUNICIPALIDAD DE VITACURA | 391,9 | sí (oc_incoherencia_monto + oc_incoherencia_moneda) |
| 85-98-SE25 | Aceptada | JUNTA NACIONAL DE AUXILIO ESCOLAR Y BECA | 314,4 | no |
| 1395481-9-SE25 | Aceptada | JUNTA NACIONAL DE AUXILIO ESCOLAR Y BECA | 285,7 | sí (oc_incoherencia_monto) |
| 85-428-SE24 | Recepcion Conforme | JUNTA NACIONAL DE AUXILIO ESCOLAR Y BECA | 252,8 | no |
| 85-43-SE25 | Enviada a proveedor | JUNTA NACIONAL DE AUXILIO ESCOLAR Y BECA | 244,5 | no |
| 85-87-SE25 | Aceptada | JUNTA NACIONAL DE AUXILIO ESCOLAR Y BECA | 235,5 | no |
| 1186229-166-SE25 | Recepcion Conforme | SERVICIO DE REGISTRO CIVIL E IDENTIFICACION | 229,2 | no |

## 5. Combinaciones de reglas, de la más cercana a la más lejana

| # | Regla | Órdenes | Dif. | Monto US$ MM | Dif. |
|---|---|---|---|---|---|
| 1 | fecha_envio, estados todos, monto total, con exclusiones, dólar anual | 1.855.825 | -0,67% | 19.366 | -11,78% |
| 2 | fecha_envio, estados sin_canceladas, monto total, con exclusiones, dólar anual | 1.853.192 | -0,81% | 19.355 | -11,83% |
| 3 | fecha_envio, estados validos, monto total, con exclusiones, dólar anual (principal) | 1.853.192 | -0,81% | 19.355 | -11,83% |
| 4 | fecha_envio, estados todos, monto total, con exclusiones, dólar mensual | 1.855.825 | -0,67% | 19.313 | -12,02% |
| 5 | fecha_envio, estados validos, monto total, con exclusiones, dólar mensual | 1.853.192 | -0,81% | 19.302 | -12,07% |
| 6 | fecha_envio, estados sin_canceladas, monto total, con exclusiones, dólar mensual | 1.853.192 | -0,81% | 19.302 | -12,07% |
| 7 | fecha_creacion, estados todos, monto total, con exclusiones, dólar anual | 1.859.209 | -0,49% | 18.612 | -15,22% |
| 8 | fecha_creacion, estados validos, monto total, con exclusiones, dólar anual | 1.856.580 | -0,63% | 18.601 | -15,27% |
| 9 | fecha_creacion, estados sin_canceladas, monto total, con exclusiones, dólar anual | 1.856.580 | -0,63% | 18.601 | -15,27% |
| 10 | fecha_creacion, estados todos, monto total, con exclusiones, dólar mensual | 1.859.209 | -0,49% | 18.549 | -15,51% |
| 11 | fecha_creacion, estados validos, monto total, con exclusiones, dólar mensual | 1.856.580 | -0,63% | 18.539 | -15,55% |
| 12 | fecha_creacion, estados sin_canceladas, monto total, con exclusiones, dólar mensual | 1.856.580 | -0,63% | 18.539 | -15,55% |
| 13 | fecha_aceptacion, estados todos, monto total, con exclusiones, dólar anual | 1.823.404 | -2,41% | 17.940 | -18,28% |
| 14 | fecha_aceptacion, estados todos, monto total, con exclusiones, dólar mensual | 1.823.404 | -2,41% | 17.928 | -18,33% |
| 15 | fecha_aceptacion, estados sin_canceladas, monto total, con exclusiones, dólar anual | 1.820.811 | -2,55% | 17.929 | -18,33% |
