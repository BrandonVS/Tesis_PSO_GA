from __future__ import annotations
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from algoritmos.PSO import pso
from algoritmos.GA import ga
from core.configuracion import CSV_BASE, MODELOS, SCENARIOS, EPW, ZONAS
from core.control import Control, decodificar, validar_control, codificar
from core.edicion_idf import generar_idf, _hallar_bloque
from core.metricas import metricas_csv
from core.evaluador import Evaluador
from core.objetivo import componentes_objetivo, seleccionar_ponderaciones
import analizar_resultados


class TestArquitectura(unittest.TestCase):
    def test_fuentes_preservadas_y_nombradas(self):
        self.assertTrue(EPW.is_file())
        self.assertEqual(set(SCENARIOS), {"baja", "normal", "alta"})
        for escenario, nombre in SCENARIOS.items():
            self.assertTrue((MODELOS / nombre).is_file())
            self.assertEqual(nombre, f"Quito_Ocupacion_{escenario.capitalize()}.idf")
            self.assertTrue(CSV_BASE[escenario].is_file())
            self.assertEqual(CSV_BASE[escenario].stem, Path(nombre).stem)

    def test_metricas_base_reales(self):
        expected = {"baja": 35467.16078, "normal": 43027.50668, "alta": 51712.0628}
        for esc, kwh in expected.items():
            with self.subTest(escenario=esc):
                m = metricas_csv(CSV_BASE[esc])
                self.assertEqual(m["registros"], 8760)
                self.assertEqual(m["zonas_confort"], 15)
                self.assertAlmostEqual(m["energia_hvac_kwh"], kwh, places=3)

    def test_variables_y_edicion_sin_mutar_original(self):
        modelo = MODELOS / SCENARIOS["normal"]
        original = hashlib.sha256(modelo.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            temporal=Path(tmp)
            generado=[]
            for i, c in enumerate((Control(19., 26., 8, 19),Control(21.,23.,9,18))):
                path=temporal/f"candidato_{i}.idf"
                generar_idf(modelo, path, c)
                generado.append(path.read_bytes())
                t=path.read_text('utf-8')
                self.assertIn('Version,26.2;',t)
                for name in ('HTGSETP_SCH_YES_OPTIMUM',
                             'HTGSETP_SCH_YES_OPTIMUM_w_SB',
                             'CLGSETP_SCH_YES_OPTIMUM',
                             'CLGSETP_SCH_YES_OPTIMUM_w_SB',
                             'HVACOperationSchd'):
                    _,_,block=_hallar_bloque(t,'Schedule:Compact',name)
                    self.assertIn('For: Weekdays',block)
                    self.assertIn('For: Saturday',block)
                _,_,b=_hallar_bloque(t,'Schedule:Compact','HVACOperationSchd')
                self.assertIn(f'Until: {c.inicio:02d}:00,0',b)
                self.assertIn(f'Until: {c.fin:02d}:00,1',b)
            self.assertNotEqual(*generado)
        self.assertEqual(hashlib.sha256(modelo.read_bytes()).hexdigest(),original)

    def test_control(self):
        v=np.array([2/3, 1/3, 0, 1])
        c=decodificar(v)
        self.assertEqual(c,Control(20.0,24.0,6,22))
        validar_control(c)
        with self.assertRaises(ValueError):
            validar_control(Control(21.0, 22.0, 6, 22))

    def test_objetivo_ponderado(self):
        base = metricas_csv(CSV_BASE["normal"])
        m = dict(base)
        m["energia_hvac_kwh"] *= .8
        m["fraccion_personas_hora_fuera"] *= 1.1
        self.assertEqual(seleccionar_ponderaciones(["todos"]), ["50/50", "70/30", "30/70"])
        self.assertAlmostEqual(componentes_objetivo(m, base, "50/50")["score"], .95)
        self.assertAlmostEqual(componentes_objetivo(m, base, "70/30")["score"], .89)
        self.assertAlmostEqual(componentes_objetivo(m, base, "30/70")["score"], 1.01)
        with self.assertRaises(ValueError):
            seleccionar_ponderaciones(["35/65"])

    def test_codificar_control(self):
        for c in (Control(18., 26., 8, 19), Control(21., 23., 6, 22)):
            self.assertEqual(decodificar(codificar(c)), c)
        with self.assertRaises(ValueError):
            validar_control(Control(21.5, 24., 7, 19))
        with self.assertRaises(ValueError):
            validar_control(Control(20., 26.5, 7, 19))

    def test_seleccion_por_objetivo_no_por_energia(self):
        import json
        base = metricas_csv(CSV_BASE["normal"])
        a = dict(base)
        a["energia_hvac_kwh"] = base["energia_hvac_kwh"] * .8
        a["fraccion_personas_hora_fuera"] = base["fraccion_personas_hora_fuera"] * 1.2
        b = dict(base)
        b["energia_hvac_kwh"] = base["energia_hvac_kwh"] * 1.02
        b["fraccion_personas_hora_fuera"] = base["fraccion_personas_hora_fuera"] * .7
        self.assertGreater(componentes_objetivo(a, base, "50/50")["score"],
                           componentes_objetivo(b, base, "50/50")["score"])
        with tempfile.TemporaryDirectory() as temp:
            destino = Path(temp)
            contador = [0]
            def simular(exe, idf, epw, carpeta, timeout):
                contador[0] += 1
                return Path(f"ejemplo_{contador[0]}"), 0.01
            def metricas(archivo):
                if archivo == CSV_BASE["normal"]:
                    return base
                return a if archivo.name == "ejemplo_1" else b
            with patch('core.evaluador.RESULTADOS', destino), \
                 patch('core.evaluador.simulacion', side_effect=simular), \
                 patch('core.evaluador.metricas_csv', side_effect=metricas):
                ev = Evaluador('normal', 'PSO', 99, Path('motor'), ponderacion='50/50')
                score1 = ev.evaluar(codificar(Control(19., 25., 7, 20)))
                score2 = ev.evaluar(codificar(Control(20., 24., 6, 22)))
                self.assertLess(score2, score1)
                resumen = json.loads((ev.carpeta / 'mejor_resultado.json').read_text(encoding='utf-8'))
                self.assertEqual(resumen['control']['calefaccion'], 20.0)
                self.assertAlmostEqual(resumen['score'], score2)

    def test_ambos_algoritmos_y_analisis_sin_motor(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            def fake_simulacion(exe,idf,epw,carpeta,timeout):
                self.assertTrue(idf.exists())
                self.assertTrue(epw.exists())
                return CSV_BASE['normal'],0.001
            with patch('core.evaluador.RESULTADOS',root), \
                 patch('core.evaluador.simulacion',side_effect=fake_simulacion), \
                 patch.object(analizar_resultados,'RESULTADOS',root):
                for name, algoritmo in [('PSO',pso),('GA',ga)]:
                    ev=Evaluador('normal',name,1,Path('energyplus_simulado'),etapa='piloto')
                    algoritmo(ev,6,1,poblacion=3)
                    self.assertEqual(ev.evaluaciones,6)
                    self.assertGreaterEqual(ev.simulaciones,1)
                    self.assertTrue((ev.carpeta/'mejor_factible.json').exists())
                analizar_resultados.analizar(sorted((root/'piloto'/'pesos_50_50').glob('*/*/evaluaciones.csv')),
                                           root/'piloto'/'pesos_50_50', 'piloto', '50/50')
                tabla=pd.read_csv(root/'piloto'/'pesos_50_50'/'resumen_mejores_por_semilla.csv')
                self.assertEqual(set(tabla['algoritmo']),{'PSO','GA'})
                self.assertTrue(np.isfinite(tabla['mejor_pmv']).all())
                self.assertTrue((tabla['ahorro_hvac_pct'].abs()<1e-4).all())
                estadisticas=pd.read_csv(root/'piloto'/'pesos_50_50'/'comparacion_estadistica.csv')
                self.assertEqual(len(estadisticas),2)


if __name__=='__main__':
    unittest.main()
