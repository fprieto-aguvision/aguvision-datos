"""Tamaño del proveedor: cruza plata.oc con la nómina de empresas del SII por RUT y rehace oro.

Uso (después de 03_modelo.py, y antes de 04_verificar.py y 05_exportar.py):
    python scripts/06_tamano.py                 # cruza y rehace oro
    python scripts/06_tamano.py --generar-mapa  # (en el PC) escribe referencias/sii_tramo.parquet

De dónde saca el tramo, en este orden:
    1. Las nóminas .txt del SII en config.DATOS_EXTERNOS / "sii" (PC de Felipe, ~2 GB).
    2. El mapa compacto referencias/sii_tramo.parquet (va versionado en el repo; lo usa GitHub Actions).
       Trae rut, anio y tramo de TODA la nómina más reciente (así cubre proveedores nuevos) y, de
       los años anteriores, solo los RUT que aparecen en órdenes. Hay que regenerarlo cuando el
       SII publique una nómina nueva (una vez al año, segundo semestre).
    3. Si no hay ninguno, avisa y termina sin error (las órdenes quedan sin tamaño).

Fuente: SII, "Nómina de empresas personas jurídicas" (un .txt por año comercial)
    https://www.sii.cl/sobre_el_sii/nominapersonasjuridicas.html
    Los zip se bajan a mano y se descomprimen en config.DATOS_EXTERNOS / "sii" (PUB_EMPRESAS_PJ_*.txt).
    Formato visto el 10-dic-2026: UTF-8 (2020-2024 con unos 40 bytes rotos), tabulador, CRLF,
    encabezado con nombres cortados a 32 caracteres, RUT y DV en columnas separadas.

Qué hace:
    1. plata.sii_tramo: una fila por (RUT, año comercial) solo para los RUT que aparecen en plata.oc.
    2. plata.oc_tamano: una fila por orden con el tramo usado y su grupo (Micro, Pequeña, Mediana,
       Grande, Sin información, Persona natural, Sin clasificar, RUT no válido).
       Para una orden del año Y se usa la nómina del año comercial más reciente que sea <= Y
       (2026 usa 2025 mientras el SII no publique 2026).
    3. Actualiza plata.oc.tamano_proveedor y plata.oc.es_emt (TRUE micro/pequeña/mediana,
       FALSE grande, NULL todo lo que no se pudo clasificar) y rehace oro con 03_modelo.construir_oro.
    4. Escribe docs/tamano_proveedores.md con la cobertura y la comparación con la cifra oficial.

Ojo: 03_modelo.py (incluido "rehacer") reconstruye plata.oc y borra el tamaño. Después de
cada corrida de 03 hay que volver a correr este script.
"""
import importlib.util
import sys
from pathlib import Path

import duckdb

import reglas as R
from comun import macros, normalizar, sql_base
from config import BASE_DUCKDB, DATOS_EXTERNOS, DOCS, RAIZ

CARPETA_SII = DATOS_EXTERNOS / "sii"
MAPA_SII = RAIZ / "referencias" / "sii_tramo.parquet"
# Razón social por RUT (solo proveedores con órdenes). La usa 05_exportar.py para el top de proveedores.
MAPA_RAZON = RAIZ / "referencias" / "sii_razon_social.parquet"

# Tramo según ventas del SII (13 valores) -> grupo de tamaño. Ver notas metodológicas de la nómina.
GRUPO_TRAMO = {1: "Sin información", 2: "Micro", 3: "Micro", 4: "Micro",
               5: "Pequeña", 6: "Pequeña", 7: "Pequeña", 8: "Mediana", 9: "Mediana",
               10: "Grande", 11: "Grande", 12: "Grande", 13: "Grande"}
GRUPOS_EMT = ("Micro", "Pequeña", "Mediana")
ORDEN_GRUPOS = ["Micro", "Pequeña", "Mediana", "Grande", "Sin información",
                "Persona natural", "Sin clasificar", "RUT no válido"]
# Los RUT de personas jurídicas parten en 50.000.000; bajo eso son personas naturales.
RUT_MIN_PJ = 50_000_000

# Columnas que se buscan en el encabezado (comparadas con comun.normalizar, por prefijo)
COLS_SII = {"anio": "anocomercial", "rut": "rut", "dv": "dv", "tramo": "tramosegunventas",
            "trabajadores": "numerodetrabajadores", "region": "region", "rubro": "rubroeconomico",
            "razon": "razonsocial"}


def fmt_n(x, dec=0):
    if x is None:
        return "s/d"
    return f"{x:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_pct(x):
    return "s/d" if x is None else fmt_n(x, 1) + "%"


def leer_nomina(con, archivo):
    ruta = str(archivo).replace("\\", "/")
    fuente = (f"read_csv('{ruta}', delim='\t', header=true, all_varchar=true, quote='', "
              f"ignore_errors=true, encoding='utf-8')")
    reales = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM {fuente}").fetchall()]
    elegidas = {}
    for logico, prefijo in COLS_SII.items():
        cand = [c for c in reales if normalizar(c) == prefijo] or \
               [c for c in reales if normalizar(c).startswith(prefijo)]
        if not cand and logico in ("anio", "rut", "tramo"):
            sys.exit(f"{archivo.name}: no encontré la columna '{logico}'. Columnas: {reales}")
        elegidas[logico] = cand[0] if cand else None
    sel = ", ".join(
        (f'"{c}"' if c else "NULL") + f" AS {logico}" for logico, c in elegidas.items())
    return f"SELECT {sel} FROM {fuente}"


def nominas():
    return sorted(CARPETA_SII.glob("PUB_EMPRESAS_PJ_*.txt"))


def cargar_sii(con):
    """Llena plata.sii_tramo desde las nóminas .txt o, si no están, desde el mapa parquet.
    Devuelve False si no hay ninguna fuente."""
    archivos = nominas()
    con.execute("""CREATE OR REPLACE TEMP TABLE ruts_oc AS
        SELECT DISTINCT rut_num FROM oc_rut WHERE rut_num IS NOT NULL""")
    if not archivos:
        if not MAPA_SII.exists():
            return False
        ruta = str(MAPA_SII).replace("\\", "/")
        con.execute(f"""CREATE OR REPLACE TABLE plata.sii_tramo AS
            SELECT rut::BIGINT AS rut, anio::INTEGER AS anio, tramo::INTEGER AS tramo,
                   NULL::INTEGER AS trabajadores, NULL::VARCHAR AS region, NULL::VARCHAR AS rubro
            FROM read_parquet('{ruta}') WHERE rut IN (SELECT rut_num FROM ruts_oc)""")
        n, a0, a1 = con.execute("SELECT count(*), min(anio), max(anio) FROM plata.sii_tramo").fetchone()
        print(f"  mapa {MAPA_SII.name}: {fmt_n(n)} filas con órdenes (años {a0} a {a1})")
        return True
    con.execute("""CREATE OR REPLACE TABLE plata.sii_tramo (
        rut BIGINT, anio INTEGER, tramo INTEGER, trabajadores INTEGER, region VARCHAR, rubro VARCHAR,
        archivo VARCHAR)""")
    for a in archivos:
        con.execute(f"""INSERT INTO plata.sii_tramo
            SELECT TRY_CAST(rut AS BIGINT), TRY_CAST(anio AS INTEGER), TRY_CAST(tramo AS INTEGER),
                   TRY_CAST(trabajadores AS INTEGER), region, rubro, '{a.name}'
            FROM ({leer_nomina(con, a)}) s
            WHERE TRY_CAST(rut AS BIGINT) IN (SELECT rut_num FROM ruts_oc)""")
        n = con.execute("SELECT count(*) FROM plata.sii_tramo WHERE archivo = ?", [a.name]).fetchone()[0]
        print(f"  {a.name}: {fmt_n(n)} RUT con órdenes")
    # si un RUT se repite en el mismo año, se queda el tramo mayor (pasa en muy pocas filas)
    con.execute("""CREATE OR REPLACE TABLE plata.sii_tramo AS
        SELECT rut, anio, max(tramo) AS tramo, max(trabajadores) AS trabajadores,
               any_value(region) AS region, any_value(rubro) AS rubro
        FROM plata.sii_tramo WHERE rut IS NOT NULL AND anio IS NOT NULL GROUP BY rut, anio""")
    return True


def generar_mapa(con):
    """Escribe referencias/sii_tramo.parquet desde las nóminas .txt (correr en el PC)."""
    archivos = nominas()
    if not archivos:
        sys.exit(f"No hay nóminas del SII en {CARPETA_SII}.")
    partes = []
    for a in archivos:
        partes.append(f"""SELECT TRY_CAST(rut AS BIGINT) AS rut, TRY_CAST(anio AS SMALLINT) AS anio,
                                  TRY_CAST(tramo AS TINYINT) AS tramo, nullif(trim(razon), '') AS razon
                           FROM ({leer_nomina(con, a)}) s""")
    con.execute("CREATE OR REPLACE TEMP TABLE nom AS SELECT rut, anio, max(tramo) AS tramo, max(razon) AS razon FROM ("
                + " UNION ALL ".join(partes) + ") WHERE rut IS NOT NULL AND anio IS NOT NULL GROUP BY rut, anio")
    ultimo = con.execute("SELECT max(anio) FROM nom").fetchone()[0]
    hay_oc = con.execute("""SELECT count(*) FROM information_schema.tables
                            WHERE table_schema = 'plata' AND table_name = 'oc'""").fetchone()[0]
    filtro = "TRUE"
    if hay_oc:
        con.execute("""CREATE OR REPLACE TEMP TABLE ruts_oc AS
            SELECT DISTINCT TRY_CAST(split_part(replace(trim(id_proveedor), '.', ''), '-', 1) AS BIGINT) AS rut
            FROM plata.oc""")
        filtro = f"anio = {ultimo} OR rut IN (SELECT rut FROM ruts_oc)"
    else:
        print("  AVISO: no hay plata.oc; el mapa incluye todos los años completos.")
    MAPA_SII.parent.mkdir(parents=True, exist_ok=True)
    ruta = str(MAPA_SII).replace("\\", "/")
    con.execute(f"""COPY (SELECT rut, anio, tramo FROM nom WHERE {filtro} ORDER BY anio, rut)
                    TO '{ruta}' (FORMAT parquet, COMPRESSION zstd)""")
    n = con.execute(f"SELECT count(*) FROM read_parquet('{ruta}')").fetchone()[0]
    print(f"  {MAPA_SII}: {fmt_n(n)} filas, {MAPA_SII.stat().st_size / 1e6:.1f} MB (nómina más reciente: {ultimo})")
    # Razón social: la de la nómina más reciente donde aparece el RUT. Solo RUT con órdenes, para que
    # el archivo sea chico; los proveedores nuevos se quedan con el nombre que trae ChileCompra.
    filtro_rs = "rut IN (SELECT rut FROM ruts_oc)" if hay_oc else f"anio = {ultimo}"
    ruta = str(MAPA_RAZON).replace("\\", "/")
    con.execute(f"""COPY (SELECT rut, arg_max(razon, anio) AS razon_social FROM nom
                          WHERE razon IS NOT NULL AND rut >= {RUT_MIN_PJ} AND ({filtro_rs})
                          GROUP BY rut ORDER BY rut)
                    TO '{ruta}' (FORMAT parquet, COMPRESSION zstd)""")
    n = con.execute(f"SELECT count(*) FROM read_parquet('{ruta}')").fetchone()[0]
    print(f"  {MAPA_RAZON}: {fmt_n(n)} razones sociales, {MAPA_RAZON.stat().st_size / 1e6:.1f} MB")


def construir_tamano(con):
    grupos = " ".join(f"WHEN {t} THEN '{g}'" for t, g in GRUPO_TRAMO.items())
    con.execute(f"""CREATE OR REPLACE TABLE plata.oc_tamano AS
        WITH cand AS (
            SELECT o.codigo, o.rut_num, o.anio_oc, s.anio AS anio_nomina, s.tramo,
                   row_number() OVER (PARTITION BY o.codigo ORDER BY s.anio DESC) AS rk
            FROM oc_rut o
            LEFT JOIN plata.sii_tramo s ON s.rut = o.rut_num AND s.anio <= o.anio_oc
        )
        SELECT codigo, rut_num, anio_oc, anio_nomina, tramo,
            CASE
                WHEN rut_num IS NULL THEN 'RUT no válido'
                WHEN tramo IS NOT NULL THEN CASE tramo {grupos} ELSE 'Sin información' END
                WHEN rut_num < {RUT_MIN_PJ} THEN 'Persona natural'
                ELSE 'Sin clasificar'
            END AS grupo
        FROM cand WHERE rk = 1""")
    emt = ", ".join(f"'{g}'" for g in GRUPOS_EMT)
    con.execute(f"""CREATE OR REPLACE TABLE plata.oc AS
        SELECT o.* REPLACE (
                   t.grupo AS tamano_proveedor,
                   CASE WHEN t.grupo IN ({emt}) THEN TRUE
                        WHEN t.grupo = 'Grande' THEN FALSE END AS es_emt)
        FROM plata.oc o LEFT JOIN plata.oc_tamano t USING (codigo)""")


def rehacer_oro(con):
    ruta = Path(__file__).with_name("03_modelo.py")
    spec = importlib.util.spec_from_file_location("modelo03", ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.construir_oro(con)


def reporte(con):
    regla = R.REGLA_PRINCIPAL
    anios = [r[0] for r in con.execute(
        f"SELECT DISTINCT anio FROM ({sql_base(regla)}) ORDER BY 1").fetchall()]
    md = ["# Tamaño de proveedores (cruce con nómina SII)", "",
          "Generado por `scripts/06_tamano.py` con la regla principal de `reglas.py`.",
          "Fuente de tamaño: SII, nómina de empresas personas jurídicas, tramo según ventas.",
          "La nómina no incluye personas naturales: quedan como \"Persona natural\" (sin tamaño).", ""]
    for anio in anios:
        filas = con.execute(f"""
            SELECT coalesce(tamano_proveedor, 'Sin clasificar') AS g, count(DISTINCT id_proveedor),
                   count(*), sum(monto_usd) / 1e6
            FROM ({sql_base(regla, anio)}) GROUP BY 1""").fetchall()
        tot_p = con.execute(f"SELECT count(DISTINCT id_proveedor) FROM ({sql_base(regla, anio)})").fetchone()[0]
        tot_o = sum(f[2] for f in filas)
        tot_m = sum(f[3] or 0 for f in filas)
        por = {f[0]: f for f in filas}
        md += [f"## {anio}", "", "| Tamaño | Proveedores | Órdenes | % órdenes | US$ millones | % monto |",
               "|---|---|---|---|---|---|"]
        for g in ORDEN_GRUPOS:
            if g in por:
                _, p, o, m = por[g]
                md.append(f"| {g} | {fmt_n(p)} | {fmt_n(o)} | {fmt_pct(100 * o / tot_o)} "
                          f"| {fmt_n(m, 1)} | {fmt_pct(100 * (m or 0) / tot_m)} |")
        md.append(f"| **Total** | {fmt_n(tot_p)} | {fmt_n(tot_o)} | 100% | {fmt_n(tot_m, 1)} | 100% |")
        emt_o = sum(por[g][2] for g in GRUPOS_EMT if g in por)
        emt_m = sum(por[g][3] or 0 for g in GRUPOS_EMT if g in por)
        pn_o = por.get("Persona natural", (0, 0, 0, 0))[2]
        pn_m = por.get("Persona natural", (0, 0, 0, 0))[3] or 0
        md += ["", f"- Mipyme (micro + pequeña + mediana): {fmt_pct(100 * emt_m / tot_m)} del monto y "
                   f"{fmt_pct(100 * emt_o / tot_o)} de las órdenes.",
               f"- Si todas las personas naturales fueran mipyme: {fmt_pct(100 * (emt_m + pn_m) / tot_m)} del monto y "
               f"{fmt_pct(100 * (emt_o + pn_o) / tot_o)} de las órdenes (cota superior)."]
        of = R.OFICIAL.get(anio, {}).get("emt")
        if of:
            of_o = R.OFICIAL[anio]["ordenes"]
            md.append(f"- Oficial ChileCompra {anio}: {fmt_pct(of['pct_monto'])} del monto "
                      f"(US$ {fmt_n(of['monto_usd_millones'])} millones) y {fmt_pct(100 * of['ordenes'] / of_o)} "
                      f"de las órdenes ({fmt_n(of['ordenes'])}).")
        # por procedimiento, para ubicar la diferencia con la cifra oficial
        proc = con.execute(f"""
            SELECT procedimiento, count(*), sum(monto_usd) / 1e6,
                   count(*) FILTER (WHERE es_emt), sum(monto_usd) FILTER (WHERE es_emt) / 1e6
            FROM ({sql_base(regla, anio)}) GROUP BY 1 ORDER BY 3 DESC""").fetchall()
        md += ["", "| Procedimiento | Órdenes | % órdenes mipyme | US$ millones | % monto mipyme |",
               "|---|---|---|---|---|"]
        md += [f"| {p} | {fmt_n(o)} | {fmt_pct(100 * (eo or 0) / o)} | {fmt_n(m, 1)} "
               f"| {fmt_pct(100 * (em or 0) / m if m else None)} |" for p, o, m, eo, em in proc]
        top = con.execute(f"""
            SELECT any_value(nombre_proveedor), id_proveedor, any_value(tamano_proveedor), count(*),
                   sum(monto_usd) / 1e6 AS m
            FROM ({sql_base(regla, anio)}) GROUP BY id_proveedor ORDER BY m DESC LIMIT 15""").fetchall()
        md += ["", "Los 15 proveedores con más monto (para revisar a mano su tamaño):", "",
               "| Proveedor | RUT | Tamaño SII | Órdenes | US$ millones |", "|---|---|---|---|---|"]
        md += [f"| {n} | {r} | {g} | {fmt_n(o)} | {fmt_n(m, 1)} |" for n, r, g, o, m in top]
        md.append("")
    salida = DOCS / "tamano_proveedores.md"
    salida.write_text("\n".join(md), encoding="utf-8")
    print(f"  reporte: {salida}")


def main(args):
    if "--generar-mapa" in args:
        con = duckdb.connect(str(BASE_DUCKDB), read_only=True) if BASE_DUCKDB.exists() else duckdb.connect()
        generar_mapa(con)
        con.close()
        return
    if not nominas() and not MAPA_SII.exists():
        print(f"AVISO: no hay nóminas del SII en {CARPETA_SII} ni mapa {MAPA_SII}. "
              "Las órdenes quedan sin tamaño de proveedor.")
        return
    con = duckdb.connect(str(BASE_DUCKDB))
    macros(con)
    # RUT del proveedor: "76.432.529-K" -> 76432529 (sin validar DV; el SII ya trae DV válido)
    con.execute("""CREATE OR REPLACE TEMP TABLE oc_rut AS
        SELECT codigo, year(fecha_envio) AS anio_oc,
               CASE WHEN regexp_matches(replace(replace(trim(id_proveedor), '.', ''), ' ', ''), '^[0-9]{6,9}-[0-9kK]$')
                    THEN TRY_CAST(split_part(replace(trim(id_proveedor), '.', ''), '-', 1) AS BIGINT) END AS rut_num
        FROM plata.oc""")
    print("Nómina SII")
    cargar_sii(con)
    print("Tamaño por orden")
    construir_tamano(con)
    print(con.execute("""SELECT grupo, count(*) FROM plata.oc_tamano GROUP BY 1 ORDER BY 2 DESC""").fetchall())
    print("Oro")
    rehacer_oro(con)
    reporte(con)
    con.close()
    print("Listo. Ahora: python scripts/04_verificar.py y python scripts/05_exportar.py")


if __name__ == "__main__":
    main(sys.argv[1:])
