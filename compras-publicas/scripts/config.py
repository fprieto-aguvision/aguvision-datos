"""Configuración común del proyecto "¿Cómo compra el Estado?"."""
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
# Los datos pesan decenas de GB y no van en Google Drive: viven en C:\Datos Bi\compras-publicas.
# Se puede cambiar con la variable de entorno DATOS_BI. Fuera de Windows (pruebas, servidor) se usa ./datos.
if os.environ.get("DATOS_BI"):
    DATOS = Path(os.environ["DATOS_BI"]) / "compras-publicas"
elif sys.platform.startswith("win"):
    DATOS = Path(r"C:\Datos Bi") / "compras-publicas"
else:
    DATOS = RAIZ / "datos"
DATOS_CRUDOS = DATOS / "bronce"      # zips y csv tal como vienen de ChileCompra
DATOS_PLATA = DATOS / "plata"        # base DuckDB limpia
DATOS_ORO = DATOS / "oro"            # agregados listos para la web
DATOS_EXTERNOS = DATOS / "externos"  # otras fuentes (por ejemplo, nóminas del SII)
DOCS = RAIZ / "docs"
BASE_DUCKDB = DATOS_PLATA / "compras.duckdb"

# Descarga masiva de ChileCompra (datos abiertos, actualización diaria)
URL_OC = "https://transparenciachc.blob.core.windows.net/oc-da/{anio}-{mes}.zip"
URL_LIC = "https://transparenciachc.blob.core.windows.net/lic-da/{anio}-{mes}.zip"
# Órdenes que ChileCompra excluye de sus cifras oficiales
URL_EXCLUIDAS = {
    "oc_incoherencia_moneda.csv": "https://transparenciachc.blob.core.windows.net/oc-da/hist_moneda_H_vs_I.csv",
    "oc_incoherencia_monto.csv": "https://transparenciachc.blob.core.windows.net/oc-da/hist_OC_erroneas.csv",
}

# Alcance de la versión 1
ANIOS = [2022, 2023, 2024, 2025, 2026]

DATOS_UTF8 = DATOS_CRUDOS / "oc_utf8"           # copia de los csv en UTF-8 (derivada, se puede borrar)


def a_utf8(origen, destino):
    """Transcodifica un CSV de ChileCompra (Windows-1252) a UTF-8.

    Los bytes sin carácter asignado en cp1252 se reemplazan por U+FFFD.
    Devuelve la cantidad de reemplazos. No toca el original.
    """
    if destino.exists() and destino.stat().st_size > 0 and destino.stat().st_mtime >= origen.stat().st_mtime:
        return None  # ya convertido
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(".parcial")
    reemplazos = 0
    with open(origen, "rb") as fi, open(tmp, "w", encoding="utf-8", newline="") as fo:
        while trozo := fi.read(1 << 24):
            texto = trozo.decode("cp1252", errors="replace")
            reemplazos += texto.count("�")
            fo.write(texto)
    tmp.replace(destino)
    return reemplazos


for carpeta in (DATOS_CRUDOS, DATOS_PLATA, DATOS_ORO, DOCS):
    carpeta.mkdir(parents=True, exist_ok=True)
