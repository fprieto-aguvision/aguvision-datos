"""Descarga los archivos mensuales de órdenes de compra de ChileCompra.

Uso:
    python scripts/01_descargar.py 2025 1          # un mes
    python scripts/01_descargar.py 2025            # todo el año
    python scripts/01_descargar.py todo            # todos los años de config.ANIOS
    python scripts/01_descargar.py excluidas       # listas de OC excluidas por ChileCompra

No vuelve a descargar un archivo que ya existe. Descomprime cada zip en datos/bronce/oc/AAAA-M/.
"""
import sys
import zipfile
from datetime import date

import requests

from config import DATOS_CRUDOS, URL_OC, URL_EXCLUIDAS, ANIOS


def bajar(url, destino):
    if destino.exists() and destino.stat().st_size > 0:
        print(f"  ya existe: {destino.name}")
        return True
    print(f"  bajando {url}")
    with requests.get(url, stream=True, timeout=120) as r:
        if r.status_code == 404:
            print("  no publicado (404)")
            return False
        r.raise_for_status()
        tmp = destino.with_suffix(destino.suffix + ".parcial")
        with open(tmp, "wb") as f:
            for trozo in r.iter_content(chunk_size=1 << 20):
                f.write(trozo)
        tmp.rename(destino)
    print(f"  listo: {destino.name} ({destino.stat().st_size / 1e6:.1f} MB)")
    return True


def mes_oc(anio, mes):
    carpeta_zip = DATOS_CRUDOS / "oc" / "zip"
    carpeta_zip.mkdir(parents=True, exist_ok=True)
    zip_path = carpeta_zip / f"{anio}-{mes}.zip"
    if not bajar(URL_OC.format(anio=anio, mes=mes), zip_path):
        return
    destino = DATOS_CRUDOS / "oc" / f"{anio}-{mes}"
    if destino.exists() and any(destino.iterdir()):
        return
    destino.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(destino)
    print(f"  descomprimido en {destino}")


def excluidas():
    carpeta = DATOS_CRUDOS / "excluidas"
    carpeta.mkdir(parents=True, exist_ok=True)
    for nombre, url in URL_EXCLUIDAS.items():
        destino = carpeta / nombre
        if destino.exists():
            destino.unlink()  # se actualizan siempre
        bajar(url, destino)


def main(args):
    hoy = date.today()
    if not args:
        print(__doc__)
        return
    if args[0] == "excluidas":
        excluidas()
        return
    if args[0] == "todo":
        periodos = [(a, m) for a in ANIOS for m in range(1, 13)]
    elif len(args) == 1:
        periodos = [(int(args[0]), m) for m in range(1, 13)]
    else:
        periodos = [(int(args[0]), int(args[1]))]
    for anio, mes in periodos:
        if (anio, mes) > (hoy.year, hoy.month):
            continue
        print(f"{anio}-{mes:02d}")
        mes_oc(anio, mes)


if __name__ == "__main__":
    main(sys.argv[1:])
