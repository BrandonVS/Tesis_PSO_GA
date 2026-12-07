from __future__ import annotations
import numpy as np
from core.evaluador import Evaluador

def pso(e: Evaluador, presupuesto: int, semilla: int, poblacion: int = 4):
    rng = np.random.default_rng(semilla)
    x = rng.random((poblacion, 4))
    x[0] = [2/3, 1/3, 0, 1]
    v = rng.uniform(-.1, .1, (poblacion, 4))
    pb = x.copy()
    pb_score = np.full(poblacion, np.inf)
    gb = x[0].copy()
    gb_score = float("inf")
    cuenta = 0
    while cuenta < presupuesto:
        for i in range(poblacion):
            if cuenta >= presupuesto:
                break
            score = e.evaluar(x[i]); cuenta += 1
            if score < pb_score[i]:
                pb_score[i], pb[i] = score, x[i].copy()
            if score < gb_score:
                gb_score, gb = score, x[i].copy()
        if cuenta >= presupuesto:
            break
        r1, r2 = rng.random((2, poblacion, 4))
        v = .7 * v + 1.4 * r1 * (pb - x) + 1.4 * r2 * (gb - x)
        v = np.clip(v, -.25, .25)
        x = np.clip(x + v, 0, 1)
    return gb_score
