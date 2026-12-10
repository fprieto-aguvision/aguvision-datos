"""Genera web/datos/compras.json con DATOS DE EJEMPLO (inventados).

Sirve solo para armar y probar la página mientras no existan los datos reales.
El script real de exportación (05_exportar.py, pendiente) debe escribir el
mismo esquema descrito en web/ESQUEMA_DATOS.md, con es_ejemplo = false.
"""
import json
import random
from pathlib import Path

random.seed(2026)
SALIDA = Path(__file__).resolve().parent.parent / "web" / "datos" / "compras.json"

ANIOS = [2022, 2023, 2024, 2025, 2026]
MESES_2026 = 11  # año en curso: enero a noviembre

REGIONES = [  # (código, nombre, peso relativo del gasto)
    ("XV", "Arica y Parinacota", 1.3), ("I", "Tarapacá", 1.8), ("II", "Antofagasta", 3.2),
    ("III", "Atacama", 1.5), ("IV", "Coquimbo", 3.0), ("V", "Valparaíso", 7.5),
    ("RM", "Metropolitana", 46.0), ("VI", "O'Higgins", 3.2), ("VII", "Maule", 3.8),
    ("XVI", "Ñuble", 1.9), ("VIII", "Biobío", 7.0), ("IX", "La Araucanía", 4.2),
    ("XIV", "Los Ríos", 1.9), ("X", "Los Lagos", 4.0), ("XI", "Aysén", 1.2),
    ("XII", "Magallanes", 1.6),
]
RUBROS = [  # (nombre, peso, participación mipyme base)
    ("Salud y equipamiento médico", 22, 0.22), ("Construcción y obras", 16, 0.45),
    ("Servicios de aseo y mantención", 9, 0.40), ("Alimentos", 8, 0.55),
    ("Combustibles y energía", 7, 0.10), ("Tecnología e informática", 8, 0.30),
    ("Servicios profesionales", 7, 0.50), ("Transporte y vehículos", 6, 0.35),
    ("Artículos de oficina y aseo", 4, 0.60), ("Educación y capacitación", 4, 0.65),
    ("Seguridad y vigilancia", 4, 0.38), ("Otros rubros", 5, 0.50),
]
TIPOS = ["Licitación pública", "Convenio marco", "Trato directo", "Compra ágil", "Otros"]
TAMANOS = ["MiPyme", "Grande"]

def pesos_tipo(anio):
    td = {2022: 19, 2023: 17, 2024: 15, 2025: 13, 2026: 12}[anio]
    ca = {2022: 4, 2023: 5, 2024: 7, 2025: 8, 2026: 9}[anio]
    return [52 - (ca - 4), 20, td, ca, 100 - (52 - (ca - 4)) - 20 - td - ca]

TOTAL_ANUAL = {2022: 17800, 2023: 19100, 2024: 20300, 2025: 21400, 2026: 20600}  # US$ millones (inventado)
MONTO_MEDIO_OC = {"MiPyme": 0.0065, "Grande": 0.026}  # US$ millones por orden (inventado)

suma_reg = sum(r[2] for r in REGIONES)
SESGO_REG = [random.uniform(-0.12, 0.12) for _ in REGIONES]  # perfil propio de cada región (inventado)
suma_rub = sum(r[1] for r in RUBROS)
cubo = []
for ia, anio in enumerate(ANIOS):
    pt = pesos_tipo(anio)
    for ir, (_, _, preg) in enumerate(REGIONES):
        for iu, (_, prub, pmipyme) in enumerate(RUBROS):
            for it, ptipo in enumerate(pt):
                base = TOTAL_ANUAL[anio] * preg / suma_reg * prub / suma_rub * ptipo / 100
                base *= random.uniform(0.75, 1.25)
                ajuste = (0.10 if ir != 6 else -0.02) + SESGO_REG[ir]  # regiones con algo más de mipyme
                ajuste += 0.15 if it in (3,) else 0  # compra ágil: más mipyme
                sm = min(0.9, max(0.05, pmipyme + ajuste + random.uniform(-0.05, 0.05)))
                for ik, tam in enumerate(TAMANOS):
                    monto = base * (sm if tam == "MiPyme" else 1 - sm)
                    ordenes = int(monto / MONTO_MEDIO_OC[tam] * random.uniform(0.8, 1.2))
                    if ordenes:
                        cubo.append([ia, ir, iu, it, ik, round(monto, 3), ordenes])

# Serie mensual por región y tamaño, cuadrada con el cubo
ESTACIONAL = [0.70, 0.80, 0.95, 0.95, 1.0, 1.0, 1.0, 1.0, 0.95, 1.05, 1.15, 1.45]
mensual = []
for ia, anio in enumerate(ANIOS):
    nmes = MESES_2026 if anio == 2026 else 12
    pesos = [ESTACIONAL[m] * random.uniform(0.92, 1.08) for m in range(nmes)]
    sp = sum(pesos)
    for ir in range(len(REGIONES)):
        for ik in range(len(TAMANOS)):
            filas = [f for f in cubo if f[0] == ia and f[1] == ir and f[4] == ik]
            tm = sum(f[5] for f in filas); to = sum(f[6] for f in filas)
            for m in range(nmes):
                mensual.append([ia, m + 1, ir, ik, round(tm * pesos[m] / sp, 3), round(to * pesos[m] / sp)])

datos = {
    "meta": {
        "es_ejemplo": True,
        "titulo": "¿Cómo compra el Estado?",
        "actualizado": "2026-12-10",
        "periodo": "Enero 2022 a noviembre 2026",
        "anio_en_curso": 2026,
        "meses_anio_en_curso": MESES_2026,
        "moneda": "US$ millones",
        "fuente": "Datos de ejemplo generados al azar. La versión real usará Datos Abiertos de ChileCompra.",
    },
    "dim": {
        "anio": ANIOS,
        "region": [{"cod": c, "nombre": n} for c, n, _ in REGIONES],
        "rubro": [r[0] for r in RUBROS],
        "tipo": TIPOS,
        "tamano": TAMANOS,
    },
    "cubo_campos": ["anio", "region", "rubro", "tipo", "tamano", "monto", "ordenes"],
    "cubo": cubo,
    "mensual_campos": ["anio", "mes", "region", "tamano", "monto", "ordenes"],
    "mensual": mensual,
    "proveedores": {str(a): int(n) for a, n in zip(ANIOS, [93000, 95500, 97800, 99100, 96400])},
    "cuadre": [
        {"anio": 2025, "indicador": "Monto transado (US$ millones)", "oficial": 21953, "calculado": None},
        {"anio": 2025, "indicador": "Órdenes de compra", "oficial": 1868361, "calculado": None},
        {"anio": 2025, "indicador": "Participación mipyme en el monto (%)", "oficial": 35.6, "calculado": None},
        {"anio": 2025, "indicador": "Trato directo en el monto (%)", "oficial": 12.8, "calculado": None},
    ],
}
SALIDA.parent.mkdir(parents=True, exist_ok=True)
SALIDA.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(f"{SALIDA} · {len(cubo)} filas cubo · {len(mensual)} filas mensual · {SALIDA.stat().st_size/1024:.0f} KB")
