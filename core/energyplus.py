from __future__ import annotations
from pathlib import Path
import shutil
import subprocess
import time

def buscar_energyplus(opcion: str | None) -> Path:
    if opcion:
        e = Path(opcion)
        if e.exists():
            return e.resolve()
        hallado = shutil.which(opcion)
        if hallado:
            return Path(hallado)
        raise FileNotFoundError(f"No existe ejecutable EnergyPlus: {opcion}")
    hallado = shutil.which("energyplus")
    if hallado:
        return Path(hallado)
    for unidad in ("C:", "D:"):
        for nombre in ("EnergyPlusV26-2-0", "EnergyPlusV26-2-0-Windows"):
            exe = Path(f"{unidad}\\{nombre}\\energyplus.exe")
            if exe.exists():
                return exe
    raise FileNotFoundError(
        "No encontre energyplus.exe. Usa --energyplus C:\\EnergyPlusV26-2-0\\energyplus.exe"
    )

def simulacion(energyplus: Path, idf: Path, epw: Path, carpeta: Path, timeout: int):
    carpeta.mkdir(parents=True, exist_ok=True)
    cmd = [str(energyplus), "-w", str(epw.resolve()), "-d", str(carpeta.resolve()), "-r", str(idf.resolve())]
    t = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout,
            cwd=str(carpeta.resolve()),
        )
        tiempo = time.perf_counter() - t
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"EnergyPlus excedio el limite de {timeout}s") from exc
    err = carpeta / "eplusout.err"
    csv_path = carpeta / "eplusout.csv"
    errores = err.read_text(encoding="utf-8", errors="replace") if err.exists() else ""
    if proc.returncode != 0 or not csv_path.exists() or "Completed Successfully" not in errores:
        tail = "\n".join(errores.splitlines()[-16:])
        raise RuntimeError(f"EnergyPlus fallo. exit={proc.returncode}. {tail}\n{proc.stderr[-3000:]}")
    return csv_path, tiempo
