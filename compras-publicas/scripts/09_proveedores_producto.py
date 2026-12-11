"""A quién se compra un producto (código ONU): top 10 proveedores y organismos compradores.

Uso: python scripts/09_proveedores_producto.py HISTORICO_DIR ANIO CODIGO_ONU
Personas naturales (RUT menor a 50.000.000 o ilegible) salen sin nombre, igual que en la página.
Misma metodología que 08_top_items.py:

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

COLS = {"rut": ["RutSucursal", "RutProveedor"], "prov": ["NombreProveedor", "Sucursal"], "org": ["OrganismoPublico", "NombreOrganismo"],
        "codigo": ["Codigo"], "onu": ["codigoProductoONU"], "producto": ["NombreroductoGenerico", "NombreProductoGenerico"],
        "rubro": ["RubroN1"], "linea": ["totalLineaNeto"], "cantidad": ["cantidad"]}


def main(args):
    if not args:
        print(__doc__)
        return
    hist = Path(args[0])
    anio = int(args[1])
    onu_f = args[2]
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
    con.execute("CREATE TABLE lin (codigo VARCHAR, rut VARCHAR, prov VARCHAR, org VARCHAR, rubro VARCHAR, onu VARCHAR, producto VARCHAR, linea DOUBLE, clp DOUBLE)")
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
            SELECT o.codigo, {q('rut')}, {q('prov')}, {q('org')}, {q('rubro')}, {q('onu')}, {q('producto')}, num({q('linea')}),
                   CASE WHEN o.suma_lineas_neto > 0 THEN o.monto_clp_total * num({q('linea')}) / o.suma_lineas_neto END
            FROM crudo c JOIN (SELECT * FROM ord WHERE periodo_archivo = '{p}') o ON trim(c."{sel['codigo']}") = o.codigo WHERE {q('onu')} = '{onu_f}'
        """)
        con.execute("DROP TABLE crudo")
        shutil.rmtree(origen, ignore_errors=True)
        shutil.rmtree(DATOS_UTF8 / p, ignore_errors=True)
        (DATOS_CRUDOS / "oc" / "zip" / f"{p}.zip").unlink(missing_ok=True)
    # cuadre
    asignado, sin = con.execute("SELECT sum(clp), count(DISTINCT codigo) FROM lin").fetchone()
    print(f"Líneas cargadas; órdenes con líneas: {sin:,}; monto repartido US$ {asignado / dolar / 1e6:,.0f} M "
          f"de {tot / dolar / 1e6:,.0f} M ({asignado / tot:.2%})")
    tot_p = con.execute("SELECT sum(clp) / %f / 1e6, count(DISTINCT codigo), max(producto) FROM lin" % dolar).fetchone()
    salida = [f"Producto ONU {onu_f}: {tot_p[2]} | US$ {tot_p[0]:,.2f} M | {tot_p[1]:,} OC", ""]
    for titulo, expr in [("PROVEEDORES", "CASE WHEN try_cast(regexp_replace(split_part(rut, '-', 1), '[^0-9]', '', 'g') AS BIGINT) >= 50000000 THEN rut || ' | ' || any_value(prov) ELSE 'Persona natural' END"),
                         ("ORGANISMOS", "any_value(org)")]:
        clave = "coalesce(rut, prov)" if titulo == "PROVEEDORES" else "org"
        filas = con.execute(f"""
            SELECT {clave} AS k, any_value(rut) AS rut, any_value(prov) AS prov, any_value(org) AS org,
                   sum(clp) / {dolar} / 1e6 AS usd, count(DISTINCT codigo) AS oc
            FROM lin GROUP BY 1 ORDER BY usd DESC LIMIT 12""").fetchall()
        salida.append(titulo)
        for k, rut, prov, org, usd, oc in filas:
            if titulo == "PROVEEDORES":
                try:
                    num = int("".join(ch for ch in rut.split("-")[0] if ch.isdigit()))
                except Exception:
                    num = 0
                etiqueta = f"{rut} | {prov}" if num >= 50_000_000 else "Persona natural (RUT bajo 50 M, sin nombre)"
            else:
                etiqueta = org
            salida.append(f"{etiqueta}: US$ {usd:,.3f} M, {oc:,} OC ({usd / tot_p[0]:.1%})")
        salida.append("")
    DOCS.mkdir(exist_ok=True)
    (DOCS / f"proveedores_ONU{onu_f}_{anio}.txt").write_text("\n".join(salida), encoding="utf-8")
    print("\n".join(salida))


if __name__ == "__main__":
    main(sys.argv[1:])
