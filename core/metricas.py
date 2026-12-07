from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd
from core.configuracion import ZONAS, ENERGIA_COL

def metricas_csv(archivo: Path) -> dict:
    
    df = pd.read_csv(archivo)
    if len(df) != 8760:
        raise ValueError(f"El estudio anual requiere 8760 registros horarios; hallados {len(df)}")
    columnas = [ENERGIA_COL, "Electricity:Facility [J](Hourly)"]
    faltantes = [c for c in columnas if c not in df.columns]
    if faltantes:
        raise ValueError(f"Faltan medidores en {archivo.name}: {faltantes}")
    energia = float(df[ENERGIA_COL].sum() / 3_600_000)
    edificio = float(df[columnas[1]].sum() / 3_600_000)
    total_persona_hora = 0.
    total_fuera = 0.
    ppd_persona = 0.
    pmv_persona = 0.
    temperatura_persona = 0.
    horas_zona_fuera = 0
    horas_zona_ocupadas = 0
    alguna_zona_fuera = np.zeros(len(df), dtype=bool)
    for zona in ZONAS:
        cols = {
            "occ": f"{zona}:People Occupant Count [](Hourly)",
            "pmv": f"{zona}:Zone Thermal Comfort Fanger Model PMV [](Hourly)",
            "ppd": f"{zona}:Zone Thermal Comfort Fanger Model PPD [%](Hourly)",
            "temp": f"{zona}:Zone Mean Air Temperature [C](Hourly)",
        }
        ausencia = [c for c in cols.values() if c not in df.columns]
        if ausencia:
            raise ValueError(f"Faltan columnas en {archivo.name}: {ausencia}")
        o = df[cols["occ"]].to_numpy(dtype=float)
        m = df[cols["pmv"]].to_numpy(dtype=float)
        p = df[cols["ppd"]].to_numpy(dtype=float)
        t = df[cols["temp"]].to_numpy(dtype=float)
        valido = (o > 1e-9) & np.isfinite(o) & np.isfinite(m) & np.isfinite(p) & np.isfinite(t)
        fuera = valido & ((m < -.5) | (m > .5))
        alguna_zona_fuera |= fuera
        horas_zona_fuera += int(fuera.sum())
        horas_zona_ocupadas += int(valido.sum())
        if np.any(valido):
            ov = o[valido]
            total_persona_hora += float(ov.sum())
            total_fuera += float(o[fuera].sum())
            ppd_persona += float((ov * p[valido]).sum())
            pmv_persona += float((ov * m[valido]).sum())
            temperatura_persona += float((ov * t[valido]).sum())
    if total_persona_hora <= 0:
        raise ValueError("No se hallaron horas ocupadas para evaluar confort")
    return {
        "energia_hvac_kwh": round(energia, 5),
        "energia_edificio_kwh": round(edificio, 5),
        "temperatura_interior_media_c": round(temperatura_persona / total_persona_hora, 5),
        "pmv_medio": round(pmv_persona / total_persona_hora, 5),
        "ppd_medio_pct": round(ppd_persona / total_persona_hora, 5),
        "horas_zona_ocupadas": horas_zona_ocupadas,
        "horas_zona_fuera_confort": horas_zona_fuera,
        "horas_edificio_fuera_confort": int(alguna_zona_fuera.sum()),
        "personas_hora_fuera_confort": round(total_fuera, 5),
        "fraccion_personas_hora_fuera": round(total_fuera / total_persona_hora, 7),
        "registros": len(df),
        "zonas_confort": len(ZONAS),
    }
