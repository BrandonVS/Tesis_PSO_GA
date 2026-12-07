from __future__ import annotations
import argparse
import sys
from core.configuracion import MODELOS, CSV_BASE, SCENARIOS, EPW, RESULTADOS, LIMITES
from core.control import Control, codificar, validar_control
from core.edicion_idf import generar_idf
from core.metricas import metricas_csv
from core.energyplus import buscar_energyplus
from core.evaluador import Evaluador
from core.objetivo import seleccionar_ponderaciones
from algoritmos.PSO import pso
from algoritmos.GA import ga


def main():
    parser = argparse.ArgumentParser(description="PSO vs GA - EnergyPlus 26.2 / Quito")
    parser.add_argument("--modo", choices=["verificar", "evaluar", "piloto", "tesis"], default="verificar")
    parser.add_argument("--escenarios", nargs="+", choices=SCENARIOS.keys(), default=["normal"])
    parser.add_argument("--pesos", nargs="+", default=["50/50"],
                        help="50/50, 70/30, 30/70 o todos")
    parser.add_argument("--energyplus", help="Ruta a energyplus.exe si no se detecta automaticamente")
    parser.add_argument("--evaluaciones", type=int, default=8)
    parser.add_argument("--semillas", type=int, default=1)
    parser.add_argument("--poblacion", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--conservar-simulaciones", action="store_true")
    parser.add_argument("--calefaccion", type=float, default=20.0)
    parser.add_argument("--refrigeracion", type=float, default=24.0)
    parser.add_argument("--inicio", type=int, default=6)
    parser.add_argument("--fin", type=int, default=22)
    args = parser.parse_args()

    try:
        pesos = seleccionar_ponderaciones(args.pesos)
    except ValueError as exc:
        parser.error(str(exc))
    if args.modo in ("piloto", "tesis") and (args.evaluaciones < args.poblacion or args.poblacion < 3):
        parser.error("--evaluaciones debe ser >= --poblacion y poblacion >= 3")
    if args.semillas < 1:
        parser.error("--semillas debe ser al menos 1")
    if args.modo == "evaluar" and (len(args.escenarios) != 1 or len(pesos) != 1):
        parser.error("--modo evaluar requiere un escenario y una ponderacion")

    for escenario in args.escenarios:
        modelo = MODELOS / SCENARIOS[escenario]
        if not modelo.exists():
            raise FileNotFoundError(modelo)
        if not CSV_BASE[escenario].exists():
            raise FileNotFoundError(CSV_BASE[escenario])
        print(f"BASE {escenario} = {metricas_csv(CSV_BASE[escenario])}")
    if not EPW.exists():
        raise FileNotFoundError(EPW)

    if args.modo == "verificar":
        ejemplo = RESULTADOS / "ejemplo_candidato.idf"
        generar_idf(MODELOS / SCENARIOS[args.escenarios[0]], ejemplo,
                    Control(20., 24., 6, 22))
        print(f"VERIFICACION OK. IDF de ejemplo creado: {ejemplo}")
        print(f"Rangos de busqueda: {LIMITES.tolist()}; ponderaciones: {pesos}")
        return

    energyplus = buscar_energyplus(args.energyplus)
    print(f"Ejecutable EnergyPlus: {energyplus}")
    if args.modo == "evaluar":
        control = Control(args.calefaccion, args.refrigeracion, args.inicio, args.fin)
        validar_control(control)
        e = Evaluador(args.escenarios[0], "test", 0, energyplus,
                      args.timeout, True, "evaluar", pesos[0])
        e.evaluar(codificar(control))
        if e.simulaciones == 0:
            raise RuntimeError("La evaluacion no termino exitosamente; revisa el archivo .err")
        return

    for ponderacion in pesos:
        for escenario in args.escenarios:
            for semilla in range(1, args.semillas + 1):
                for nombre, algoritmo in (("PSO", pso), ("GA", ga)):
                    evaluador = Evaluador(escenario, nombre, semilla, energyplus,
                                          args.timeout, args.conservar_simulaciones,
                                          args.modo, ponderacion)
                    algoritmo(evaluador, args.evaluaciones, semilla, args.poblacion)
                    print(f"TERMINADO {escenario} {nombre} pesos={ponderacion} seed={semilla}: "
                          f"{evaluador.evaluaciones} evaluaciones / "
                          f"{evaluador.simulaciones} simulaciones exitosas / "
                          f"mejor fitness {evaluador.best:.6f}")
    print(f"Resultados en {RESULTADOS}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
