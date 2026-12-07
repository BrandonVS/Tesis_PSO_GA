# PSO y GA para optimización energética y confort térmico

El proyecto compara PSO y GA sobre un edificio Medium Office con tres escenarios de ocupación y clima de Quito. Cada propuesta modifica temperaturas de consigna y horarios HVAC en una copia del IDF. EnergyPlus 26.2 calcula energía y confort para evaluar esa propuesta.

## Requisitos

- EnergyPlus 26.2 instalado.
- Conda y Python 3.11.

Desde PowerShell, en la carpeta del proyecto:

```powershell
conda create -n tesis python=3.11 -y
conda activate tesis
python -m pip install -r requirements.txt
```

Si el entorno `tesis` ya existe, únicamente ejecuta `conda activate tesis`.

## Archivos

- `modelos/`: tres IDF de EnergyPlus 26.2.
- `clima/`: archivo meteorológico `quito.epw`.
- `dataset/`: resultados horarios de referencia de ocupación baja, normal y alta.
- `algoritmos/PSO.py` y `algoritmos/GA.py`: procedimientos de búsqueda.
- `core/`: límites, edición de IDF, ejecución de EnergyPlus, métricas y función objetivo.
- `optimizacion.py`: ejecución de pruebas y experimentos.
- `analizar_resultados.py`: resúmenes, estadísticas y curvas de convergencia.
- `resultados/`: registros de simulaciones y análisis.

## Función objetivo

Para cada escenario de ocupación se minimiza:

\[
F = w_E\frac{E_{HVAC}}{E_{HVAC,base}} + w_C\frac{D}{D_{base}}
\]

- `E_HVAC`: electricidad anual del HVAC en kWh.
- `D`: fracción de personas-hora ocupadas con PMV fuera del intervalo de -0,5 a +0,5.
- Los términos se normalizan respecto al mismo escenario sin optimizar. El caso base tiene `F = 1`.
- Ponderación principal: `50/50` (energía y confort).
- Sensibilidad: `70/30` y `30/70`.
- Una solución válida puede mejorar la energía y empeorar el confort, o viceversa. El criterio para elegir la mejor es el **menor F**, y el ahorro y el disconfort se informan por separado. `factible=True` indica que el candidato cumple los límites de control y produjo métricas utilizables; no equivale a un nivel de confort garantizado.
- PMV y PPD se registran para interpretar el confort; el indicador que entra en `F` es la fracción de personas-hora fuera de confort.

Las temperaturas de calefacción y refrigeración están acotadas a **18–21 °C** y **23–26 °C**, respectivamente. El inicio HVAC puede tomar valores de **06:00–09:00** y el fin de **17:00–22:00**. Se mantienen las restricciones operativas entre ambas consignas y la duración mínima del horario.

## Verificación sin EnergyPlus

```powershell
python optimizacion.py --modo verificar --escenarios baja normal alta
python -m unittest discover -s tests -v
```

## Evaluar una propuesta

```powershell
python optimizacion.py --modo evaluar --escenarios normal --pesos 50/50 --calefaccion 20 --refrigeracion 24 --inicio 7 --fin 20 --energyplus "C:\EnergyPlusV26-2-0\energyplus.exe"
```

La prueba genera un IDF, ejecuta EnergyPlus y calcula `F` y las métricas de energía y confort. Los archivos de simulación se conservan en `resultados/evaluar/pesos_50_50/normal/test_semilla_0/`.

## Piloto

```powershell
python optimizacion.py --modo piloto --escenarios baja normal alta --pesos 50/50 --evaluaciones 8 --semillas 1 --poblacion 4 --energyplus "C:\EnergyPlusV26-2-0\energyplus.exe"
python analizar_resultados.py --modo piloto --pesos 50/50
```

## Experimento y análisis de sensibilidad

```powershell
python optimizacion.py --modo tesis --escenarios baja normal alta --pesos 50/50 --evaluaciones 24 --semillas 3 --poblacion 6 --energyplus "C:\EnergyPlusV26-2-0\energyplus.exe"
python analizar_resultados.py --modo tesis --pesos 50/50
```

Para realizar también los dos experimentos de sensibilidad, usa `--pesos 70/30 30/70`. Para ejecutar los tres conjuntamente, usa `--pesos todos`. Cada ponderación conduce una búsqueda independiente de PSO y GA y requiere nuevas evaluaciones. Una ejecución con tres ponderaciones puede requerir aproximadamente el triple del presupuesto de una ponderación.

El presupuesto `--evaluaciones` se aplica por algoritmo, escenario, semilla y ponderación. Por ejemplo, con tres escenarios, dos algoritmos, tres semillas, 24 evaluaciones y tres ponderaciones se programan **1296 evaluaciones de función objetivo**. La caché de cada ejecución evita simular dos veces configuraciones idénticas dentro de esa ejecución. Es recomendable comenzar por el piloto.

El diseño de la tesis propone como punto de partida 30 individuos, 50 iteraciones y 20 ejecuciones; el presupuesto puede ajustarse según el tiempo medido de EnergyPlus, documentando el valor finalmente utilizado.

Los resultados se guardan en carpetas separadas:

```text
resultados/
  piloto/
    pesos_50_50/
    pesos_70_30/
    pesos_30_70/
  tesis/
    pesos_50_50/
    pesos_70_30/
    pesos_30_70/
```

Cada carpeta de ponderación contiene escenarios, algoritmos y semillas; al ejecutar `analizar_resultados.py` se generan `resumen_mejores_por_semilla.csv`, `comparacion_estadistica.csv`, `diagnostico_fallos.csv` y `convergencia_<escenario>.png` **dentro de la carpeta correspondiente**. El analizador selecciona la mejor propuesta por `score` y presenta consumo, ahorro, disconfort, PMV, PPD, convergencia, estabilidad y tiempo.

Las carpetas antiguas de `resultados/` corresponden a un criterio de evaluación diferente y permanecen intactas. El nuevo analizador solo considera los registros con ponderación explícita; no mezcla las comparaciones.

El proyecto registra las semillas y los tiempos de simulación. Para comparaciones del tiempo computacional, ejecuta los algoritmos en condiciones de carga del equipo equivalentes y considera el efecto de la caché. Los valores de las ponderaciones y las restricciones deben documentarse en la tesis antes de interpretar los resultados.
