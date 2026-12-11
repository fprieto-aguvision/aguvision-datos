"""Top 10 de productos por rubro de primer nivel (órdenes de compra de un año).

Uso (GitHub Actions o PC):
    python scripts/08_top_items.py HISTORICO_DIR [ANIO]

Reglas: las mismas del modelo. Se parte de las órdenes del histórico (parquet de plata.oc) con la
regla principal: fecha de envío en el año, estado válido y fuera de las listas de excluidas.
De cada orden se toman las líneas del archivo mensual que la dejó en plata (periodo_archivo).
El monto de cada línea es el total de la orden en pesos repartido según totalLineaNeto, así la suma
de las líneas calza con el monto publicado. Se convierte a US$ con el dólar promedio anual.
Producto = codigoProductoONU con su nombre genérico (NombreroductoGenerico).
Se baja un mes a la vez y se borra, para no llenar el disco.
"""
import shutil
import sys
from pathlib import Path

import duckdb

import reglas as R
from comun import macros, normalizar
from config import DATOS_CRUDOS, DATOS_UTF8, DOCS, a_utf8
import importlib

descarga = importlib.import_module("01_descargar")
modelo = importlib.import_module("03_modelo")

COLS = {"codigo": ["Codigo"], "onu": ["codigoProductoONU"], "producto": ["NombreroductoGenerico", "NombreProductoGenerico"],
        "rubro": ["RubroN1"], "linea": ["totalLineaNeto"], "cantidad": ["cantidad"]}


def main(args):
    if not args:
        print(__doc__)
        return
    hist = Path(args[0])
    anio = int(args[1]) if len(args) > 1 else 2025
    con = duckdb.connect(":memory:")
    macros(con)
    modelo.crear_esquemas(con)
    descarga.excluidas()
    modelo.cargar_excluidas(con)
    archivos = sorted(str(a).replace("\\", "/") for a in hist.glob("*.parquet"))
    lista = ", ".join(f"'{a}'" for a in archivos)
    f = R.REGLA_PRINCIPAL
    con.execute(f"""
        CREATE TABLE ord AS
        SELECT h.codigo, h.periodo_archivo, h.monto_clp_total, h.suma_lineas_neto
        FROM read_parquet([{lista}], union_by_name=true) h
        LEFT JOIN (SELECT DISTINCT codigo FROM plata.excluidas) ex ON ex.codigo = h.codigo
        WHERE ex.codigo IS NULL AND h.estado_valido AND year(h.{f['fecha']}) = {anio}
    """)
    n, tot = con.execute("SELECT count(*), sum(monto_clp_total) FROM ord").fetchone()
    dolar = sum(R.DOLAR_MENSUAL[anio]) / 12
    print(f"Órdenes {anio}: {n:,} | total US$ {tot / dolar / 1e6:,.0f} M (dólar {dolar:.2f})")
    periodos = [r[0] for r in con.execute("SELECT DISTINCT periodo_archivo FROM ord ORDER BY 1").fetchall()]
    con.execute("CREATE TABLE lin (codigo VARCHAR, rubro VARCHAR, onu VARCHAR, producto VARCHAR, linea DOUBLE, clp DOUBLE)")
    for p in periodos:
        a, m = p.split("-")
        print(f"== {p}", flush=True)
        descarga.mes_oc(int(a), int(m))
        origen = DATOS_CRUDOS / "oc" / p
        for csv in origen.rglob("*.csv"):
            a_utf8(csv, DATOS_UTF8 / p / csv.relative_to(origen))
        patron = str(DATOS_UTF8 / p).replace("\\", "/") + "/**/*.csv"
        con.execute(f"""CREATE OR REPLACE TEMP TABLE crudo AS SELECT * FROM read_csv('{patron}', all_varchar=true,
                        encoding='utf-8', delim=';', quote='"', escape='"', header=true, union_by_name=true)""")
        reales = {normalizar(r[0]): r[0] for r in con.execute("DESCRIBE crudo").fetchall()}
        sel = {}
        for k, cands in COLS.items():
            sel[k] = next((reales[normalizar(c)] for c in cands if normalizar(c) in reales), None)
        faltan = [k for k, v in sel.items() if v is None and k != "cantidad"]
        if faltan:
            sys.exit(f"Faltan columnas {faltan}. Columnas: {list(reales.values())}")
        q = lambda c: f'nullif(nullif(trim("{sel[c]}"), \'\'), \'NA\')'
        con.execute(f"""
            INSERT INTO lin
            SELECT o.codigo, {q('rubro')}, {q('onu')}, {q('producto')}, num({q('linea')}),
                   CASE WHEN o.suma_lineas_neto > 0 THEN o.monto_clp_total * num({q('linea')}) / o.suma_lineas_neto END
            FROM crudo c JOIN (SELECT * FROM ord WHERE periodo_archivo = '{p}') o ON trim(c."{sel['codigo']}") = o.codigo
        """)
        con.execute("DROP TABLE crudo")
        shutil.rmtree(origen, ignore_errors=True)
        shutil.rmtree(DATOS_UTF8 / p, ignore_errors=True)
        (DATOS_CRUDOS / "oc" / "zip" / f"{p}.zip").unlink(missing_ok=True)
    # cuadre
    asignado, sin = con.execute("SELECT sum(clp), count(DISTINCT codigo) FROM lin").fetchone()
    print(f"Líneas cargadas; órdenes con líneas: {sin:,}; monto repartido US$ {asignado / dolar / 1e6:,.0f} M "
          f"de {tot / dolar / 1e6:,.0f} M ({asignado / tot:.2%})")
    con.execute(f"""
        CREATE TABLE res AS
        SELECT coalesce(rubro, '(sin rubro)') AS rubro, onu,
               mode(producto) AS producto, sum(clp) / {dolar} / 1e6 AS usd_mm, count(DISTINCT codigo) AS ordenes
        FROM lin GROUP BY ALL
    """)
    con.execute("""CREATE TABLE rub AS SELECT rubro, sum(usd_mm) AS usd_mm FROM res GROUP BY 1""")
    con.execute("""CREATE TABLE top AS
        SELECT r.rubro, dense_rank() OVER (ORDER BY b.usd_mm DESC, r.rubro) AS rr, b.usd_mm AS rubro_usd_mm,
               row_number() OVER (PARTITION BY r.rubro ORDER BY r.usd_mm DESC) AS pos,
               r.onu, r.producto, r.usd_mm, r.ordenes
        FROM res r JOIN rub b USING (rubro) QUALIFY pos <= 10""")
    DOCS.mkdir(exist_ok=True)
    csv = DOCS / f"top10_items_por_rubro_{anio}.csv"
    con.execute(f"COPY (SELECT * FROM top ORDER BY rr, pos) TO '{str(csv).replace(chr(92), '/')}' (HEADER, DELIMITER ';')")
    filas = con.execute("SELECT * FROM top ORDER BY rr, pos").fetchall()
    out = [f"# Top 10 de productos por rubro, órdenes de compra {anio}\n",
           f"Monto en US$ millones (dólar promedio {dolar:.2f}), con las reglas del modelo. "
           f"Líneas asignadas: {asignado / tot:.2%} del monto publicado (US$ {tot / dolar / 1e6:,.0f} M).\n"]
    rub_act = None
    for rubro, rr, rtot, pos, onu, prod, usd, oc in filas:
        if rubro != rub_act:
            rub_act = rubro
            out.append(f"\n## {rr}. {rubro} (US$ {rtot:,.0f} M)\n")
        out.append(f"{pos}. {prod} (ONU {onu}): US$ {usd:,.1f} M, {oc:,} OC")
    (DOCS / f"top10_items_por_rubro_{anio}.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out[:80]))


if __name__ == "__main__":
    main(sys.argv[1:])
