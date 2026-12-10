"""Carga inicial del histórico, pensada para GitHub Actions (disco limitado).

Uso:
    python scripts/07_historico_completo.py CARPETA_HISTORICO 2025 2026

Para cada mes: lo baja, lo carga en bronce y borra los CSV antes de seguir con el siguiente,
así nunca hay más de un mes descomprimido en disco. Al final arma plata y oro una sola vez y
guarda un parquet por mes en CARPETA_HISTORICO (lo que después usa 03_modelo.py diario).
"""
import importlib
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import duckdb

from comun import macros
from config import BASE_DUCKDB, DATOS_CRUDOS, DATOS_UTF8

modelo = importlib.import_module("03_modelo")
AQUI = Path(__file__).resolve().parent


def main(args):
    if len(args) < 2:
        print(__doc__)
        return
    carpeta = Path(args[0])
    anios = [int(a) for a in args[1:]]
    hoy = date.today()
    periodos = [(a, m) for a in anios for m in range(1, 13) if (a, m) <= (hoy.year, hoy.month)]

    subprocess.run([sys.executable, str(AQUI / "01_descargar.py"), "excluidas"], check=True)
    con = duckdb.connect(str(BASE_DUCKDB))
    macros(con)
    modelo.crear_esquemas(con)
    print("Bronce")
    for a, m in periodos:
        p = f"{a}-{m}"
        subprocess.run([sys.executable, str(AQUI / "01_descargar.py"), str(a), str(m)], check=True)
        if p not in modelo.periodos_disponibles():
            print(f"  {p}: no publicado, se omite")
            continue
        modelo.cargar_periodo(con, p)
        # liberar disco: CSV original, copia UTF-8 y zip de este mes
        shutil.rmtree(DATOS_CRUDOS / "oc" / p, ignore_errors=True)
        shutil.rmtree(DATOS_UTF8 / p, ignore_errors=True)
        (DATOS_CRUDOS / "oc" / "zip" / f"{p}.zip").unlink(missing_ok=True)
    print("Plata")
    modelo.construir_plata(con)
    print("Oro")
    modelo.construir_oro(con)
    print("Histórico")
    modelo.exportar_historico(con, carpeta)
    con.close()


if __name__ == "__main__":
    main(sys.argv[1:])
