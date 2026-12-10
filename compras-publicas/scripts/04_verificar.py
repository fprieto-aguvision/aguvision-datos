"""Cuadra el modelo contra las cifras oficiales de ChileCompra. Si no cuadra, no se publica.

Uso:
    python scripts/04_verificar.py            # año 2025 (el que tiene cifras oficiales en reglas.OFICIAL)
    python scripts/04_verificar.py 2025

Escribe:
    docs/cuadre_AAAA.md     reporte para leer
    docs/cuadre_AAAA.json   resultado que 05_exportar.py revisa antes de exportar

Qué revisa:
    1. Cobertura: que estén los 12 meses del año.
    2. Calidad: fechas y montos que no se pudieron leer, monedas sin convertir, órdenes repetidas.
    3. Cuadre con la regla principal (reglas.REGLA_PRINCIPAL) contra monto y número de órdenes.
    4. Desglose por procedimiento y mipymes, cuando el dato existe.
    5. Todas las combinaciones de reglas, ordenadas por cercanía a la cifra oficial,
       para saber qué ajustar si la regla principal no cuadra.
"""
import itertools
import json
import sys
from datetime import datetime

import duckdb

import reglas as R
from comun import macros, sql_base
from config import BASE_DUCKDB, DOCS


def pct(a, b):
    return None if not b else (a - b) / b


def fmt_n(x, dec=0):
    if x is None:
        return "s/d"
    s = f"{x:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_pct(x):
    return "s/d" if x is None else fmt_n(100 * x, 2) + "%"


def medir(con, regla, anio):
    ordenes, monto = con.execute(
        f"SELECT count(*), sum(monto_usd) / 1e6 FROM ({sql_base(regla, anio)})").fetchone()
    return ordenes, monto or 0.0


def variantes_disponibles(con):
    fechas = [f for f in ("fecha_envio", "fecha_creacion", "fecha_aceptacion")
              if con.execute(f"SELECT count({f}) FROM plata.oc").fetchone()[0] > 0]
    for f, e, m, x, d in itertools.product(fechas, ["validos", "sin_canceladas", "todos"],
                                           ["total", "neto"], [True, False], ["anual", "mensual"]):
        yield {"fecha": f, "estados": e, "monto": m, "excluir_listas": x, "dolar": d}


def describir(regla):
    return (f"{regla['fecha']}, estados {regla['estados']}, monto {regla['monto']}, "
            f"{'con' if regla['excluir_listas'] else 'sin'} exclusiones, dólar {regla['dolar']}")


def main(anio):
    oficial = R.OFICIAL.get(anio)
    if not oficial:
        sys.exit(f"No hay cifras oficiales para {anio} en reglas.OFICIAL")
    con = duckdb.connect(str(BASE_DUCKDB), read_only=True)
    macros(con)
    regla = R.REGLA_PRINCIPAL
    fcol = regla["fecha"]
    md = [f"# Cuadre {anio} contra cifras oficiales de ChileCompra", "",
          f"Generado: {datetime.now():%Y-%m-%d %H:%M}", "",
          f"Regla principal: {describir(regla)}.", ""]
    problemas, avisos = [], []

    # 1. Cobertura ---------------------------------------------------------
    meses_archivo = con.execute(
        # se cuenta en plata.oc (no en bronce): en la corrida diaria bronce solo trae los meses
        # recién descargados y el resto viene del histórico en parquet
        "SELECT count(DISTINCT periodo_archivo) FROM plata.oc WHERE periodo_archivo LIKE ?", [f"{anio}-%"]).fetchone()[0]
    meses_fecha = con.execute(
        f"SELECT count(DISTINCT month({fcol})) FROM plata.oc WHERE year({fcol}) = ?", [anio]).fetchone()[0]
    md += ["## 1. Cobertura", "",
           f"- Archivos mensuales de {anio} cargados: {meses_archivo} de 12",
           f"- Meses con órdenes según {fcol}: {meses_fecha} de 12", ""]
    if meses_archivo < 12:
        problemas.append(f"faltan archivos de {anio} ({meses_archivo} de 12): el cuadre anual no es comparable")
    # órdenes de este año que vienen en archivos de otro año (o al revés)
    cruzadas = con.execute(f"""SELECT count(*) FROM plata.oc
        WHERE year({fcol}) = ? AND periodo_archivo NOT LIKE ?""", [anio, f"{anio}-%"]).fetchone()[0]
    md += [f"- Órdenes con {fcol} en {anio} que vienen en archivos de otro año: {fmt_n(cruzadas)}", ""]

    # 2. Calidad -----------------------------------------------------------
    q = con.execute(f"""
        SELECT count(*) AS total,
               count(*) FILTER (WHERE fecha_envio IS NULL) AS sin_fecha_envio,
               count(*) FILTER (WHERE monto_total_oc IS NULL) AS sin_monto,
               count(*) FILTER (WHERE metodo_clp = 'sin_conversion') AS sin_conversion,
               count(*) FILTER (WHERE n_periodos > 1) AS en_varios_meses,
               count(*) FILTER (WHERE suma_lineas_neto IS NOT NULL AND total_neto_oc > 0
                                AND abs(suma_lineas_neto - total_neto_oc) / total_neto_oc > 0.01) AS lineas_no_cuadran,
               count(*) FILTER (WHERE excluida) AS excluidas,
               count(*) FILTER (WHERE neto_anomalo) AS neto_anomalo
        FROM plata.oc WHERE year({fcol}) = ? OR {fcol} IS NULL""", [anio]).fetchone()
    tot, sin_fecha, sin_monto, sin_conv, varios, lin_mal, excl, neto_mal = q
    sin_conv_monedas = con.execute(f"""SELECT moneda, count(*) FROM plata.oc
        WHERE metodo_clp = 'sin_conversion' AND (year({fcol}) = ? OR {fcol} IS NULL)
        GROUP BY 1 ORDER BY 2 DESC LIMIT 10""", [anio]).fetchall()
    metodos = con.execute(f"""SELECT metodo_clp, count(*) FROM plata.oc WHERE year({fcol}) = ?
        GROUP BY 1 ORDER BY 2 DESC""", [anio]).fetchall()
    md += ["## 2. Calidad del dato", "",
           f"- Órdenes revisadas: {fmt_n(tot)}",
           f"- Sin fecha de envío legible: {fmt_n(sin_fecha)}",
           f"- Sin monto legible: {fmt_n(sin_monto)}",
           f"- Monto sin convertir a pesos: {fmt_n(sin_conv)}"
           + (f" (monedas: {', '.join(f'{m} {n}' for m, n in sin_conv_monedas)})" if sin_conv_monedas else ""),
           f"- Cómo se obtuvo el monto en pesos: {', '.join(f'{m} {fmt_n(n)}' for m, n in metodos)}",
           f"- Órdenes que aparecen en más de un archivo mensual: {fmt_n(varios)} (se usa la versión más reciente)",
           f"- Órdenes cuyas líneas no suman el neto de la cabecera (más de 1%): {fmt_n(lin_mal)}",
           f"- Órdenes con neto mayor que el total o negativo (se usa el total): {fmt_n(neto_mal)}",
           f"- Órdenes en listas de excluidas de ChileCompra: {fmt_n(excl)}", ""]
    if tot and sin_fecha / tot > 0.001:
        problemas.append(f"{fmt_n(sin_fecha)} órdenes sin fecha legible: revisar formato en comun.fecha")
    if tot and sin_monto / tot > 0.001:
        problemas.append(f"{fmt_n(sin_monto)} órdenes sin monto legible: revisar formato en comun.num")
    if sin_conv:
        avisos.append(f"{fmt_n(sin_conv)} órdenes sin conversión a pesos (quedan fuera del monto)")
    if excl == 0:
        avisos.append("no se marcó ninguna orden como excluida: revisar que las listas estén descargadas")

    # 3. Cuadre principal ---------------------------------------------------
    ordenes, monto = medir(con, regla, anio)
    d_monto, d_ord = pct(monto, oficial["monto_usd_millones"]), pct(ordenes, oficial["ordenes"])
    ok_monto = abs(d_monto) <= R.TOLERANCIA_MONTO
    ok_ord = abs(d_ord) <= R.TOLERANCIA_ORDENES
    md += ["## 3. Cuadre con la regla principal", "",
           "| Indicador | Modelo | Oficial | Diferencia | Tolerancia | Resultado |", "|---|---|---|---|---|---|",
           f"| Monto (US$ millones) | {fmt_n(monto)} | {fmt_n(oficial['monto_usd_millones'])} | {fmt_pct(d_monto)} "
           f"| {fmt_pct(R.TOLERANCIA_MONTO)} | {'OK' if ok_monto else 'NO CUADRA'} |",
           f"| Órdenes de compra | {fmt_n(ordenes)} | {fmt_n(oficial['ordenes'])} | {fmt_pct(d_ord)} "
           f"| {fmt_pct(R.TOLERANCIA_ORDENES)} | {'OK' if ok_ord else 'NO CUADRA'} |"]
    organismos = con.execute(f"SELECT count(DISTINCT codigo_organismo) FROM ({sql_base(regla, anio)})").fetchone()[0]
    md += [f"| Organismos compradores (referencia) | {fmt_n(organismos)} | {fmt_n(oficial['organismos'])} "
           f"| {fmt_pct(pct(organismos, oficial['organismos']))} | informativo | |", ""]
    # Conciliación (criterio aprobado por Felipe el 10-dic-2026): publicamos sin TODAS las órdenes que
    # ChileCompra marca como erróneas. Su balance anual no descuenta todas (las listas se actualizan
    # después), así que la diferencia de monto se da por explicada si: monto publicado + órdenes
    # excluidas (salvo las extremas, cada una > UMBRAL_EXTREMA del año) queda dentro de la tolerancia.
    conciliado = None
    if not ok_monto and regla["excluir_listas"]:
        sin_excl = dict(regla, excluir_listas=False)
        n_todas, m_todas = medir(con, sin_excl, anio)
        extremas = con.execute(f"""SELECT codigo, monto_usd / 1e6 FROM ({sql_base(sin_excl, anio)})
            WHERE excluida AND monto_usd / 1e6 > ? ORDER BY 2 DESC""", [R.UMBRAL_EXTREMA * m_todas]).fetchall()
        m_ext = sum(m for _, m in extremas)
        m_conc = m_todas - m_ext
        d_conc = pct(m_conc, oficial["monto_usd_millones"])
        conciliado = {"monto_excluidas_usd_mm": round(m_todas - monto, 1), "ordenes_excluidas": n_todas - ordenes,
                      "extremas": [c for c, _ in extremas], "monto_extremas_usd_mm": round(m_ext, 1),
                      "monto_conciliado_usd_mm": round(m_conc, 1), "dif_conciliado": d_conc,
                      "ok": abs(d_conc) <= R.TOLERANCIA_MONTO}
        md += ["### Conciliación del monto", "",
               f"- Monto publicado (sin las órdenes marcadas como erróneas): {fmt_n(monto)}",
               f"- Órdenes marcadas como erróneas por ChileCompra: {fmt_n(n_todas - ordenes)}, "
               f"por {fmt_n(m_todas - monto)} US$ MM",
               f"- De ellas, extremas (cada una más de {fmt_pct(R.UMBRAL_EXTREMA)} del año), que el balance oficial "
               f"tampoco cuenta: {', '.join(c for c, _ in extremas) or 'ninguna'}, por {fmt_n(m_ext)} US$ MM",
               f"- Publicado + erróneas no extremas: {fmt_n(m_conc)} vs {fmt_n(oficial['monto_usd_millones'])} oficial "
               f"({fmt_pct(d_conc)}): {'diferencia explicada' if conciliado['ok'] else 'NO se explica'}", ""]
    if not ok_monto and not (conciliado and conciliado["ok"]):
        problemas.append(f"monto difiere {fmt_pct(d_monto)} de la cifra oficial")
    elif not ok_monto:
        avisos.append(f"monto publicado {fmt_pct(d_monto)} bajo la cifra oficial; diferencia explicada por "
                      f"órdenes erróneas (conciliado {fmt_pct(conciliado['dif_conciliado'])})")
    if not ok_ord:
        problemas.append(f"número de órdenes difiere {fmt_pct(d_ord)} de la cifra oficial")

    # 4. Desgloses -----------------------------------------------------------
    proc = {p: (n, m) for p, n, m in con.execute(f"""
        SELECT procedimiento, count(*), sum(monto_usd) / 1e6 FROM ({sql_base(regla, anio)}) GROUP BY 1""").fetchall()}
    md += ["## 4. Desgloses", "", "### Por procedimiento", "",
           "| Procedimiento | Órdenes modelo | Órdenes oficial | Dif. | Monto modelo | Monto oficial | Dif. |",
           "|---|---|---|---|---|---|---|"]
    agrupado = {}
    for nombre, (n, m) in proc.items():
        grupo = next((g for g, miembros in R.AGRUPACION_OFICIAL.items() if nombre in miembros), nombre)
        n0, m0 = agrupado.get(grupo, (0, 0.0))
        agrupado[grupo] = (n0 + n, m0 + (m or 0))
    md[-2:-2] = [f"Agrupado como ChileCompra (reglas.AGRUPACION_OFICIAL). Sin agrupar: "
                 + ", ".join(f"{k} {fmt_n(n)}" for k, (n, _) in sorted(proc.items())) + ".", ""]
    for nombre in sorted(set(agrupado) | set(oficial["procedimientos"])):
        n, m = agrupado.get(nombre, (0, 0.0))
        of = oficial["procedimientos"].get(nombre)
        if of:
            md.append(f"| {nombre} | {fmt_n(n)} | {fmt_n(of['ordenes'])} | {fmt_pct(pct(n, of['ordenes']))} "
                      f"| {fmt_n(m)} | {fmt_n(of['monto_usd_millones'])} | {fmt_pct(pct(m, of['monto_usd_millones']))} |")
        else:
            md.append(f"| {nombre} | {fmt_n(n)} | s/d | | {fmt_n(m)} | s/d | |")
    md.append("")
    emt = con.execute(f"""SELECT count(*) FILTER (WHERE es_emt), sum(monto_usd) FILTER (WHERE es_emt) / 1e6,
        count(es_emt) FROM ({sql_base(regla, anio)})""").fetchone()
    md += ["### Empresas de menor tamaño", ""]
    if emt[2]:
        md += [f"- Órdenes EMT: modelo {fmt_n(emt[0])}, oficial {fmt_n(oficial['emt']['ordenes'])} "
               f"({fmt_pct(pct(emt[0], oficial['emt']['ordenes']))})",
               f"- Monto EMT (US$ millones): modelo {fmt_n(emt[1])}, oficial {fmt_n(oficial['emt']['monto_usd_millones'])} "
               f"({fmt_pct(pct(emt[1], oficial['emt']['monto_usd_millones']))})", ""]
    else:
        md += ["- El archivo no trae tamaño de proveedor: el KPI de mipymes queda pendiente.", ""]
        avisos.append("sin dato de tamaño de proveedor (KPI mipymes pendiente)")

    estados = con.execute(f"""SELECT estado, estado_valido, es_cancelada, count(*), sum(monto_clp_total) / 1e9
        FROM plata.oc WHERE year({fcol}) = ? GROUP BY ALL ORDER BY 4 DESC""", [anio]).fetchall()
    md += ["### Estados de las órdenes (para revisar reglas.ESTADOS_NO_VALIDOS)", "",
           "| Estado | Cuenta como válida | Cancelada | Órdenes | Monto total (miles de millones $) |",
           "|---|---|---|---|---|"]
    md += [f"| {e} | {'sí' if v else 'no'} | {'sí' if c else 'no'} | {fmt_n(n)} | {fmt_n(m, 1)} |"
           for e, v, c, n, m in estados]
    tipos = con.execute(f"""SELECT procedencia, tipo_oc, codigo_tipo_oc, procedimiento, count(*)
        FROM plata.oc WHERE year({fcol}) = ? GROUP BY ALL ORDER BY 5 DESC LIMIT 25""", [anio]).fetchall()
    md += ["", "### Tipos de orden y procedimiento asignado (para revisar reglas.PROCEDIMIENTOS)", "",
           "| Procedencia | Tipo OC | Código | Procedimiento asignado | Órdenes |", "|---|---|---|---|---|"]
    md += [f"| {a} | {b} | {c} | {d} | {fmt_n(n)} |" for a, b, c, d, n in tipos]
    md.append("")

    # Órdenes más grandes: una sola orden errónea puede descuadrar el año entero
    grandes = con.execute(f"""SELECT codigo, estado, organismo, monto_clp_total / 1e9, excluida, motivo_exclusion
        FROM plata.oc WHERE year({fcol}) = ? ORDER BY monto_clp_total DESC NULLS LAST LIMIT 10""", [anio]).fetchall()
    total_anio = con.execute(f"SELECT sum(monto_clp_total) FROM ({sql_base(regla, anio)})").fetchone()[0] or 0
    md += ["### Las 10 órdenes más grandes del año", "",
           "| Código | Estado | Organismo | Monto (miles de millones $) | Excluida por ChileCompra |", "|---|---|---|---|---|"]
    md += [f"| {c} | {e} | {o} | {fmt_n(m, 1)} | {'sí (' + mo + ')' if x else 'no'} |" for c, e, o, m, x, mo in grandes]
    md.append("")
    for c, e, o, m, x, mo in grandes:
        cuenta = con.execute(f"SELECT count(*) FROM ({sql_base(regla, anio)}) WHERE codigo = ?", [c]).fetchone()[0]
        if cuenta and total_anio and m * 1e9 / total_anio > 0.05:
            problemas.append(f"la orden {c} pesa {fmt_pct(m * 1e9 / total_anio)} del monto del año y no está "
                             "excluida: revisar si es un monto erróneo")

    # 5. Variantes -----------------------------------------------------------
    resultados = []
    for v in variantes_disponibles(con):
        n, m = medir(con, v, anio)
        dm, do = pct(m, oficial["monto_usd_millones"]), pct(n, oficial["ordenes"])
        resultados.append({"regla": v, "ordenes": n, "monto_usd_mm": round(m, 1),
                           "dif_monto": dm, "dif_ordenes": do, "error": abs(dm) + abs(do)})
    resultados.sort(key=lambda r: r["error"])
    md += ["## 5. Combinaciones de reglas, de la más cercana a la más lejana", "",
           "| # | Regla | Órdenes | Dif. | Monto US$ MM | Dif. |", "|---|---|---|---|---|---|"]
    for i, r in enumerate(resultados[:15], 1):
        marca = " (principal)" if r["regla"] == regla else ""
        md.append(f"| {i} | {describir(r['regla'])}{marca} | {fmt_n(r['ordenes'])} | {fmt_pct(r['dif_ordenes'])} "
                  f"| {fmt_n(r['monto_usd_mm'])} | {fmt_pct(r['dif_monto'])} |")
    mejor = resultados[0]
    if mejor["regla"] != regla:
        avisos.append(f"la combinación más cercana no es la principal: {describir(mejor['regla'])}")
    md.append("")

    # Resultado --------------------------------------------------------------
    estado_final = ("OK (conciliado)" if conciliado and conciliado["ok"] else "OK") if not problemas else "NO CUADRA"
    md[1:1] = ["", f"**Resultado: {estado_final}**", ""] \
        + [f"- Problema: {p}" for p in problemas] + [f"- Aviso: {a}" for a in avisos]
    salida_md = DOCS / f"cuadre_{anio}.md"
    salida_md.write_text("\n".join(md), encoding="utf-8")
    salida_json = DOCS / f"cuadre_{anio}.json"
    salida_json.write_text(json.dumps({
        "anio": anio, "generado": datetime.now().isoformat(timespec="seconds"),
        "resultado": estado_final, "regla_principal": regla,
        "modelo": {"ordenes": ordenes, "monto_usd_mm": round(monto, 1)},
        "oficial": {"ordenes": oficial["ordenes"], "monto_usd_mm": oficial["monto_usd_millones"]},
        "dif_monto": d_monto, "dif_ordenes": d_ord,
        "problemas": problemas, "avisos": avisos, "mejor_variante": mejor, "conciliacion": conciliado,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    con.close()

    print(f"Resultado: {estado_final}")
    print(f"  Monto: {fmt_n(monto)} vs {fmt_n(oficial['monto_usd_millones'])} US$ MM ({fmt_pct(d_monto)})")
    print(f"  Órdenes: {fmt_n(ordenes)} vs {fmt_n(oficial['ordenes'])} ({fmt_pct(d_ord)})")
    for p in problemas:
        print(f"  Problema: {p}")
    for a in avisos:
        print(f"  Aviso: {a}")
    print(f"Reporte: {salida_md}")
    sys.exit(0 if estado_final.startswith("OK") else 1)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2025)
