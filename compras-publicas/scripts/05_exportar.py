"""Exporta la capa oro al JSON que lee la página (esquema en web/ESQUEMA_DATOS.md).

Uso:
    python scripts/05_exportar.py             # solo si docs/cuadre_2025.json dice OK
    python scripts/05_exportar.py --borrador  # exporta igual, marcado como no publicable

Escribe:
    web/datos/compras.json   lo que lee la página (reemplaza el archivo de ejemplo)
    datos/oro/csv/*.csv      una tabla de oro por archivo, para revisar o descargar
"""
import html
import json
import sys
from datetime import date

import duckdb

import reglas as R
from comun import normalizar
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


RUT_PERSONA_JURIDICA_DESDE = 50_000_000   # bajo esto (o RUT ilegible) se trata como persona natural
MAPA_RAZON = RAIZ / "referencias" / "sii_razon_social.parquet"   # lo genera 06_tamano.py --generar-mapa


def limpiar(texto):
    return " ".join(html.unescape(texto or "").split())


def armar_top_proveedores(con, i_anio, i_reg, i_rub, i_tam):
    """Top 10 por monto en tres cortes (país, cada región, cada rubro), por año. Nunca exporta el RUT, y
    las personas naturales salen como "Persona natural", sin nombre. region/rubro = -1 significa todos."""
    hay = con.execute("""SELECT count(*) FROM information_schema.tables
        WHERE table_schema = 'oro' AND table_name = 'top_proveedores_web'""").fetchone()[0]
    if not hay:
        return None
    razon = {}
    if MAPA_RAZON.exists():
        ruta = str(MAPA_RAZON).replace("\\", "/")
        razon = dict(con.execute(f"""SELECT m.rut, m.razon_social FROM read_parquet('{ruta}') m
            WHERE m.rut IN (SELECT rut_num FROM oro.top_proveedores_web)""").fetchall())
    dim, idx, filas = [], {}, []
    for corte, anio, reg, rub, rut, nombre, tam, monto, ords, _ in con.execute("""
            SELECT corte, anio, region_cod, rubro, rut_num, proveedor, tamano, monto_usd_mm, ordenes, ranking
            FROM oro.top_proveedores_web ORDER BY anio, corte, region_cod, rubro, ranking""").fetchall():
        if anio not in i_anio or (reg is not None and reg not in i_reg) or (rub is not None and rub not in i_rub):
            continue
        t = i_tam.get(tam)
        entrada = {"tamano": t}
        if rut is None or rut < RUT_PERSONA_JURIDICA_DESDE:
            clave, entrada["nombre"] = ("natural", t), "Persona natural"
        else:
            clave = ("rut", rut)
            fantasia = limpiar(nombre) or "Sin nombre"
            rs = limpiar(razon.get(rut))
            # nombre = razón social del SII si la hay; el nombre que informa ChileCompra (sucursal o
            # nombre de fantasía) va en "fantasia" cuando es distinto
            entrada["nombre"] = rs or fantasia
            if rs and normalizar(rs) != normalizar(fantasia):
                entrada["fantasia"] = fantasia
        if clave not in idx:
            idx[clave] = len(dim)
            dim.append(entrada)
        filas.append([i_anio[anio], -1 if reg is None else i_reg[reg], -1 if rub is None else i_rub[rub],
                      idx[clave], round(monto or 0, 3), ords])
    return {"campos": ["anio", "region", "rubro", "prov", "monto", "ordenes"], "filas": filas, "dim": dim}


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
    # Todos los rubros de primer nivel, de mayor a menor monto (la página decide cuántos graficar).
    # "Sin rubro" va al final y solo si hay órdenes sin rubro.
    rubros = [r[0] for r in con.execute("""SELECT rubro FROM oro.cubo WHERE rubro <> 'Sin rubro'
        GROUP BY rubro ORDER BY sum(monto_usd_mm) DESC""").fetchall()]
    if con.execute("SELECT count(*) FROM oro.cubo WHERE rubro = 'Sin rubro'").fetchone()[0]:
        rubros.append("Sin rubro")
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
    def armar_cubo(tabla):
        acum = {}
        for anio, reg, rub, tipo, tam, monto, ords in con.execute(f"SELECT * FROM oro.{tabla}").fetchall():
            k = (i_anio[anio], i_reg[reg], i_rub[rub], i_tipo[tipo], i_tam[tam])
            m0, o0 = acum.get(k, (0.0, 0))
            acum[k] = (m0 + (monto or 0), o0 + ords)
        return [[*k, round(m, 3), o] for k, (m, o) in sorted(acum.items())]
    cubo = armar_cubo("cubo")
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
    conc = (cuadre or {}).get("conciliacion") or {}
    m_calc, o_calc = calc("monto"), calc("ordenes")
    mipyme_calc, trato_calc = calc("mipyme"), calc("trato")

    def n(x):
        return f"{x:,.0f}".replace(",", ".")

    def fila(indicador, oficial, calculado, tolerancia, nota_ok=None, nota_dif=None):
        """estado: 'cuadra' si la diferencia está dentro de la tolerancia; 'explicada' si no, pero hay
        una causa conocida y comprobada (nota_dif); 'revisar' si no hay explicación."""
        if calculado is None or oficial in (None, 0):
            estado, nota = "revisar", "Sin dato para comparar."
        elif abs(calculado / oficial - 1) <= tolerancia:
            estado, nota = "cuadra", nota_ok
        elif nota_dif:
            estado, nota = "explicada", nota_dif
        else:
            estado, nota = "revisar", "Diferencia sin explicación conocida: en revisión."
        return {"anio": ANIO_CUADRE, "indicador": indicador, "oficial": oficial, "calculado": calculado,
                "estado": estado, "nota": nota}

    # Trato directo: si el monto en dólares calza con el oficial (±5%), la diferencia en % se explica
    # solo por el denominador (nuestro total no incluye las órdenes erróneas).
    td_of = of["procedimientos"]["Trato Directo"]["monto_usd_millones"]
    td_mm = (trato_calc or 0) * (m_calc or 0) / 100
    nota_td = None
    if td_mm and abs(td_mm / td_of - 1) <= 0.05:
        pct = f"{100 * td_mm / of['monto_usd_millones']:.1f}".replace(".", ",")
        nota_td = (f"El monto en trato directo casi calza con el oficial (US$ {n(td_mm)} millones contra "
                   f"US$ {n(td_of)} millones), pero lo dividimos por un total más chico, que no incluye las "
                   f"órdenes erróneas. Sobre el total oficial daría {pct}%.")
    nota_monto = None
    if conc.get("ok"):
        nota_monto = ("Publicamos sin las órdenes que ChileCompra marca como erróneas en sus listas de exclusión. "
                      "Su balance anual sí cuenta la mayoría de ellas, por eso nuestro monto es menor. Al sumarlas "
                      "(salvo las de montos imposibles) la cifra calza: ver fila siguiente.")
    lista_cuadre = [
        fila("Monto transado (US$ millones)", of["monto_usd_millones"], m_calc, R.TOLERANCIA_MONTO,
             nota_ok="Diferencia dentro de la tolerancia (1%).", nota_dif=nota_monto),
        fila("Órdenes de compra", of["ordenes"], o_calc, R.TOLERANCIA_ORDENES,
             nota_ok="Diferencia dentro de la tolerancia (1%)."),
        fila("Participación mipyme en el monto (%)", of["emt"]["pct_monto"], mipyme_calc, 0.03,
             nota_dif="No es comparable uno a uno. ChileCompra clasifica a cada proveedor con su propio registro, "
                      "que incluye personas naturales. Nosotros usamos la nómina pública del SII, que solo trae "
                      "personas jurídicas: los que no aparecen ahí quedan como \"Sin clasificar\" y no suman a "
                      "mipyme. Por eso nuestra cifra es menor."),
        fila("Trato directo en el monto (%)", of["trato_directo_pct_monto"], trato_calc, 0.03, nota_dif=nota_td),
    ]
    if conc.get("ok"):
        lista_cuadre.insert(1, fila(
            "Monto + órdenes que ChileCompra marcó como erróneas (US$ millones)",
            of["monto_usd_millones"], conc["monto_conciliado_usd_mm"], R.TOLERANCIA_MONTO,
            nota_ok=(f"Sumando las órdenes erróneas, salvo {len(conc.get('extremas', []))} de montos imposibles "
                     f"(US$ {n(conc.get('monto_extremas_usd_mm', 0))} millones en total), la cifra calza con el "
                     f"balance oficial.")))

    en_curso = ultimo_mes < 12 or ultimo_anio >= date.today().year
    # último día con órdenes del año en curso (sin fechas futuras que a veces trae el archivo)
    fecha_corte = None
    if en_curso:
        fcol = R.REGLA_PRINCIPAL["fecha"]
        fc = con.execute(f"""SELECT max(CAST({fcol} AS DATE)) FROM plata.oc
                             WHERE year({fcol}) = ? AND CAST({fcol} AS DATE) <= current_date""", [ultimo_anio]).fetchone()[0]
        fecha_corte = fc.isoformat() if fc else None
    # Año anterior hasta el mismo día y mes de fecha_corte (oro.cubo_comparable, ver 03_modelo.py)
    comparable = None
    hay_comp = con.execute("""SELECT count(*) FROM information_schema.tables
        WHERE table_schema = 'oro' AND table_name = 'cubo_comparable'""").fetchone()[0]
    if en_curso and fecha_corte and hay_comp and (ultimo_anio - 1) in i_anio:
        comparable = {"anio": ultimo_anio - 1, "hasta": f"{ultimo_anio - 1}{fecha_corte[4:]}",
                      "cubo": armar_cubo("cubo_comparable")}
    proveedores_top = armar_top_proveedores(con, i_anio, i_reg, i_rub, i_tam)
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
            "rubro_corto": [R.rubro_corto(r) for r in rubros],
            "tipo": R.TIPOS_WEB,
            "tamano": tamanos,
        },
        "cubo_campos": ["anio", "region", "rubro", "tipo", "tamano", "monto", "ordenes"],
        "cubo": cubo,
        "comparable": comparable,
        "mensual_campos": ["anio", "mes", "region", "tamano", "monto", "ordenes"],
        "mensual": mensual,
        "proveedores": proveedores,
        "cuadre": lista_cuadre,
        "proveedores_top": proveedores_top,
    }
    SALIDA_WEB.parent.mkdir(parents=True, exist_ok=True)
    SALIDA_WEB.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{SALIDA_WEB} · {len(cubo)} filas cubo · {len(mensual)} filas mensual · "
          f"{SALIDA_WEB.stat().st_size / 1024:.0f} KB{' · BORRADOR' if es_borrador else ''}")


if __name__ == "__main__":
    main(sys.argv[1:])
