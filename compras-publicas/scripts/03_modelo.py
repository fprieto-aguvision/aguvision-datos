"""Arma el modelo en DuckDB: bronce (líneas tal cual), plata (una fila por orden) y oro (agregados).

Uso:
    python scripts/03_modelo.py 2025-1        # carga un mes y rehace plata y oro
    python scripts/03_modelo.py 2025          # carga todos los meses descargados de 2025
    python scripts/03_modelo.py todo          # carga todo lo descargado
    python scripts/03_modelo.py rehacer       # no carga nada nuevo, solo rehace plata y oro
    python scripts/03_modelo.py historico CARPETA          # guarda plata.oc en un parquet por mes
    python scripts/03_modelo.py diario CARPETA 2026-11 2026-12
        # actualización diaria liviana: carga solo esos meses desde los CSV, toma los demás de los
        # parquet de CARPETA, vuelve a aplicar las listas de excluidas a todo, rehace oro y
        # reescribe en CARPETA los parquet de los meses cargados. Lo usa GitHub Actions.
        # Ojo: los meses que vienen de parquet conservan las reglas con que se calcularon
        # (procedimiento, estados, tamaño). Si cambian las reglas, regenerar el histórico completo.

Base: datos/plata/compras.duckdb, con tres esquemas:
    bronce.oc_lineas   una fila por línea de producto, columnas como texto, con su periodo de origen
    bronce.mapeo       qué columna real del CSV se usó para cada nombre lógico, por periodo
    plata.oc           una fila por orden de compra (deduplicada por Codigo), con montos en pesos
    plata.excluidas    órdenes que ChileCompra excluye de sus cifras (listas de datos complementarios)
    plata.dolar        dólar observado mensual y promedio anual (reglas.DOLAR_MENSUAL)
    oro.*              agregados con la regla principal (reglas.REGLA_PRINCIPAL)

Volver a cargar un periodo reemplaza sus filas: se puede correr las veces que haga falta.
"""
import sys
import time
import unicodedata

import duckdb

import reglas as R
from comun import macros, normalizar, texto_sql, sql_base, sql_procedimiento, sql_region
from config import DATOS_CRUDOS, DATOS_UTF8, BASE_DUCKDB, a_utf8

TODAS = {**R.COLUMNAS_OBLIGATORIAS, **R.COLUMNAS_OPCIONALES}


# ---------------------------------------------------------------------------
# Bronce
# ---------------------------------------------------------------------------
def periodos_disponibles():
    # Un mes está disponible si tiene CSV original (bronce/oc) o su copia UTF-8 (bronce/oc_utf8).
    # Los CSV originales se pueden borrar para ahorrar espacio: se reconstruyen desde los zip.
    salida = set()
    for carpeta in (DATOS_CRUDOS / "oc", DATOS_UTF8):
        if not carpeta.exists():
            continue
        for p in carpeta.iterdir():
            if p.is_dir() and "-" in p.name and any(p.rglob("*.csv")):
                a, m = p.name.split("-")
                salida.add((int(a), int(m), p.name))
    return [n for *_, n in sorted(salida)]


def elegir_periodos(arg):
    todos = periodos_disponibles()
    if arg == "todo":
        return todos
    if "-" in arg:
        return [arg] if arg in todos else []
    return [p for p in todos if p.startswith(arg + "-")]


def leer_crudo(con, periodo):
    """ChileCompra publica en Windows-1252, separado por ';', con saltos de línea dentro de comillas.
    Se lee la copia UTF-8 de datos/bronce/oc_utf8 (la misma que usa 02_perfil.py); si no existe, se crea."""
    origen = DATOS_CRUDOS / "oc" / periodo
    originales = [a for a in origen.rglob("*") if a.is_file() and a.suffix.lower() == ".csv"] if origen.exists() else []
    for csv in originales:
        r = a_utf8(csv, DATOS_UTF8 / periodo / csv.relative_to(origen))
        if r:
            print(f"    {csv.name}: {r} bytes sin carácter reemplazados por \ufffd al pasar a UTF-8")
    patron = str(DATOS_UTF8 / periodo).replace("\\", "/") + "/**/*.csv"
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE crudo AS
        SELECT * FROM read_csv('{patron}', all_varchar=true, encoding='utf-8', delim=';', quote='"',
                               escape='"', header=true, union_by_name=true, filename=true,
                               ignore_errors=false)
    """)
    return "cp1252 -> utf-8"


def mapear(columnas_reales, periodo):
    por_norm = {normalizar(c): c for c in columnas_reales}
    mapa, faltan = {}, []
    for logico, candidatos in TODAS.items():
        real = next((por_norm[normalizar(c)] for c in candidatos if normalizar(c) in por_norm), None)
        mapa[logico] = real
        if real is None and logico in R.COLUMNAS_OBLIGATORIAS:
            faltan.append(f"{logico} (probé: {', '.join(candidatos)})")
    if faltan:
        sys.exit(f"[{periodo}] Faltan columnas obligatorias: {'; '.join(faltan)}.\n"
                 f"Columnas del archivo: {', '.join(columnas_reales)}\n"
                 "Agrega el nombre real en reglas.COLUMNAS_OBLIGATORIAS.")
    return mapa


def crear_esquemas(con):
    for e in ("bronce", "plata", "oro"):
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {e}")
    cols = ", ".join(f'"{c}" VARCHAR' for c in TODAS)
    con.execute(f"""CREATE TABLE IF NOT EXISTS bronce.oc_lineas
                    (periodo VARCHAR, periodo_orden INTEGER, archivo VARCHAR, {cols})""")
    con.execute("""CREATE TABLE IF NOT EXISTS bronce.mapeo
                   (periodo VARCHAR, logico VARCHAR, columna_real VARCHAR, codificacion VARCHAR)""")


def cargar_periodo(con, periodo):
    t0 = time.time()
    enc = leer_crudo(con, periodo)
    reales = [r[0] for r in con.execute("DESCRIBE crudo").fetchall() if r[0] != "filename"]
    mapa = mapear(reales, periodo)
    a, m = periodo.split("-")
    orden = int(a) * 100 + int(m)
    selects = ", ".join(
        # ChileCompra usa el texto "NA" como vacío: se guarda como NULL desde bronce
        (f'nullif(nullif(trim("{real}"), \'\'), \'NA\') AS "{logico}"' if real else f'NULL::VARCHAR AS "{logico}"')
        for logico, real in mapa.items()
    )
    con.execute("DELETE FROM bronce.oc_lineas WHERE periodo = ?", [periodo])
    con.execute("DELETE FROM bronce.mapeo WHERE periodo = ?", [periodo])
    con.execute(f"""INSERT INTO bronce.oc_lineas
                    SELECT '{periodo}', {orden}, filename, {selects} FROM crudo""")
    con.executemany("INSERT INTO bronce.mapeo VALUES (?, ?, ?, ?)",
                    [(periodo, k, v, enc) for k, v in mapa.items()])
    n = con.execute("SELECT count(*) FROM bronce.oc_lineas WHERE periodo = ?", [periodo]).fetchone()[0]
    sin = [k for k, v in mapa.items() if v is None]
    print(f"  {periodo}: {n:,} líneas".replace(",", ".") + f" ({enc}, {time.time() - t0:.0f} s)")
    if sin:
        print(f"    columnas opcionales no encontradas: {', '.join(sin)}")
    con.execute("DROP TABLE crudo")


# ---------------------------------------------------------------------------
# Plata
# ---------------------------------------------------------------------------
def cargar_excluidas(con):
    con.execute("CREATE OR REPLACE TABLE plata.excluidas (codigo VARCHAR, motivo VARCHAR)")
    carpeta = DATOS_CRUDOS / "excluidas"
    archivos = sorted(carpeta.glob("*.csv")) if carpeta.exists() else []
    if not archivos:
        print("  AVISO: no hay listas de excluidas. Corre: python scripts/01_descargar.py excluidas")
        return
    for arch in archivos:
        # SUPUESTO: mismo formato que las órdenes (Windows-1252); se pasa a UTF-8 y se deja que DuckDB detecte el separador
        utf8 = DATOS_UTF8 / "excluidas" / arch.name
        a_utf8(arch, utf8)
        ruta = str(utf8).replace("\\", "/")
        con.execute(f"""CREATE OR REPLACE TEMP TABLE ex AS
                        SELECT * FROM read_csv('{ruta}', all_varchar=true, encoding='utf-8', header=true)""")
        cols = [r[0] for r in con.execute("DESCRIBE ex").fetchall()]
        # La columna con el código de la OC es la que más valores tiene con forma 1234-56-SE25
        # (en 2025: porCode en la lista de moneda y numoc en la de monto; las columnas porID/idoc son el ID numérico)
        col = max(cols, key=lambda c: con.execute(
            f"""SELECT count(*) FROM ex WHERE regexp_matches(trim("{c}"), '^[0-9]+-[0-9]+-[A-Za-z0-9]+$')""").fetchone()[0])
        con.execute(f"""INSERT INTO plata.excluidas
                        SELECT DISTINCT trim("{col}"), {texto_sql(arch.stem)} FROM ex
                        WHERE "{col}" IS NOT NULL AND trim("{col}") <> ''""")
        n = con.execute("SELECT count(*) FROM plata.excluidas WHERE motivo = ?", [arch.stem]).fetchone()[0]
        print(f"  excluidas {arch.name}: {n:,} códigos (columna '{col}')".replace(",", "."))


def cargar_dolar(con):
    filas = []
    for anio, meses in R.DOLAR_MENSUAL.items():
        prom = sum(meses) / len(meses)
        # año en curso: los meses que el SII aún no publica toman el último valor publicado
        completos = list(meses) + [meses[-1]] * (12 - len(meses))
        filas += [(anio, i + 1, v, prom) for i, v in enumerate(completos)]
    con.execute("CREATE OR REPLACE TABLE plata.dolar (anio INTEGER, mes INTEGER, valor_mes DOUBLE, valor_anual DOUBLE)")
    con.executemany("INSERT INTO plata.dolar VALUES (?, ?, ?, ?)", filas)


def lista_sql(valores):
    return ", ".join(texto_sql(normalizar_estado(v)) for v in valores)


def normalizar_estado(v):
    return unicodedata.normalize("NFKD", v).encode("ascii", "ignore").decode().lower().strip()


def construir_plata(con):
    t0 = time.time()
    cargar_excluidas(con)
    cargar_dolar(con)
    no_validos = lista_sql(R.ESTADOS_NO_VALIDOS)
    pesos = lista_sql(R.MONEDAS_PESO)
    dolares = lista_sql(R.MONEDAS_DOLAR)
    emt = lista_sql(R.VALORES_EMT)

    otras = ["SELECT NULL::VARCHAR AS moneda, NULL::INTEGER AS anio, NULL::INTEGER AS mes, NULL::DOUBLE AS valor"]
    for mon, por_anio in R.OTRAS_MONEDAS_MENSUAL.items():
        for anio, meses in por_anio.items():
            for i, v in enumerate(meses):
                otras.append(f"SELECT {texto_sql(normalizar_estado(mon))}, {anio}, {i + 1}, {v}")
    con.execute("CREATE OR REPLACE TEMP TABLE otras_monedas AS " + " UNION ALL ".join(otras))

    con.execute(f"""
        CREATE OR REPLACE TABLE plata.oc AS
        WITH ultimo AS (   -- si una orden aparece en varios meses, manda el archivo más reciente
            SELECT codigo, max(periodo_orden) AS periodo_orden
            FROM bronce.oc_lineas WHERE codigo IS NOT NULL AND trim(codigo) <> ''
            GROUP BY codigo
        ),
        apariciones AS (
            SELECT codigo, count(DISTINCT periodo) AS n_periodos FROM bronce.oc_lineas GROUP BY codigo
        ),
        lineas AS (
            SELECT l.*, row_number() OVER (PARTITION BY l.codigo ORDER BY num(l.total_linea_neto) DESC NULLS LAST, l.rubro_n1, l.codigo_onu, l.estado) AS rk
            FROM bronce.oc_lineas l JOIN ultimo u USING (codigo, periodo_orden)
        ),
        lin AS (
            SELECT codigo, count(*) AS n_lineas, sum(num(total_linea_neto)) AS suma_lineas_neto,
                   any_value(rubro_n1) FILTER (WHERE rk = 1) AS rubro_principal,
                   any_value(codigo_onu) FILTER (WHERE rk = 1) AS onu_principal
            FROM lineas GROUP BY codigo
        ),
        cab AS (SELECT * FROM lineas WHERE rk = 1),
        base AS (
            SELECT
                trim(c.codigo) AS codigo, c.periodo AS periodo_archivo, lin.n_lineas, ap.n_periodos,
                fecha(c.fecha_envio) AS fecha_envio, fecha(c.fecha_creacion) AS fecha_creacion,
                fecha(c.fecha_aceptacion) AS fecha_aceptacion,
                c.estado, norm(c.estado) AS estado_norm,
                c.moneda, norm(c.moneda) AS moneda_norm,
                num(c.monto_total_oc) AS monto_total_oc,
                num(c.monto_total_oc_clp) AS monto_total_oc_clp_archivo,
                num(c.impuestos_oc) AS impuestos_oc,
                coalesce(num(c.total_neto_oc), num(c.monto_total_oc) - num(c.impuestos_oc)) AS total_neto_oc,
                lin.suma_lineas_neto,
                c.tipo_oc, c.codigo_tipo_oc, c.procedencia, c.es_trato_directo, c.es_compra_agil,
                c.codigo_licitacion, c.codigo_convenio_marco,
                c.codigo_organismo, trim(c.organismo) AS organismo, trim(c.sector) AS sector,
                trim(c.unidad_compra) AS unidad_compra, c.rut_unidad_compra, trim(c.region_comprador) AS region_comprador,
                coalesce(nullif(trim(c.rut_proveedor), ''), nullif(trim(c.codigo_proveedor), ''),
                         nullif(trim(c.nombre_proveedor), '')) AS id_proveedor,
                trim(c.nombre_proveedor) AS nombre_proveedor, trim(c.region_proveedor) AS region_proveedor,
                c.tamano_proveedor,
                lin.rubro_principal, lin.onu_principal
            FROM cab c
            JOIN lin USING (codigo)
            JOIN apariciones ap USING (codigo)
        )
        SELECT b.*,
            estado_norm NOT IN ({no_validos}) AS estado_valido,
            estado_norm LIKE '%cancela%' OR estado_norm LIKE '%eliminad%' AS es_cancelada,
            CASE WHEN b.tamano_proveedor IS NULL THEN NULL
                 ELSE norm(b.tamano_proveedor) IN ({emt}) END AS es_emt,
            ex.codigo IS NOT NULL AS excluida, ex.motivo AS motivo_exclusion,
            CASE
                WHEN monto_total_oc_clp_archivo IS NOT NULL THEN 'columna_pesos_archivo'
                WHEN moneda_norm IN ({pesos}) THEN 'moneda_pesos'
                WHEN moneda_norm IN ({dolares}) THEN 'dolar_mes_envio'
                WHEN om.valor IS NOT NULL THEN 'otra_moneda_tabla'
                ELSE 'sin_conversion'
            END AS metodo_clp,
            CASE
                WHEN monto_total_oc_clp_archivo IS NOT NULL THEN monto_total_oc_clp_archivo
                WHEN moneda_norm IN ({pesos}) THEN monto_total_oc
                WHEN moneda_norm IN ({dolares}) THEN monto_total_oc * d.valor_mes
                WHEN om.valor IS NOT NULL THEN monto_total_oc * om.valor
            END AS monto_clp_total
        FROM base b
        LEFT JOIN (SELECT codigo, string_agg(DISTINCT motivo, ' + ') AS motivo
                   FROM plata.excluidas GROUP BY codigo) ex ON ex.codigo = b.codigo
        LEFT JOIN plata.dolar d ON d.anio = year(b.fecha_envio) AND d.mes = month(b.fecha_envio)
        LEFT JOIN otras_monedas om ON om.moneda = b.moneda_norm
             AND om.anio = year(b.fecha_envio) AND om.mes = month(b.fecha_envio)
    """)
    # neto en pesos: misma proporción neto/total de la orden
    con.execute(f"""
        CREATE OR REPLACE TABLE plata.oc AS
        SELECT *,
            -- neto en pesos = total en pesos x (neto / total), con ambos en la moneda de la orden.
            -- Si la proporción no es razonable (fuera de 0 a 1) se deja el total y se cuenta en el cuadre.
            CASE WHEN monto_total_oc > 0 AND total_neto_oc / monto_total_oc BETWEEN 0 AND 1
                 THEN monto_clp_total * total_neto_oc / monto_total_oc
                 ELSE monto_clp_total END AS monto_clp_neto,
            monto_total_oc > 0 AND total_neto_oc IS NOT NULL
                 AND NOT (total_neto_oc / monto_total_oc BETWEEN 0 AND 1) AS neto_anomalo,
            {sql_procedimiento()} AS procedimiento
        FROM plata.oc
    """)
    n, dup = con.execute("SELECT count(*), count(*) - count(DISTINCT codigo) FROM plata.oc").fetchone()
    assert dup == 0, "plata.oc quedó con códigos repetidos"
    print(f"  plata.oc: {n:,} órdenes ({time.time() - t0:.0f} s)".replace(",", "."))


# ---------------------------------------------------------------------------
# Oro (regla principal)
# ---------------------------------------------------------------------------
def construir_oro(con):
    fcol = R.REGLA_PRINCIPAL["fecha"]
    for anio, n in con.execute(f"""SELECT year({fcol}), count(*) FROM plata.oc
            WHERE year({fcol}) > (SELECT max(anio) FROM plata.dolar) GROUP BY 1 ORDER BY 1""").fetchall():
        print(f"  AVISO: {n} órdenes de {anio} quedan fuera: aún no hay dólar {anio} en reglas.DOLAR_MENSUAL")
    base = sql_base(R.REGLA_PRINCIPAL)
    con.execute(f"CREATE OR REPLACE TEMP VIEW v AS {base}")
    mm = "round(sum(monto_usd) / 1e6, 1)"
    con.execute(f"""CREATE OR REPLACE TABLE oro.resumen_anual AS
        SELECT anio, count(*) AS ordenes, {mm} AS monto_usd_mm,
               round(sum(monto_clp) / 1e6, 0) AS monto_clp_mm,
               count(DISTINCT codigo_organismo) AS organismos, count(DISTINCT id_proveedor) AS proveedores_con_oc,
               round(100 * sum(monto_usd) FILTER (WHERE es_emt) / sum(monto_usd), 1) AS pct_monto_emt,
               CASE WHEN count(es_emt) > 0
                    THEN round(100 * count(*) FILTER (WHERE es_emt) / count(*), 1) END AS pct_ordenes_emt,
               count(DISTINCT mes) AS meses_con_datos
        FROM v GROUP BY anio ORDER BY anio""")
    con.execute(f"""CREATE OR REPLACE TABLE oro.mensual AS
        SELECT anio, mes, count(*) AS ordenes, {mm} AS monto_usd_mm
        FROM v GROUP BY anio, mes ORDER BY anio, mes""")
    for nombre, col in [("procedimiento", "procedimiento"), ("region", "region_comprador"),
                        ("sector", "sector"), ("rubro", "rubro_principal")]:
        con.execute(f"""CREATE OR REPLACE TABLE oro.{nombre} AS
            SELECT anio, coalesce({col}, 'Sin dato') AS {nombre}, count(*) AS ordenes, {mm} AS monto_usd_mm,
                   round(100 * sum(monto_usd) FILTER (WHERE es_emt) / sum(monto_usd), 1) AS pct_monto_emt
            FROM v GROUP BY ALL ORDER BY anio, monto_usd_mm DESC""")
    # compras dentro de la misma región del comprador
    con.execute(f"""CREATE OR REPLACE TABLE oro.region_local AS
        SELECT anio, {sql_region('region_comprador')} AS region_cod, {mm} AS monto_usd_mm,
               round(100 * sum(monto_usd) FILTER (WHERE {sql_region('region_proveedor')} = {sql_region('region_comprador')})
                     / sum(monto_usd), 1) AS pct_monto_proveedor_misma_region
        FROM v WHERE region_comprador IS NOT NULL GROUP BY ALL ORDER BY anio, monto_usd_mm DESC""")
    con.execute(f"""CREATE OR REPLACE TABLE oro.top_proveedores AS
        SELECT * FROM (
            SELECT anio, id_proveedor, any_value(nombre_proveedor) AS proveedor, count(*) AS ordenes,
                   {mm} AS monto_usd_mm,
                   row_number() OVER (PARTITION BY anio ORDER BY sum(monto_usd) DESC) AS ranking
            FROM v GROUP BY anio, id_proveedor)
        WHERE ranking <= 50 ORDER BY anio, ranking""")
    # cubo para la página: año x región x rubro x modalidad x tamaño (web/ESQUEMA_DATOS.md)
    region_case = sql_region("region_comprador")
    tipo_case = "CASE procedimiento " + " ".join(
        f"WHEN {texto_sql(k)} THEN {texto_sql(v)}" for k, v in R.PROCEDIMIENTO_A_TIPO_WEB.items()
    ) + " ELSE 'Otros' END"
    con.execute(f"""CREATE OR REPLACE TEMP VIEW vw AS
        SELECT *, {region_case} AS region_cod, {tipo_case} AS tipo_web,
               CASE WHEN es_emt THEN 'MiPyme' WHEN NOT es_emt THEN 'Grande' ELSE 'Sin dato' END AS tamano_web
        FROM v""")
    con.execute("""CREATE OR REPLACE TABLE oro.cubo AS
        SELECT anio, region_cod, coalesce(rubro_principal, 'Sin rubro') AS rubro, tipo_web AS tipo,
               tamano_web AS tamano, sum(monto_usd) / 1e6 AS monto_usd_mm, count(*) AS ordenes
        FROM vw GROUP BY ALL""")
    # Mismo período del año anterior: para comparar el año en curso (enero hasta la fecha de corte)
    # con el año anterior hasta el mismo día y mes, y no contra el año completo.
    fcol = R.REGLA_PRINCIPAL["fecha"]
    con.execute(f"""CREATE OR REPLACE TABLE oro.corte AS
        SELECT max(CAST({fcol} AS DATE)) AS fecha_corte FROM vw
        WHERE anio = (SELECT max(anio) FROM vw) AND CAST({fcol} AS DATE) <= current_date""")
    con.execute(f"""CREATE OR REPLACE TABLE oro.cubo_comparable AS
        SELECT anio, region_cod, coalesce(rubro_principal, 'Sin rubro') AS rubro, tipo_web AS tipo,
               tamano_web AS tamano, sum(monto_usd) / 1e6 AS monto_usd_mm, count(*) AS ordenes
        FROM vw, oro.corte c
        WHERE anio = year(c.fecha_corte) - 1
          AND strftime(CAST({fcol} AS DATE), '%m%d') <= strftime(c.fecha_corte, '%m%d')
        GROUP BY ALL""")
    # Top 10 proveedores por monto para la página: país, cada región y cada rubro (por año).
    # Se agrupa por RUT (sin sucursal ni dígito verificador). RUT bajo 50.000.000 o ilegible se trata como
    # persona natural: la página no muestra su nombre. El RUT nunca se exporta al JSON.
    con.execute("""CREATE OR REPLACE TEMP VIEW vp AS
        SELECT *, TRY_CAST(split_part(replace(trim(id_proveedor), '.', ''), '-', 1) AS BIGINT) AS rut_num,
               coalesce(rubro_principal, 'Sin rubro') AS rubro
        FROM vw""")
    con.execute("""CREATE OR REPLACE TEMP VIEW vp2 AS
        SELECT *, coalesce(CAST(rut_num AS VARCHAR), 'id:' || coalesce(id_proveedor, '?')) AS clave_prov FROM vp""")
    partes = []
    for corte, grupo in [("pais", "NULL::VARCHAR AS region_cod, NULL::VARCHAR AS rubro"),
                         ("region", "region_cod, NULL::VARCHAR AS rubro"),
                         ("rubro", "NULL::VARCHAR AS region_cod, rubro")]:
        claves = {"pais": "", "region": ", region_cod", "rubro": ", rubro"}[corte]
        partes.append(f"""
            SELECT * FROM (
                SELECT '{corte}' AS corte, anio, {grupo}, any_value(rut_num) AS rut_num,
                       mode(nombre_proveedor) AS proveedor, mode(tamano_web) AS tamano,
                       sum(monto_usd) / 1e6 AS monto_usd_mm, count(*) AS ordenes,
                       row_number() OVER (PARTITION BY anio{claves} ORDER BY sum(monto_usd) DESC) AS ranking
                FROM vp2 GROUP BY anio{claves}, clave_prov)
            WHERE ranking <= 10""")
    con.execute("CREATE OR REPLACE TABLE oro.top_proveedores_web AS " + " UNION ALL ".join(partes))
    con.execute("""CREATE OR REPLACE TABLE oro.mensual_region AS
        SELECT anio, mes, region_cod, tamano_web AS tamano, sum(monto_usd) / 1e6 AS monto_usd_mm, count(*) AS ordenes
        FROM vw GROUP BY ALL""")
    con.execute("""CREATE OR REPLACE TABLE oro.proveedores AS
        SELECT anio, count(DISTINCT id_proveedor) AS proveedores FROM vw GROUP BY anio ORDER BY anio""")
    sin_region = con.execute("SELECT sum(ordenes) FROM oro.cubo WHERE region_cod = ?",
                             [R.REGION_SIN_DATO[0]]).fetchone()[0]
    if sin_region:
        print(f"  AVISO: {sin_region:,} órdenes sin región reconocida (revisar reglas.REGIONES_WEB)".replace(",", "."))
    tablas = [r[0] for r in con.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'oro' ORDER BY 1").fetchall()]
    print(f"  oro: {', '.join(tablas)}")


# ---------------------------------------------------------------------------
# Histórico en parquet (para la actualización diaria)
# ---------------------------------------------------------------------------
def exportar_historico(con, carpeta, periodos=None):
    carpeta.mkdir(parents=True, exist_ok=True)
    if periodos is None:
        periodos = [r[0] for r in con.execute("SELECT DISTINCT periodo_archivo FROM plata.oc ORDER BY 1").fetchall()]
    for p in periodos:
        ruta = str(carpeta / f"{p}.parquet").replace("\\", "/")
        con.execute(f"""COPY (SELECT * EXCLUDE (excluida, motivo_exclusion) FROM plata.oc
                              WHERE periodo_archivo = {texto_sql(p)} ORDER BY codigo)
                        TO '{ruta}' (FORMAT parquet, COMPRESSION zstd)""")
        print(f"  {p}.parquet: {(carpeta / f'{p}.parquet').stat().st_size / 1e6:.1f} MB")


def sumar_historico(con, carpeta, cargados):
    """Agrega a plata.oc los meses guardados en parquet que no se cargaron hoy, con las exclusiones al día."""
    archivos = sorted(a for a in carpeta.glob("*.parquet") if a.stem not in cargados)
    if not archivos:
        print("  AVISO: no hay meses en el histórico")
        return
    lista = ", ".join(texto_sql(str(a).replace("\\", "/")) for a in archivos)
    con.execute(f"""
        INSERT INTO plata.oc BY NAME
        SELECT h.*, ex.codigo IS NOT NULL AS excluida, ex.motivo AS motivo_exclusion
        FROM read_parquet([{lista}], union_by_name = true) h
        LEFT JOIN (SELECT codigo, string_agg(DISTINCT motivo, ' + ') AS motivo
                   FROM plata.excluidas GROUP BY codigo) ex ON ex.codigo = h.codigo
    """)
    n, dup = con.execute("SELECT count(*), count(*) - count(DISTINCT codigo) FROM plata.oc").fetchone()
    if dup:
        # una orden puede quedar en dos meses si cambió de mes de envío: manda el mes cargado hoy
        con.execute(f"""DELETE FROM plata.oc o WHERE periodo_archivo NOT IN ({', '.join(texto_sql(c) for c in cargados)})
                        AND codigo IN (SELECT codigo FROM plata.oc WHERE periodo_archivo IN
                                       ({', '.join(texto_sql(c) for c in cargados)}))""")
        print(f"  {dup} órdenes repetidas entre histórico y meses de hoy: se dejó la versión de hoy")
    print(f"  histórico: {len(archivos)} meses; plata.oc ahora tiene "
          f"{con.execute('SELECT count(*) FROM plata.oc').fetchone()[0]:,} órdenes".replace(",", "."))


def main(args):
    if not args:
        print(__doc__)
        return
    con = duckdb.connect(str(BASE_DUCKDB))
    macros(con)
    crear_esquemas(con)
    if args[0] == "historico":
        from pathlib import Path
        print("Exportando histórico")
        exportar_historico(con, Path(args[1]))
        con.close()
        return
    if args[0] == "diario":
        from pathlib import Path
        carpeta, periodos = Path(args[1]), args[2:]
        disponibles = periodos_disponibles()
        faltan = [p for p in periodos if p not in disponibles]
        if faltan:
            sys.exit(f"Faltan los CSV de {', '.join(faltan)}: corre 01_descargar.py antes")
        con.execute("DELETE FROM bronce.oc_lineas")
        con.execute("DELETE FROM bronce.mapeo")
        print("Bronce")
        for p in periodos:
            cargar_periodo(con, p)
        print("Plata")
        construir_plata(con)
        sumar_historico(con, carpeta, periodos)
        print("Oro")
        construir_oro(con)
        print("Histórico de los meses de hoy")
        exportar_historico(con, carpeta, periodos)
        con.close()
        print(f"Listo: {BASE_DUCKDB}")
        return
    if args[0] != "rehacer":
        periodos = elegir_periodos(args[0])
        if not periodos:
            sys.exit(f"No encontré meses descargados para '{args[0]}' en {DATOS_CRUDOS / 'oc'}")
        print("Bronce")
        for p in periodos:
            cargar_periodo(con, p)
    print("Plata")
    construir_plata(con)
    print("Oro")
    construir_oro(con)
    con.close()
    print(f"Listo: {BASE_DUCKDB}")


if __name__ == "__main__":
    main(sys.argv[1:])
