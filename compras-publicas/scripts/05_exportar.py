"""Exporta la capa oro al JSON que lee la página (esquema en web/ESQUEMA_DATOS.md).

Uso:
    python scripts/05_exportar.py             # solo si docs/cuadre_2025.json dice OK
    python scripts/05_exportar.py --borrador  # exporta igual, marcado como no publicable

Escribe:
    web/datos/compras.json   lo que lee la página (reemplaza el archivo de ejemplo)
    datos/oro/csv/*.csv      una tabla de oro por archivo, para revisar o descargar
"""
import json
import sys
from datetime import date

import duckdb

import reglas as R
from config import BASE_DUCKDB, DATOS_ORO, DOCS, RAIZ

ANIO_CUADRE = 2025
SALIDA_WEB = RAIZ / "web" / "datos" / "compras.json"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]


def revisar_cuadre(borrador):
    ruta = DOCS / f"cuadre_{ANIO_CUADRE}.json"
    cuadre = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None
    motivo = None
    if cuadre is None:
        motivo = "no se ha corrido 04_verificar.py"
    elif not cuadre["resultado"].startswith("OK"):
        motivo = f"el cuadre dice {cuadre['resultado']}"
    elif cuadre.get("regla_principal") != R.REGLA_PRINCIPAL:
        motivo = "la regla principal cambió después del último cuadre (vuelve a correr 04_verificar.py)"
    if motivo and not borrador:
        sys.exit(f"No exporto: {motivo}. Corrige el modelo o usa --borrador para seguir diseñando la página.")
    if motivo:
        print(f"AVISO: {motivo}. Exporto como BORRADOR: la página mostrará la franja de prototipo.")
    return cuadre, motivo is not None


def main(args):
    cuadre, es_borrador = revisar_cuadre("--borrador" in args)
    con = duckdb.connect(str(BASE_DUCKDB), read_only=True)
    if not con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='oro' AND table_name='cubo'").fetchone()[0]:
        sys.exit("No existe oro.cubo. Corre primero 03_modelo.py")

    # CSV de todas las tablas de oro
    (DATOS_ORO / "csv").mkdir(parents=True, exist_ok=True)
    for (t,) in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='oro'").fetchall():
        ruta = str(DATOS_ORO / "csv" / f"{t}.csv").replace("\\", "/")
        con.execute(f"COPY oro.{t} TO '{ruta}' (HEADER, DELIMITER ';')")

    # Diccionarios
    anios = [r[0] for r in con.execute("SELECT DISTINCT anio FROM oro.cubo ORDER BY 1").fetchall()]
    regiones = [(c, n) for c, n, _ in R.REGIONES_WEB]
    if con.execute("SELECT count(*) FROM oro.cubo WHERE region_cod = ?", [R.REGION_SIN_DATO[0]]).fetchone()[0]:
        regiones.append(R.REGION_SIN_DATO)
    top = [r[0] for r in con.execute(f"""SELECT rubro FROM oro.cubo WHERE rubro <> 'Sin rubro'
        GROUP BY rubro ORDER BY sum(monto_usd_mm) DESC LIMIT {R.RUBROS_WEB_MAX}""").fetchall()]
    rubros = top + ["Otros rubros"]
    # Decisión de Felipe (10-dic-2026): los proveedores sin tamaño en la nómina del SII (sobre todo
    # personas naturales) se muestran como tercera categoría "Sin clasificar" y cuentan en el total.
    tamanos = ["MiPyme", "Grande"]
    if con.execute("SELECT count(*) FROM oro.cubo WHERE tamano = 'Sin dato'").fetchone()[0]:
        tamanos.append("Sin clasificar")
    i_anio = {a: i for i, a in enumerate(anios)}
    i_reg = {c: i for i, (c, _) in enumerate(regiones)}
    i_rub = {r: i for i, r in enumerate(rubros)}
    i_tipo = {t: i for i, t in enumerate(R.TIPOS_WEB)}
    i_tam = {t: i for i, t in enumerate(tamanos)}
    i_tam["Sin dato"] = i_tam.get("Sin clasificar")   # oro usa 'Sin dato'

    # Cubo y serie mensual
    acum = {}
    for anio, reg, rub, tipo, tam, monto, ords in con.execute("SELECT * FROM oro.cubo").fetchall():
        k = (i_anio[anio], i_reg[reg], i_rub.get(rub, i_rub["Otros rubros"]), i_tipo[tipo], i_tam[tam])
        m0, o0 = acum.get(k, (0.0, 0))
        acum[k] = (m0 + (monto or 0), o0 + ords)
    cubo = [[*k, round(m, 3), o] for k, (m, o) in sorted(acum.items())]
    mensual = [[i_anio[a], mes, i_reg[r], i_tam[t], round(m or 0, 3), o] for a, mes, r, t, m, o in con.execute(
        "SELECT * FROM oro.mensual_region ORDER BY anio, mes, region_cod, tamano").fetchall()]
    proveedores = {str(a): n for a, n in con.execute("SELECT * FROM oro.proveedores").fetchall()}

    # Periodo cubierto
    ultimo_anio, ultimo_mes = con.execute(
        "SELECT anio, max(mes) FROM oro.mensual_region GROUP BY anio ORDER BY anio DESC LIMIT 1").fetchone()
    primer_anio, primer_mes = con.execute(
        "SELECT anio, min(mes) FROM oro.mensual_region GROUP BY anio ORDER BY anio LIMIT 1").fetchone()
    periodo = f"{MESES[primer_mes - 1].capitalize()} {primer_anio} a {MESES[ultimo_mes - 1]} {ultimo_anio}"

    # Cuadre que muestra la página
    def calc(indicador):
        filas = [f for f in cubo if anios[f[0]] == ANIO_CUADRE]
        if not filas:
            return None
        monto = sum(f[5] for f in filas)
        if indicador == "monto":
            return round(monto, 1)
        if indicador == "ordenes":
            return sum(f[6] for f in filas)
        if indicador == "mipyme":
            return round(100 * sum(f[5] for f in filas if f[4] == i_tam["MiPyme"]) / monto, 1)
        if indicador == "trato":
            return round(100 * sum(f[5] for f in filas if f[3] == i_tipo["Trato directo"]) / monto, 1)

    of = R.OFICIAL[ANIO_CUADRE]
    lista_cuadre = [
        {"anio": ANIO_CUADRE, "indicador": "Monto transado (US$ millones)",
         "oficial": of["monto_usd_millones"], "calculado": calc("monto")},
        {"anio": ANIO_CUADRE, "indicador": "Órdenes de compra", "oficial": of["ordenes"], "calculado": calc("ordenes")},
        {"anio": ANIO_CUADRE, "indicador": "Participación mipyme en el monto (%)",
         "oficial": of["emt"]["pct_monto"], "calculado": calc("mipyme")},
        {"anio": ANIO_CUADRE, "indicador": "Trato directo en el monto (%)",
         "oficial": of["trato_directo_pct_monto"],
         "calculado": calc("trato")},
    ]
    conc = (cuadre or {}).get("conciliacion")
    if conc and conc.get("ok"):
        lista_cuadre.insert(1, {
            "anio": ANIO_CUADRE,
            "indicador": "Monto + órdenes que ChileCompra marcó como erróneas (US$ millones)",
            "oficial": of["monto_usd_millones"], "calculado": conc["monto_conciliado_usd_mm"],
            "nota": "Publicamos sin las órdenes que ChileCompra marca como erróneas. Su balance anual sí cuenta "
                    "la mayoría; al sumarlas (salvo las extremas) la cifra calza con la oficial."})

    en_curso = ultimo_mes < 12 or ultimo_anio >= date.today().year
    # último día con órdenes del año en curso (sin fechas futuras que a veces trae el archivo)
    fecha_corte = None
    if en_curso:
        fcol = R.REGLA_PRINCIPAL["fecha"]
        fc = con.execute(f"""SELECT max(CAST({fcol} AS DATE)) FROM plata.oc
                             WHERE year({fcol}) = ? AND CAST({fcol} AS DATE) <= current_date""", [ultimo_anio]).fetchone()[0]
        fecha_corte = fc.isoformat() if fc else None
    con.close()
    datos = {
        "meta": {
            "es_ejemplo": es_borrador,   # con borrador la página muestra la franja de prototipo
            "borrador": es_borrador,
            "titulo": "¿Cómo compra el Estado?",
            "actualizado": date.today().isoformat(),
            "periodo": periodo,
            # en curso: le faltan meses o es el año calendario actual (en diciembre el mes 12 aún no cierra)
            "anio_en_curso": ultimo_anio if en_curso else None,
            "meses_anio_en_curso": ultimo_mes if en_curso else None,
            "fecha_corte": fecha_corte,
            "moneda": "US$ millones",
            "fuente": "Datos Abiertos de ChileCompra (órdenes de compra), sin las órdenes que ChileCompra excluye "
                      "de sus cifras oficiales. Dólar observado promedio anual (SII).",
            "regla": R.REGLA_PRINCIPAL,
            "resultado_cuadre": cuadre["resultado"] if cuadre else None,
        },
        "dim": {
            "anio": anios,
            "region": [{"cod": c, "nombre": n} for c, n in regiones],
            "rubro": rubros,
            "tipo": R.TIPOS_WEB,
            "tamano": tamanos,
        },
        "cubo_campos": ["anio", "region", "rubro", "tipo", "tamano", "monto", "ordenes"],
        "cubo": cubo,
        "mensual_campos": ["anio", "mes", "region", "tamano", "monto", "ordenes"],
        "mensual": mensual,
        "proveedores": proveedores,
        "cuadre": lista_cuadre,
    }
    SALIDA_WEB.parent.mkdir(parents=True, exist_ok=True)
    SALIDA_WEB.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{SALIDA_WEB} · {len(cubo)} filas cubo · {len(mensual)} filas mensual · "
          f"{SALIDA_WEB.stat().st_size / 1024:.0f} KB{' · BORRADOR' if es_borrador else ''}")


if __name__ == "__main__":
    main(sys.argv[1:])
