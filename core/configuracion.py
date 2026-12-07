"""Rutas, escenarios, limites y esquema del proyecto
"""
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MODELOS = ROOT / "modelos"
DATASET = ROOT / "dataset"
CLIMA = ROOT / "clima"
RESULTADOS = ROOT / "resultados"
SCENARIOS = {
    "baja": "Quito_Ocupacion_Baja.idf",
    "normal": "Quito_Ocupacion_Normal.idf",
    "alta": "Quito_Ocupacion_Alta.idf",
}
CSV_BASE = {
    key: DATASET / name.replace(".idf", ".csv")
    for key, name in SCENARIOS.items()
}
EPW = CLIMA / "quito.epw"

LIMITES = np.array([[18., 21.], [23., 26.], [6., 9.], [17., 22.]])
ZONAS = [
    "CORE_BOTTOM", "CORE_MID", "CORE_TOP",
    *[f"PERIMETER_{p}_ZN_{i}" for p in ("TOP", "BOT", "MID") for i in range(1, 5)],
]
ENERGIA_COL = "Electricity:HVAC [J](Hourly)"
CAMPOS_REGISTRO = [
    "escenario", "algoritmo", "semilla", "evaluacion", "calefaccion_c", "refrigeracion_c",
    "inicio_h", "fin_h", "energia_hvac_kwh", "energia_edificio_kwh",
    "temperatura_interior_media_c", "pmv_medio", "ppd_medio_pct",
    "horas_zona_ocupadas", "horas_zona_fuera_confort", "horas_edificio_fuera_confort",
    "personas_hora_fuera_confort", "fraccion_personas_hora_fuera",
    "ponderacion", "peso_energia", "peso_confort", "energia_normalizada",
    "disconfort_normalizado", "score", "factible", "cache", "simulacion_exitosa",
    "duracion_s", "duracion_energyplus_s", "error",
]
