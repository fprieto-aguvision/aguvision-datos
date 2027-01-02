"""Funciones compartidas por 03_modelo, 04_verificar y 05_exportar."""
import re
import unicodedata

import reglas as R


def normalizar(texto):
    """Minúsculas, sin tildes, sin espacios ni signos. 'Monto Total_OC' -> 'montototaloc'."""
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", t.lower())


def texto_sql(valor):
    return "'" + str(valor).replace("'", "''") + "'"


def macros(con):
    """Macros SQL para leer números y fechas que vienen como texto."""
    con.execute("""
        CREATE OR REPLACE TEMP MACRO num(x) AS TRY_CAST(
            CASE
                WHEN x IS NULL OR trim(x) = '' THEN NULL
                WHEN trim(x) LIKE '%,%' AND trim(x) LIKE '%.%'
                     THEN replace(replace(trim(x), '.', ''), ',', '.')   -- 1.234,56
                WHEN trim(x) LIKE '%,%' THEN replace(trim(x), ',', '.')  -- 1234,56
                ELSE trim(x)
            END AS DOUBLE)
    """)
    con.execute("""
        CREATE OR REPLACE TEMP MACRO fecha(x) AS try_strptime(trim(x), [
            '%Y-%m-%d %H:%M:%S.%f', '%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d',
            '%d-%m-%Y %H:%M:%S', '%d-%m-%Y %H:%M', '%d-%m-%Y',
            '%d/%m/%Y %H:%M:%S', '%d/%m/%Y %H:%M', '%d/%m/%Y'])
    """)
    con.execute("""
        CREATE OR REPLACE TEMP MACRO norm(x) AS lower(trim(strip_accents(coalesce(x, ''))))
    """)


# ---------------------------------------------------------------------------
# Reglas de negocio traducidas a SQL sobre plata.oc
# ---------------------------------------------------------------------------
COLUMNA_FECHA = {
    "fecha_envio": "fecha_envio",
    "fecha_creacion": "fecha_creacion",
    "fecha_aceptacion": "fecha_aceptacion",
}

FILTRO_ESTADO = {
    "validos": "estado_valido",
    "sin_canceladas": "NOT es_cancelada",
    "todos": "TRUE",
}

COLUMNA_MONTO_CLP = {
    "total": "monto_clp_total",
    "neto": "monto_clp_neto",
}


def expr_fecha(regla):
    return COLUMNA_FECHA[regla["fecha"]]


def expr_filtro(regla):
    partes = [FILTRO_ESTADO[regla["estados"]]]
    if regla["excluir_listas"]:
        partes.append("NOT excluida")
    return " AND ".join(partes)


def expr_monto_usd(regla, alias_dolar="d"):
    """Monto en dólares de cada orden según la regla. Requiere JOIN con plata.dolar AS d."""
    monto = COLUMNA_MONTO_CLP[regla["monto"]]
    valor = "d.valor_anual" if regla["dolar"] == "anual" else "d.valor_mes"
    return f"{monto} / {valor.replace('d.', alias_dolar + '.')}"


def sql_base(regla, anio=None):
    """Órdenes que cuentan según la regla, con año, mes y monto en dólares."""
    f = expr_fecha(regla)
    # d.anio IS NOT NULL: un año sin dólar publicado no se puede expresar en US$ y no se cuenta
    where = expr_filtro(regla) + f" AND {f} IS NOT NULL AND d.anio IS NOT NULL"
    if anio is not None:
        where += f" AND year({f}) = {int(anio)}"
    return f"""
        SELECT o.*, year({f}) AS anio, month({f}) AS mes,
               {COLUMNA_MONTO_CLP[regla['monto']]} AS monto_clp,
               {expr_monto_usd(regla)} AS monto_usd
        FROM plata.oc o
        LEFT JOIN plata.dolar d ON d.anio = year({f}) AND d.mes = month({f})
        WHERE {where}
    """


def sql_procedimiento():
    """CASE que clasifica cada orden en un procedimiento de compra (ver reglas.PROCEDIMIENTOS)."""
    ramas = [
        "WHEN norm(es_compra_agil) IN ('1','si','true','s') THEN 'Compra Ágil'",
        "WHEN norm(es_trato_directo) IN ('1','si','true','s') THEN 'Trato Directo'",
    ]
    for nombre, frases, _ in R.PROCEDIMIENTOS:
        for fr in frases:
            patron = texto_sql(f"%{fr}%")
            ramas.append(f"WHEN norm(procedencia) LIKE {patron} OR norm(tipo_oc) LIKE {patron} "
                         f"THEN {texto_sql(nombre)}")
    for nombre, _, codigos in R.PROCEDIMIENTOS:
        if codigos:
            lista = ", ".join(texto_sql(c.upper()) for c in codigos)
            ramas.append(f"WHEN upper(trim(codigo_tipo_oc)) IN ({lista}) THEN {texto_sql(nombre)}")
    return "CASE " + " ".join(ramas) + f" ELSE {texto_sql(R.PROCEDIMIENTO_OTRO)} END"


def sql_region(columna):
    """CASE que lleva un nombre de región (con sus muchas variantes de escritura) a su código."""
    ramas = " ".join(
        "WHEN " + " OR ".join(f"norm({columna}) LIKE {texto_sql('%' + fr + '%')}" for fr in frases)
        + f" THEN {texto_sql(cod)}" for cod, _, frases in R.REGIONES_WEB)
    return f"CASE {ramas} ELSE {texto_sql(R.REGION_SIN_DATO[0])} END"
