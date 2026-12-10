"""Perfila los CSV descargados: columnas, tipos, ejemplos y conteos.

Uso:
    python scripts/02_perfil.py 2025-1

Escribe docs/perfil_AAAA-M.md para revisar la estructura real antes de modelar.
"""
import sys

import duckdb

from config import DATOS_CRUDOS, DATOS_UTF8, DOCS, a_utf8


def leer(con, patron):
    # ChileCompra publica en Windows-1252, separado por ';', con saltos de línea dentro de comillas.
    con.execute(f"""
        CREATE OR REPLACE TABLE muestra AS
        SELECT * FROM read_csv('{patron}', all_varchar=true, encoding='utf-8',
                               delim=';', quote='"', escape='"', header=true,
                               ignore_errors=false, union_by_name=true, filename=true)
    """)


def main(periodo):
    carpeta = DATOS_CRUDOS / "oc" / periodo
    archivos = sorted(p for p in carpeta.rglob("*") if p.is_file())
    if not archivos:
        sys.exit(f"No hay archivos en {carpeta}. Corre primero 01_descargar.py")
    reemplazos = 0
    for csv in (a for a in archivos if a.suffix.lower() == ".csv"):
        destino = DATOS_UTF8 / periodo / csv.relative_to(carpeta)
        print(f"Convirtiendo {csv.name} a UTF-8...")
        r = a_utf8(csv, destino)
        reemplazos += r or 0
    patron = str(DATOS_UTF8 / periodo).replace("\\", "/") + "/**/*.csv"
    con = duckdb.connect()
    leer(con, patron)
    enc = f"Windows-1252 convertido a UTF-8 ({reemplazos} bytes sin carácter reemplazados por �)"

    filas = con.execute("SELECT count(*) FROM muestra").fetchone()[0]
    cols = con.execute("DESCRIBE muestra").fetchall()
    lineas = [f"# Perfil órdenes de compra {periodo}", "",
              f"- Archivos: {', '.join(a.name for a in archivos)}",
              f"- Codificación: {enc}", f"- Filas: {filas:,}".replace(",", "."), "",
              "| Columna | Distintos | Nulos o vacíos | Ejemplos |", "|---|---|---|---|"]
    for nombre, *_ in cols:
        c = f'"{nombre}"'
        dist, nulos = con.execute(
            f"SELECT count(DISTINCT {c}), count(*) FILTER (WHERE {c} IS NULL OR trim({c}) = '') FROM muestra"
        ).fetchone()
        ej = con.execute(f"SELECT DISTINCT {c} FROM muestra WHERE {c} IS NOT NULL LIMIT 3").fetchall()
        ejemplos = " · ".join(str(e[0])[:40].replace("|", "/") for e in ej)
        lineas.append(f"| {nombre} | {dist} | {nulos} | {ejemplos} |")

    salida = DOCS / f"perfil_{periodo}.md"
    salida.write_text("\n".join(lineas), encoding="utf-8")
    print(f"Perfil escrito en {salida} ({len(cols)} columnas, {filas} filas)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
    else:
        main(sys.argv[1])
