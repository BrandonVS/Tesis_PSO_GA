from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Mapping, Sequence


def guardar_json(ruta: Path, datos: Any) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")


def crear_csv(ruta: Path, columnas: Sequence[str]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", newline="", encoding="utf-8-sig") as fd:
        csv.DictWriter(fd, fieldnames=columnas).writeheader()


def agregar_fila_csv(ruta: Path, columnas: Sequence[str], fila: Mapping[str, Any]) -> None:
    with ruta.open("a", newline="", encoding="utf-8-sig") as fd:
        csv.DictWriter(fd, fieldnames=columnas).writerow(fila)
