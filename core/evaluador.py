from __future__ import annotations
from dataclasses import asdict
from pathlib import Path
import shutil
import time
from Common.Functions import guardar_json, crear_csv, agregar_fila_csv
from core.configuracion import MODELOS, CSV_BASE, SCENARIOS, EPW, RESULTADOS, CAMPOS_REGISTRO
from core.control import Control, decodificar, validar_control
from core.edicion_idf import generar_idf
from core.metricas import metricas_csv
from core.energyplus import simulacion
from core.objetivo import componentes_objetivo, carpeta_ponderacion


class Evaluador:
    def __init__(self, escenario: str, algoritmo: str, semilla: int,
                 energyplus: Path, limite_s: int = 300, conservar: bool = False,
                 etapa: str = "piloto", ponderacion: str = "50/50"):
        self.escenario = escenario
        self.algoritmo = algoritmo
        self.semilla = semilla
        self.ponderacion = ponderacion
        self.energyplus = energyplus
        self.limite_s = limite_s
        self.conservar = conservar
        self.carpeta = (RESULTADOS / etapa / carpeta_ponderacion(ponderacion) / escenario /
                        f"{algoritmo}_semilla_{semilla}")
        self.carpeta.mkdir(parents=True, exist_ok=True)
        if (self.carpeta / "evaluaciones.csv").exists():
            raise FileExistsError(
                f"Ya existen datos en {self.carpeta}; cambia la semilla o respalda esa carpeta"
            )
        self.modelo = MODELOS / SCENARIOS[escenario]
        self.baseline = metricas_csv(CSV_BASE[escenario])
        self.cache: dict[Control, dict] = {}
        self.best = float("inf")
        self.evaluaciones = 0
        self.simulaciones = 0
        self.log = self.carpeta / "evaluaciones.csv"
        crear_csv(self.log, CAMPOS_REGISTRO)

    def evaluar(self, vector) -> float:
        inicio_evaluacion = time.perf_counter()
        self.evaluaciones += 1
        n = self.evaluaciones
        try:
            control = decodificar(vector)
            validar_control(control)
        except Exception as exc:
            self._guardar(None, n, None, None, 1e9, False, False, False,
                          time.perf_counter() - inicio_evaluacion, 0., str(exc))
            return 1e9

        cache = control in self.cache
        duracion_motor = 0.
        if cache:
            info = self.cache[control]
        else:
            carpeta = self.carpeta / f"eval_{n:04d}"
            idf = carpeta / "modelo.idf"
            metricas, tiempo, exito, error = None, 0., False, ""
            try:
                generar_idf(self.modelo, idf, control)
                archivo, tiempo = simulacion(self.energyplus, idf, EPW, carpeta, self.limite_s)
                metricas = metricas_csv(archivo)
                exito = True
                self.simulaciones += 1
            except Exception as exc:
                error = str(exc)
            info = {"metricas": metricas, "tiempo": tiempo, "exito": exito, "error": error}
            self.cache[control] = info
            duracion_motor = tiempo
            if not self.conservar and exito:
                shutil.rmtree(carpeta, ignore_errors=True)

        componentes = None
        score, factible = 1e9, False
        if info["exito"]:
            try:
                componentes = componentes_objetivo(info["metricas"], self.baseline,
                                                   self.ponderacion)
                score, factible = float(componentes["score"]), True
            except Exception as exc:
                info["error"] = str(exc)

        if factible and score < self.best:
            self.best = score
            destino = self.carpeta / "mejor_idf.idf"
            generar_idf(self.modelo, destino, control)
            shutil.copyfile(destino, self.carpeta / "mejor_factible.idf")
            resumen = {
                "control": asdict(control), "score": score, "factible": factible,
                "ponderacion": self.ponderacion, "componentes": componentes,
                "metricas": info["metricas"], "referencia": self.baseline,
            }
            guardar_json(self.carpeta / "mejor_resultado.json", resumen)
            guardar_json(self.carpeta / "mejor_factible.json", resumen)

        duracion_total = time.perf_counter() - inicio_evaluacion
        self._guardar(control, n, info.get("metricas"), componentes, score, factible,
                      cache, info["exito"], duracion_total, duracion_motor, info["error"])
        print(f"{self.escenario:6} {self.algoritmo:3} pesos={self.ponderacion:5} "
              f"seed={self.semilla} eval={n:03} {control.nombre():23} "
              f"fitness={score:.5f} factible={factible} "
              f"{'[cache]' if cache else ''}", flush=True)
        return float(score)

    def _guardar(self, c, n, m, componentes, score, factible, cache,
                 exito, tiempo, tiempo_energyplus, error):
        reg = {
            "escenario": self.escenario, "algoritmo": self.algoritmo,
            "semilla": self.semilla, "evaluacion": n,
            "calefaccion_c": c.calefaccion if c else "",
            "refrigeracion_c": c.refrigeracion if c else "",
            "inicio_h": c.inicio if c else "", "fin_h": c.fin if c else "",
            "ponderacion": self.ponderacion,
            "peso_energia": componentes["peso_energia"] if componentes else "",
            "peso_confort": componentes["peso_confort"] if componentes else "",
            "energia_normalizada": componentes["energia_normalizada"] if componentes else "",
            "disconfort_normalizado": componentes["disconfort_normalizado"] if componentes else "",
            "score": score, "factible": factible, "cache": cache,
            "simulacion_exitosa": exito,
            "duracion_s": round(tiempo, 5),
            "duracion_energyplus_s": round(tiempo_energyplus, 5),
            "error": error[:500],
        }
        for k in ("energia_hvac_kwh", "energia_edificio_kwh", "temperatura_interior_media_c",
                  "pmv_medio", "ppd_medio_pct", "horas_zona_ocupadas", "horas_zona_fuera_confort",
                  "horas_edificio_fuera_confort", "personas_hora_fuera_confort",
                  "fraccion_personas_hora_fuera"):
            reg[k] = m[k] if m else ""
        agregar_fila_csv(self.log, CAMPOS_REGISTRO, reg)
