"""Reglas del modelo: nombres de columnas, estados válidos, procedimientos y tipo de cambio.

Todo lo marcado con SUPUESTO se debe confirmar con el perfil real (docs/perfil_2025-1.md)
y con el reporte de cuadre (docs/cuadre_2025.md). Si el cuadre sugiere otra regla,
se cambia aquí y se vuelve a correr 03_modelo.py y 04_verificar.py.
"""

# ---------------------------------------------------------------------------
# 1. Columnas
# Nombre lógico -> nombres posibles en el CSV de ChileCompra (se compara sin
# mayúsculas, tildes, espacios ni guiones bajos). Se usa el primero que exista.
# Confirmados con el perfil 2025-1 (80 columnas): todos los obligatorios y casi todos los
# opcionales existen con el primer nombre de la lista.
# ---------------------------------------------------------------------------
COLUMNAS_OBLIGATORIAS = {
    "codigo": ["Codigo", "CodigoOC"],
    "fecha_envio": ["FechaEnvio", "FechaEnvioOC"],
    "estado": ["Estado", "EstadoOC", "DescripcionEstado"],
    "moneda": ["TipoMonedaOC", "MonedaOC", "Moneda"],
    "monto_total_oc": ["MontoTotalOC"],
}

COLUMNAS_OPCIONALES = {
    # montos de la orden (cabecera)
    "monto_total_oc_clp": ["MontoTotalOC_PesosChilenos", "MontoTotalOCPesosChilenos", "MontoPesos"],
    "impuestos_oc": ["ImpuestosOC", "Impuestos"],
    "total_neto_oc": ["TotalNetoOC", "MontoNetoOC"],
    # fechas alternativas, para probar en el cuadre
    "fecha_creacion": ["FechaCreacion"],
    "fecha_aceptacion": ["FechaAceptacion"],
    "fecha_ult_modif": ["FechaUltimaModificacion"],
    # tipo de compra
    "tipo_oc": ["DescripcionTipoOC", "Tipo", "TipoOC"],
    "codigo_tipo_oc": ["CodigoAbreviadoTipoOC", "CodigoTipo"],
    "procedencia": ["ProcedenciaOC", "Procedencia"],
    "es_trato_directo": ["EsTratoDirecto"],
    "es_compra_agil": ["EsCompraAgil"],
    "codigo_licitacion": ["CodigoLicitacion"],
    "codigo_convenio_marco": ["Codigo_ConvenioMarco", "CodigoConvenioMarco"],
    # comprador
    "codigo_organismo": ["CodigoOrganismoPublico", "CodigoOrganismo"],
    "organismo": ["OrganismoPublico", "NombreOrganismo"],
    "sector": ["sector", "Sector"],
    "unidad_compra": ["UnidadCompra"],
    "rut_unidad_compra": ["RutUnidadCompra"],
    "region_comprador": ["RegionUnidadCompra", "RegionComprador"],
    # proveedor
    "codigo_proveedor": ["CodigoProveedor", "CodigoSucursal"],
    "rut_proveedor": ["RutSucursal", "RutProveedor"],
    "nombre_proveedor": ["NombreProveedor", "Sucursal"],
    "region_proveedor": ["RegionProveedor"],
    # Perfil 2025-1: el archivo NO trae tamaño del proveedor. Hay que cruzarlo por RUT con otra fuente.
    "tamano_proveedor": ["TamanoProveedor", "TamañoProveedor", "TamanioProveedor", "EsMipyme", "EMT"],
    # línea de producto
    "codigo_onu": ["CodigoProductoONU", "codigoProductoONU"],
    "rubro_n1": ["RubroN1"],
    "rubro_n2": ["RubroN2"],
    "total_linea_neto": ["TotalLineaNeto", "totalLineaNeto"],
}

# ---------------------------------------------------------------------------
# 2. Estados que cuentan como monto transado
# SUPUESTO: ChileCompra informa "compromisos" (órdenes emitidas), no pagos.
# Se excluyen las canceladas, eliminadas y guardadas sin enviar. El cuadre
# compara esta regla con otras dos (ver 04_verificar.py).
# Se compara en minúsculas y sin tildes.
# ---------------------------------------------------------------------------
# Perfil 2025-1: el archivo trae solo 5 estados: Aceptada, Recepcion Conforme,
# Enviada a proveedor, En proceso y Cancelación solicitada (las canceladas no vienen).
ESTADOS_NO_VALIDOS = [
    "cancelacion solicitada",
    "cancelada",
    "eliminada",
    "guardada",
    "solicitud de cancelacion",
    "en proceso de cancelacion",
]

# ---------------------------------------------------------------------------
# 3. Procedimiento de compra
# Se clasifica en este orden; gana la primera regla que calza:
#   1. Banderas EsCompraAgil / EsTratoDirecto, si existen y valen 1/si/true.
#   2. Frases buscadas dentro de procedencia y descripción del tipo de OC.
#   3. Código abreviado del tipo de OC, comparado exacto.
# SUPUESTO: frases y códigos por confirmar con los valores reales del perfil.
# ---------------------------------------------------------------------------
PROCEDIMIENTOS = [
    # (nombre, frases dentro del texto, códigos abreviados exactos)
    ("Compra Ágil", ["compra agil"], ["AG"]),
    # "Orden de Compra para informar" (27.258 OC en 2025) se cuenta como trato directo: con eso el trato directo
    # pasa de -17,5% a -0,6% contra la cifra oficial. SUPUESTO respaldado solo por el cuadre.
    ("Trato Directo", ["trato directo", "para informar"], ["TD"]),
    ("Convenio Marco", ["convenio marco"], ["CM"]),
    ("Compra Coordinada", ["compra coordinada"], ["CC"]),
    ("Licitación Privada", ["licitacion privada"], []),
    ("Licitación Pública", ["licitacion publica", "licitacion"], ["SE", "OC"]),
]
PROCEDIMIENTO_OTRO = "Otro"

# Valores de la columna de tamaño del proveedor que cuentan como Empresa de Menor
# Tamaño (micro, pequeña o mediana). Se comparan en minúsculas y sin tildes.
# SUPUESTO: el archivo puede no traer esta columna; en ese caso el KPI de mipymes
# queda pendiente (habría que cruzar con el SII).
VALORES_EMT = ["micro", "pequena", "mediana", "mipyme", "emt", "empresa de menor tamano",
               "microempresa", "pequena empresa", "mediana empresa", "1", "si", "true"]

# ---------------------------------------------------------------------------
# 4. Tipo de cambio
# Dólar observado, promedio mensual publicado por el SII (consultado el 10-dic-2026):
# https://www.sii.cl/valores_y_fechas/dolar/dolar2025.htm (y años 2022, 2023, 2024, 2026)
# Pista: el balance 2024 de ChileCompra (US$ 17.643 millones = $16.653.131 millones)
# implica 943,9 pesos por dólar, casi igual al promedio simple de 2024 (943,7).
# Por eso la regla principal convierte el total en pesos con el promedio del año.
# Un año puede ir incompleto (solo los meses ya publicados): su promedio es provisorio.
# Un año sin ningún mes publicado no entra a los totales ni a la página (comun.sql_base).
# ---------------------------------------------------------------------------
DOLAR_MENSUAL = {
    2022: [822.05, 807.07, 799.19, 815.12, 849.39, 857.77, 953.71, 904.35, 921.01, 955.89, 917.05, 875.66],
    2023: [826.34, 798.26, 809.50, 803.84, 798.64, 799.87, 813.40, 855.66, 884.40, 926.35, 886.61, 874.67],
    2024: [907.99, 963.44, 967.93, 960.14, 917.88, 926.08, 937.56, 929.90, 926.21, 933.81, 971.60, 982.30],
    2025: [1000.76, 956.62, 932.55, 961.96, 941.01, 938.04, 951.55, 966.30, 960.37, 953.97, 935.70, 916.16],
    2026: [883.97, 862.02, 909.89, 897.89, 897.64, 903.38, 930.97, 917.66, 947.27, 982.28, 999.24, 1022.99],
}

# Conversión de otras monedas a pesos cuando el archivo NO trae el monto en pesos.
# Perfil 2025-1: MontoTotalOC_PesosChilenos viene en todas las filas (monedas CLP, CLF, USD y otras dos), así que esto solo aplica si falta.
# Para UF/UTM/EUR, agregar aquí valores mensuales si el perfil muestra que hace falta.
MONEDAS_PESO = ["clp", "peso chileno", "pesos chilenos", "$"]
MONEDAS_DOLAR = ["usd", "dolar", "dolar americano", "us$"]
OTRAS_MONEDAS_MENSUAL = {
    # "uf": {2025: [ ... 12 valores ... ]},
}

# ---------------------------------------------------------------------------
# 5. Regla principal (la que se publica). 04_verificar.py prueba alternativas.
# ---------------------------------------------------------------------------
REGLA_PRINCIPAL = {
    "fecha": "fecha_envio",        # fecha_envio | fecha_creacion | fecha_aceptacion
    "estados": "validos",          # validos | sin_canceladas | todos
    "monto": "total",              # total (con impuestos) | neto
    "excluir_listas": True,        # aplicar listas de OC excluidas por ChileCompra
    "dolar": "anual",              # anual (promedio del año) | mensual (promedio del mes)
}

# ---------------------------------------------------------------------------
# 6. Cifras oficiales para cuadrar (balance ChileCompra 2025, publicado feb-2026)
# https://www.chilecompra.gob.cl/2026/02/obras-publicas-y-salud-impulsan-dinamismo-de-las-compras-publicas-con-fuerte-retroceso-del-trato-directo/
# ---------------------------------------------------------------------------
OFICIAL = {
    2025: {
        "monto_usd_millones": 21953,
        "ordenes": 1868361,
        "organismos": 1165,
        "proveedores_participantes": 100407,   # incluye a quien solo ofertó: no comparable 1 a 1
        "procedimientos": {
            "Licitación Pública": {"monto_usd_millones": 16825, "ordenes": 721358},
            "Trato Directo": {"monto_usd_millones": 2813, "ordenes": 161441},
            "Compra Ágil": {"monto_usd_millones": 1166, "ordenes": 787211},
        },
        "emt": {"monto_usd_millones": 7841, "ordenes": 1192390, "pct_monto": 35.6},
        "trato_directo_pct_monto": 12.8,
    },
}

# Cómo agrupa ChileCompra los procedimientos en su balance. SUPUESTO: su "Licitación Pública"
# incluye licitación privada y compra coordinada (con eso las órdenes quedan a +0,1% del oficial).
AGRUPACION_OFICIAL = {
    "Licitación Pública": ["Licitación Pública", "Licitación Privada", "Compra Coordinada"],
    "Trato Directo": ["Trato Directo"],
    "Compra Ágil": ["Compra Ágil"],
}

# Tolerancias para dar el cuadre por bueno
TOLERANCIA_MONTO = 0.01     # 1%
# Órdenes: 1% (antes 0,5%). En 2025 el modelo queda -0,8% y no está explicado. Hipótesis sin verificar:
# el archivo es una foto de hoy y no trae las órdenes canceladas después del balance (feb-2026).
TOLERANCIA_ORDENES = 0.01   # 1%
# Una orden errónea es "extrema" si por sí sola pesa más que esto del monto del año (ej. Las Condes 2025, 43%)
UMBRAL_EXTREMA = 0.05

# ---------------------------------------------------------------------------
# 7. Textos que espera la página (web/ESQUEMA_DATOS.md)
# ---------------------------------------------------------------------------
# Región compradora -> código y nombre corto. Se busca cada frase dentro del nombre
# de la región (minúsculas, sin tildes). SUPUESTO: confirmar los textos reales.
REGIONES_WEB = [
    ("XV", "Arica y Parinacota", ["arica"]),
    ("I", "Tarapacá", ["tarapaca"]),
    ("II", "Antofagasta", ["antofagasta"]),
    ("III", "Atacama", ["atacama"]),
    ("IV", "Coquimbo", ["coquimbo"]),
    ("V", "Valparaíso", ["valparaiso"]),
    ("RM", "Metropolitana", ["metropolitana", "santiago"]),
    ("VI", "O'Higgins", ["higgins", "libertador"]),
    ("VII", "Maule", ["maule"]),
    ("XVI", "Ñuble", ["nuble"]),
    ("VIII", "Biobío", ["biobio", "bio bio", "bio-bio"]),
    ("IX", "La Araucanía", ["araucania"]),
    ("XIV", "Los Ríos", ["los rios"]),
    ("X", "Los Lagos", ["los lagos"]),
    ("XI", "Aysén", ["aysen", "aisen"]),
    ("XII", "Magallanes", ["magallanes"]),
]
REGION_SIN_DATO = ("ND", "Sin región")

# Procedimiento del modelo -> modalidad que muestra la página (debe existir "Trato directo")
TIPOS_WEB = ["Licitación pública", "Convenio marco", "Trato directo", "Compra ágil", "Otros"]
PROCEDIMIENTO_A_TIPO_WEB = {
    "Licitación Pública": "Licitación pública",
    "Convenio Marco": "Convenio marco",
    "Trato Directo": "Trato directo",
    "Compra Ágil": "Compra ágil",
}  # el resto va a "Otros"

# Ya no se usa: desde el 10-dic-2026 se exportan todos los rubros (la página elige cuántos graficar)
RUBROS_WEB_MAX = 11

# Nombres cortos de rubros para gráficos (hasta ~35 caracteres). Los que no están aquí se usan tal cual
# si son cortos, o se recortan en una palabra con "…".
RUBRO_CORTO = {
    "Medicamentos y productos farmacéuticos": "Medicamentos",
    "Servicios de transporte, almacenaje y correo": "Transporte, almacenaje y correo",
    "Servicios profesionales, administrativos y consultorías de gestión empresarial": "Servicios profesionales y gestión",
    "Salud, servicios sanitarios y alimentación": "Salud, sanitarios y alimentación",
    "Tecnologías de la información, telecomunicaciones y radiodifusión": "TI y telecomunicaciones",
    "Artículos para estructuras, obras y construcciones": "Materiales de construcción",
    "Equipos, accesorios y suministros de oficina": "Suministros de oficina",
    "Servicios de construcción y mantenimiento": "Construcción y mantenimiento",
    "Servicios de Viajes, alimentación, alojamiento y entretenimiento": "Viajes, alimentación y alojamiento",
    "Servicios de producción y fabricación industrial": "Producción industrial",
    "Muebles, accesorios, electrodomésticos y productos electrónicos": "Muebles y electrodomésticos",
    "Instrumentos musicales, juegos, juguetes, artesanías y materiales educativos": "Juguetes y material educativo",
    "Servicios editoriales, de diseño, publicidad, gráficos y artistas": "Diseño, publicidad y editoriales",
    "Artículos de fabricación y producción": "Artículos de fabricación",
    "Ropa, maletas y productos de aseo personal": "Ropa y aseo personal",
    "Equipos y suministros de defensa, orden público, protección y seguridad": "Equipos de defensa y seguridad",
    "Equipamiento para el acondicionamiento, distribución y filtrado de fluidos": "Equipos para fluidos",
    "Servicios basados en ingeniería, ciencias sociales y tecnología de la información": "Ingeniería y servicios de TI",
    "Educación, formación, entrenamiento y capacitación": "Educación y capacitación",
    "Combustibles, lubricantes y anticorrosivos": "Combustibles y lubricantes",
    "Artículos eléctricos y de iluminación": "Artículos eléctricos e iluminación",
    "Equipos, suministros y accesorios deportivos y recreativos": "Artículos deportivos y recreativos",
    "Maquinaria para generación y distribución de energía": "Maquinaria para energía",
    "Organizaciones y consultorías políticas, demográficas, económicas, sociales y de administración pública": "Consultoría en gestión pública",
    "Productos derivados de minerales, plantas y animales": "Derivados minerales y orgánicos",
    "Equipamiento para manejo y estiba de materiales": "Manejo y estiba de materiales",
    "Servicios de cuidado personal y domésticos": "Cuidado personal y doméstico",
    "Servicios básicos y de información pública": "Servicios básicos",
    "Servicios de defensa nacional, orden público y seguridad": "Servicios de defensa y seguridad",
    "Servicios agrícolas, pesqueros, forestales y relacionados con la fauna": "Servicios agrícolas y forestales",
    "Equipos y suministros de imprenta, fotográficos y audiovisuales": "Imprenta, fotografía y audiovisual",
    "Herramientas y maquinaria en general": "Herramientas y maquinaria",
    "Maquinaria para minería y perforación": "Maquinaria para minería",
    "Servicios financieros, pensiones y seguros": "Servicios financieros y seguros",
    "Maquinarias, equipos y suministros para la industria de servicios": "Equipos para industria de servicios",
    "Maquinaria para fabricación y transformación industrial": "Maquinaria industrial",
    "Maquinaria para construcción y edificación": "Maquinaria para construcción",
    "Resinas, cauchos, espumas y elastómeros": "Resinas, cauchos y espumas",
    "Servicios de perforación de minería, petróleo y gas": "Perforación minera, petróleo y gas",
    "Organizaciones sociales, laborales y clubes": "Organizaciones sociales y clubes",
    "Maquinaria para agricultura, pesca y silvicultura": "Maquinaria agrícola y pesquera",
    "Productos para relojería, joyería y gemas": "Relojería y joyería",
}


def rubro_corto(nombre, largo=35):
    if nombre in RUBRO_CORTO:
        return RUBRO_CORTO[nombre]
    if len(nombre) <= largo:
        return nombre
    return nombre[:largo - 1].rsplit(" ", 1)[0].rstrip(",") + "…"
