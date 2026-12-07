from __future__ import annotations
from pathlib import Path
import re
from core.control import Control, validar_control

def _hallar_bloque(texto: str, tipo: str, nombre: str):
    lineas = texto.splitlines(keepends=True)
    inicio = 0
    coincidencias = []
    for i, linea in enumerate(lineas):
        limpio = linea.split("!", 1)[0].strip().casefold()
        if not limpio.startswith(tipo.casefold() + ","):
            inicio += len(linea)
            continue
        j = i
        fin = inicio
        partes = []
        while j < len(lineas):
            val = lineas[j].split("!", 1)[0]
            partes.append(val)
            fin += len(lineas[j])
            if ";" in val:
                break
            j += 1
        campos = re.split(r"[,;]", "".join(partes))
        if len(campos) > 1 and campos[1].strip().casefold() == nombre.casefold():
            coincidencias.append((inicio, fin, texto[inicio:fin]))
        inicio += len(linea)
    if len(coincidencias) != 1:
        raise ValueError(f"Se esperaba 1 objeto {tipo} '{nombre}'; hallados: {len(coincidencias)}")
    return coincidencias[0]

def _seccion_temperatura(tipo: str, control: Control, dia: str, ultimo: bool):
    inicio = control.inicio
    fin = control.fin if dia == "Weekdays" else control.fin - 4
    if fin <= inicio + 1:
        raise ValueError("El fin del sabado debe ser posterior al inicio")
    if tipo == "h":
        base, a, b, valor = 15.6, control.calefaccion - 2, control.calefaccion - 1, control.calefaccion
    else:
        base, a, b, valor = 26.7, control.refrigeracion + 1.5, control.refrigeracion + .7, control.refrigeracion
    intervalos = [(inicio - 2, base), (inicio - 1, a), (inicio, b), (fin, valor), (24, base)]
    lines = [f"    For: {dia},\n"]
    for k, (hora, temp) in enumerate(intervalos):
        signo = ";" if ultimo and k == len(intervalos) - 1 else ","
        lines.append(f"    Until: {hora:02d}:00,{temp:.2f}{signo}\n")
    return "".join(lines)

def _reemplazar_dias(texto: str, nombre: str, tipo: str, control: Control):
    ini, fin, objeto = _hallar_bloque(texto, "Schedule:Compact", nombre)
    lines = objeto.splitlines(keepends=True)
    for_tipo = re.compile(r"^\s*For\s*:?\s*([^,;!]+)", re.IGNORECASE)
    indices = [(i, for_tipo.match(l).group(1).strip()) for i, l in enumerate(lines) if for_tipo.match(l)]
    sectores = []
    for ix, (j, etiqueta) in enumerate(indices):
        next_j = indices[ix + 1][0] if ix + 1 < len(indices) else len(lines)
        sectores.append((j, next_j, etiqueta))
    reemplazos = 0
    for j, next_j, etiqueta in reversed(sectores):
        # Solo reemplazamos dias operativos, no dias de dimensionamiento.
        if etiqueta.casefold() in ("weekdays", "saturday"):
            lines[j:next_j] = [_seccion_temperatura(tipo, control, etiqueta.capitalize(), next_j == len(lines))]
            reemplazos += 1
    if reemplazos != 2:
        raise ValueError(f"{nombre}: esperados Weekdays y Saturday, hallados {reemplazos}")
    nuevo = "".join(lines)
    return texto[:ini] + nuevo + texto[fin:]

def _reemplazar_hvac(texto: str, control: Control):
    nombre = "HVACOperationSchd"
    ini, fin, _ = _hallar_bloque(texto, "Schedule:Compact", nombre)
    sabado_fin = control.fin - 4
    nuevo = f"""  Schedule:Compact,
    HVACOperationSchd,
    on/off,
    Through: 12/31,
    For: SummerDesignDay,
    Until: 06:00,0,
    Until: 22:00,1,
    Until: 24:00,0,
    For: WinterDesignDay,
    Until: 06:00,0,
    Until: 18:00,1,
    Until: 24:00,0,
    For: Weekdays,
    Until: {control.inicio:02d}:00,0,
    Until: {control.fin:02d}:00,1,
    Until: 24:00,0,
    For: Saturday,
    Until: {control.inicio:02d}:00,0,
    Until: {sabado_fin:02d}:00,1,
    Until: 24:00,0,
    For: Sunday Holidays AllOtherDays,
    Until: 24:00,0;
"""
    return texto[:ini] + nuevo + texto[fin:]

def generar_idf(modelo: Path, destino: Path, control: Control):
    validar_control(control)
    texto = modelo.read_text(encoding="utf-8-sig", errors="replace")
    if not re.search(r"(?im)^\s*Version\s*,\s*26\.2\s*;", texto):
        raise ValueError(f"Modelo no preparado para EnergyPlus 26.2: {modelo}")
    # Especificamente las cuatro agendas usadas por los 15 termostatos.
    for nombre, tipo in [
        ("HTGSETP_SCH_YES_OPTIMUM", "h"),
        ("HTGSETP_SCH_YES_OPTIMUM_w_SB", "h"),
        ("CLGSETP_SCH_YES_OPTIMUM", "c"),
        ("CLGSETP_SCH_YES_OPTIMUM_w_SB", "c"),
    ]:
        texto = _reemplazar_dias(texto, nombre, tipo, control)
    texto = _reemplazar_hvac(texto, control)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        f"! TESIS: candidato {control.nombre()} / generado automaticamente.\n" + texto,
        encoding="utf-8",
    )
