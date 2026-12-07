from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from core.configuracion import LIMITES

@dataclass(frozen=True)
class Control:
    calefaccion: float
    refrigeracion: float
    inicio: int
    fin: int

    def nombre(self):
        return f"H{self.calefaccion:.1f}_C{self.refrigeracion:.1f}_I{self.inicio}_F{self.fin}"

def decodificar(vector) -> Control:
    v = np.clip(np.asarray(vector, dtype=float), 0, 1)
    x = LIMITES[:, 0] + v * (LIMITES[:, 1] - LIMITES[:, 0])
    h, c = round(float(x[0]), 1), round(float(x[1]), 1)
    inicio, fin = int(round(float(x[2]))), int(round(float(x[3])))
    if c - h < 1.0:
        raise ValueError("Las consignas deben tener al menos 1 C de separacion")
    return Control(h, c, inicio, fin)

def validar_control(c: Control):
    valores = (c.calefaccion, c.refrigeracion, c.inicio, c.fin)
    for i, valor in enumerate(valores):
        if not LIMITES[i, 0] <= valor <= LIMITES[i, 1]:
            raise ValueError(f"Parametro fuera de limites: {valor}; limite {LIMITES[i]}")
    if c.refrigeracion - c.calefaccion < 1.0:
        raise ValueError("La consigna de refrigeracion debe superar a calefaccion en 1 C")
    if c.fin - c.inicio < 8:
        raise ValueError("Ventana operativa demasiado corta")


def codificar(control: Control) -> np.ndarray:
    validar_control(control)
    valores = np.array([control.calefaccion, control.refrigeracion,
                        control.inicio, control.fin], dtype=float)
    return (valores - LIMITES[:, 0]) / (LIMITES[:, 1] - LIMITES[:, 0])
