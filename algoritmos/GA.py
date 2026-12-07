from __future__ import annotations
import numpy as np
from core.evaluador import Evaluador


def ga(e: Evaluador, presupuesto: int, semilla: int, poblacion: int = 4):
    rng = np.random.default_rng(semilla)
    x = rng.random((poblacion, 4))
    x[0] = [2/3, 1/3, 0, 1]
    scores = np.full(poblacion, np.inf)
    cuenta = 0
    mejor_vector = x[0].copy()
    mejor_score = float("inf")

    for i in range(poblacion):
        if cuenta >= presupuesto:
            break
        scores[i] = e.evaluar(x[i])
        cuenta += 1
        if scores[i] < mejor_score:
            mejor_vector, mejor_score = x[i].copy(), float(scores[i])

    while cuenta < presupuesto:
        nuevos = [mejor_vector.copy()]
        while len(nuevos) < poblacion:
            a, b = rng.integers(0, poblacion, 2)
            p1 = x[a] if scores[a] <= scores[b] else x[b]
            a, b = rng.integers(0, poblacion, 2)
            p2 = x[a] if scores[a] <= scores[b] else x[b]
            alpha = rng.random(4)
            hijo = alpha * p1 + (1 - alpha) * p2
            mask = rng.random(4) < .3
            hijo[mask] += rng.normal(0, .12, mask.sum())
            nuevos.append(np.clip(hijo, 0, 1))
        x = np.asarray(nuevos)
        scores = np.full(poblacion, np.inf)
        scores[0] = mejor_score
        for i in range(1, poblacion):
            if cuenta >= presupuesto:
                break
            scores[i] = e.evaluar(x[i])
            cuenta += 1
            if scores[i] < mejor_score:
                mejor_vector, mejor_score = x[i].copy(), float(scores[i])
    return mejor_score
