from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from core.configuracion import CSV_BASE, RESULTADOS
from core.metricas import metricas_csv
from core.objetivo import seleccionar_ponderaciones, carpeta_ponderacion


NUMERICAS = (
    "score", "energia_hvac_kwh", "energia_edificio_kwh", "pmv_medio", "ppd_medio_pct",
    "fraccion_personas_hora_fuera", "horas_zona_fuera_confort",
    "horas_edificio_fuera_confort", "temperatura_interior_media_c",
    "duracion_s", "duracion_energyplus_s", "energia_normalizada",
    "disconfort_normalizado", "peso_energia", "peso_confort",
)


def analizar(archivos: list[Path], destino: Path, etapa: str, ponderacion: str):
    destino.mkdir(parents=True, exist_ok=True)
    df = pd.concat([pd.read_csv(a) for a in archivos], ignore_index=True)
    if df.empty:
        raise ValueError("Los CSV de experimentos no tienen evaluaciones")
    if not (df["ponderacion"].astype(str) == ponderacion).all():
        raise ValueError("Se encontraron ponderaciones distintas dentro del experimento")
    for campo in NUMERICAS:
        df[campo] = pd.to_numeric(df[campo], errors="coerce")
    for campo in ("factible", "cache", "simulacion_exitosa"):
        df[campo] = df[campo].astype(str).str.lower().eq("true")
    df["semilla"] = pd.to_numeric(df["semilla"], errors="raise").astype(int)
    df["evaluacion"] = pd.to_numeric(df["evaluacion"], errors="raise").astype(int)

    baselines = {esc: metricas_csv(CSV_BASE[esc]) for esc in df["escenario"].unique()}
    registros = []
    for (esc, alg, seed), x in df.groupby(["escenario", "algoritmo", "semilla"], sort=True):
        x = x.sort_values("evaluacion")
        validas = x[x["simulacion_exitosa"] & x["factible"] &
                    x["score"].notna() & (x["score"] < 1e8)]
        exitosas = x[x["simulacion_exitosa"]]
        bas = baselines[esc]
        datos = {
            "ponderacion": ponderacion,
            "escenario": esc, "algoritmo": alg, "semilla": seed,
            "evaluaciones": len(x),
            "simulaciones_energyplus": int((x["simulacion_exitosa"] & ~x["cache"]).sum()),
            "evaluaciones_en_cache": int(x["cache"].sum()),
            "evaluaciones_fallidas": int((~x["simulacion_exitosa"]).sum()),
            "evaluaciones_factibles": len(validas),
            "duracion_total_s": round(float(x["duracion_s"].fillna(0).sum()), 3),
            "duracion_energyplus_s": round(float(x["duracion_energyplus_s"].fillna(0).sum()), 3),
            "energia_hvac_base_kwh": bas["energia_hvac_kwh"],
            "energia_edificio_base_kwh": bas["energia_edificio_kwh"],
            "disconfort_base": bas["fraccion_personas_hora_fuera"],
        }
        if len(validas):
            mejor = validas.loc[validas["score"].idxmin()]
            datos["estado"] = "factible"
        elif len(exitosas):
            mejor = exitosas.loc[exitosas["score"].idxmin()]
            datos["estado"] = "SIN SOLUCION FACTIBLE"
        else:
            datos["estado"] = "SIN SIMULACIONES EXITOSAS"
            registros.append(datos)
            continue
        datos.update({
            "evaluacion_mejor": int(mejor["evaluacion"]),
            "mejor_score": mejor["score"],
            "mejor_energia_normalizada": mejor["energia_normalizada"],
            "mejor_disconfort_normalizado": mejor["disconfort_normalizado"],
            "mejor_energia_hvac_kwh": mejor["energia_hvac_kwh"],
            "mejor_energia_edificio_kwh": mejor["energia_edificio_kwh"],
            "ahorro_hvac_pct": 100 * (1 - mejor["energia_hvac_kwh"] / bas["energia_hvac_kwh"]),
            "ahorro_edificio_pct": 100 * (1 - mejor["energia_edificio_kwh"] / bas["energia_edificio_kwh"]),
            "mejor_pmv": mejor["pmv_medio"],
            "mejor_ppd_pct": mejor["ppd_medio_pct"],
            "mejor_temperatura_interior_c": mejor["temperatura_interior_media_c"],
            "mejor_horas_zona_fuera_confort": mejor["horas_zona_fuera_confort"],
            "mejor_horas_edificio_fuera_confort": mejor["horas_edificio_fuera_confort"],
            "mejor_fraccion_personas_hora_fuera": mejor["fraccion_personas_hora_fuera"],
            "cambio_disconfort_pp": 100 * (mejor["fraccion_personas_hora_fuera"] - bas["fraccion_personas_hora_fuera"]),
            "cambio_ppd_pp": mejor["ppd_medio_pct"] - bas["ppd_medio_pct"],
            "calefaccion_c": mejor["calefaccion_c"],
            "refrigeracion_c": mejor["refrigeracion_c"],
            "inicio_h": mejor["inicio_h"], "fin_h": mejor["fin_h"],
            "tiempo_hasta_mejor_s": float(x.loc[x["evaluacion"] <= mejor["evaluacion"],
                                              "duracion_s"].fillna(0).sum()),
        })
        registros.append(datos)
    tabla = pd.DataFrame(registros)
    tabla.to_csv(destino / "resumen_mejores_por_semilla.csv", index=False, encoding="utf-8-sig")
    print(f"\nAnalizando {etapa} {ponderacion}. Resumen por semilla: {destino / 'resumen_mejores_por_semilla.csv'}")
    print(tabla.to_string(index=False))

    grupos = []
    for (esc, alg), sub in tabla.groupby(["escenario", "algoritmo"], sort=True):
        ok = sub[sub["estado"] == "factible"]
        grupos.append({
            "ponderacion": ponderacion,
            "escenario": esc, "algoritmo": alg,
            "semillas_totales": len(sub),
            "semillas_factibles": len(ok),
            "tasa_factibilidad": len(ok) / len(sub),
            "mejor_score": ok["mejor_score"].min() if len(ok) else np.nan,
            "score_medio": ok["mejor_score"].mean() if len(ok) else np.nan,
            "score_mediana": ok["mejor_score"].median() if len(ok) else np.nan,
            "score_desviacion": ok["mejor_score"].std() if len(ok) > 1 else np.nan,
            "energia_media_factibles_kwh": ok["mejor_energia_hvac_kwh"].mean() if len(ok) else np.nan,
            "energia_desviacion_factibles_kwh": ok["mejor_energia_hvac_kwh"].std() if len(ok) > 1 else np.nan,
            "ahorro_medio_hvac_pct": ok["ahorro_hvac_pct"].mean() if len(ok) else np.nan,
            "ahorro_medio_edificio_pct": ok["ahorro_edificio_pct"].mean() if len(ok) else np.nan,
            "disconfort_medio": ok["mejor_fraccion_personas_hora_fuera"].mean() if len(ok) else np.nan,
            "ppd_medio_pct": ok["mejor_ppd_pct"].mean() if len(ok) else np.nan,
            "tiempo_medio_total_s": sub["duracion_total_s"].mean(),
            "tiempo_medio_hasta_mejor_s": ok["tiempo_hasta_mejor_s"].mean() if len(ok) else np.nan,
            "evaluaciones_medias_hasta_mejor": ok["evaluacion_mejor"].mean() if len(ok) else np.nan,
            "simulaciones_medias_energyplus": sub["simulaciones_energyplus"].mean(),
            "evaluaciones_fallidas_totales": int(sub["evaluaciones_fallidas"].sum()),
            "tasa_exito_evaluaciones": float((sub["evaluaciones"] - sub["evaluaciones_fallidas"]).sum() /
                                                   sub["evaluaciones"].sum()),
            "tasa_factibilidad_evaluaciones": float(sub["evaluaciones_factibles"].sum() /
                                                       sub["evaluaciones"].sum()),
        })
    comparacion = pd.DataFrame(grupos)
    comparacion.to_csv(destino / "comparacion_estadistica.csv", index=False, encoding="utf-8-sig")
    print("\nCOMPARACION POR ALGORITMO\n", comparacion.to_string(index=False))

    fallos = df.loc[~df["simulacion_exitosa"], [
        "escenario", "algoritmo", "semilla", "evaluacion", "calefaccion_c",
        "refrigeracion_c", "inicio_h", "fin_h", "duracion_s", "error"
    ]].copy()
    fallos.to_csv(destino / "diagnostico_fallos.csv", index=False, encoding="utf-8-sig")
    print(f"\nFALLOS: {len(fallos)} evaluaciones fallidas")

    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("Sin matplotlib: se generaron los CSV, pero no graficas")
        return
    for esc, x in df.groupby("escenario"):
        fig, ax = plt.subplots(figsize=(9, 5))
        hay_solucion = False
        for (alg, seed), g in x.groupby(["algoritmo", "semilla"]):
            g = g.sort_values("evaluacion")
            valida = g["simulacion_exitosa"] & g["factible"] & g["score"].notna() & (g["score"] < 1e8)
            scores_validos = np.where(valida.to_numpy(), g["score"].to_numpy(dtype=float), np.inf)
            acumulado = np.minimum.accumulate(scores_validos)
            acumulado = np.where(np.isfinite(acumulado), acumulado, np.nan)
            n_fallos = int((~g["simulacion_exitosa"]).sum())
            n_no_factibles = int((g["simulacion_exitosa"] & ~g["factible"]).sum())
            etiqueta = f"{alg}, semilla {seed} ({n_fallos} fallos, {n_no_factibles} no factibles)"
            if np.isfinite(acumulado).any():
                hay_solucion = True
                ax.plot(g["evaluacion"], acumulado, marker="o", ms=3, label=etiqueta)
            else:
                ax.plot([], [], label=etiqueta + " - SIN SOLUCION FACTIBLE")
        ax.axhline(1., color="gray", linestyle="--", linewidth=1.,
                   label="Referencia base (F = 1)")
        if not hay_solucion:
            ax.text(.5, .5, "Sin soluciones factibles", transform=ax.transAxes,
                    ha="center", va="center")
        ax.set_title(f"Convergencia de la funcion objetivo: {esc} ({ponderacion})")
        ax.set_xlabel("Numero de evaluacion (incluye cache)")
        ax.set_ylabel("Funcion objetivo ponderada F (menor es mejor)")
        ax.legend(fontsize=8)
        ax.grid(True, alpha=.3)
        fig.tight_layout()
        fig.savefig(destino / f"convergencia_{esc}.png", dpi=150)
        plt.close(fig)
    print("Graficas en", destino)


def main():
    parser = argparse.ArgumentParser(description="Analisis comparativo PSO y GA por ponderacion")
    parser.add_argument("--modo", choices=["auto", "piloto", "tesis"], default="auto")
    parser.add_argument("--pesos", nargs="+", default=["todos"],
                        help="50/50, 70/30, 30/70 o todos")
    args = parser.parse_args()
    try:
        pesos = seleccionar_ponderaciones(args.pesos)
    except ValueError as exc:
        parser.error(str(exc))
    encontrados = 0
    for ponderacion in pesos:
        nombre = carpeta_ponderacion(ponderacion)
        etapas = ("tesis", "piloto") if args.modo == "auto" else (args.modo,)
        for etapa in etapas:
            destino = RESULTADOS / etapa / nombre
            archivos = sorted(destino.glob("*/*/evaluaciones.csv"))
            if archivos:
                analizar(archivos, destino, etapa, ponderacion)
                encontrados += 1
                break
    if not encontrados:
        print("No hay resultados ponderados. Ejecuta optimizacion.py --modo piloto --pesos 50/50")


if __name__ == "__main__":
    main()
