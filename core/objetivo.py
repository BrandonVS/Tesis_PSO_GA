from __future__ import annotations

import math

PONDERACIONES = {
    "50/50": (0.5, 0.5),
    "70/30": (0.7, 0.3),
    "30/70": (0.3, 0.7),
}


def seleccionar_ponderaciones(valores: list[str]) -> list[str]:
    if "todos" in valores:
        if len(valores) != 1:
            raise ValueError("'todos' no puede combinarse con otras ponderaciones")
        return list(PONDERACIONES)
    invalidos = [valor for valor in valores if valor not in PONDERACIONES]
    if invalidos:
        raise ValueError(f"Ponderaciones no reconocidas: {invalidos}; disponibles: {list(PONDERACIONES)}")
    return list(dict.fromkeys(valores))


def carpeta_ponderacion(ponderacion: str) -> str:
    if ponderacion not in PONDERACIONES:
        raise ValueError(f"Ponderacion no reconocida: {ponderacion}")
    return "pesos_" + ponderacion.replace("/", "_")


def componentes_objetivo(metricas: dict, referencia: dict, ponderacion: str) -> dict:
    peso_energia, peso_confort = PONDERACIONES[ponderacion]
    energia_ref = float(referencia["energia_hvac_kwh"])
    disconfort_ref = float(referencia["fraccion_personas_hora_fuera"])
    energia = float(metricas["energia_hvac_kwh"])
    disconfort = float(metricas["fraccion_personas_hora_fuera"])
    if not all(math.isfinite(v) for v in (energia_ref, disconfort_ref, energia, disconfort)):
        raise ValueError("La funcion objetivo requiere valores finitos")
    if energia_ref <= 0 or disconfort_ref <= 0:
        raise ValueError("Las metricas base deben ser positivas para normalizar")
    if energia < 0 or not 0 <= disconfort <= 1:
        raise ValueError("Energia o disconfort fuera de rango")
    energia_norm = energia / energia_ref
    disconfort_norm = disconfort / disconfort_ref
    return {
        "energia_normalizada": round(energia_norm, 9),
        "disconfort_normalizado": round(disconfort_norm, 9),
        "peso_energia": peso_energia,
        "peso_confort": peso_confort,
        "score": peso_energia * energia_norm + peso_confort * disconfort_norm,
    }
