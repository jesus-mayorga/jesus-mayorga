import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory

from proyectos import Proyecto, generar_svg, guardar, leer_proyectos


class PruebasProyectos(unittest.TestCase):
    def test_sin_proyectos(self):
        svg = generar_svg([])
        self.assertEqual(leer_proyectos(svg), [])
        self.assertEqual(ET.fromstring(svg).get("viewBox"), "0 0 1000 150")

    def test_orden_estados_y_caracteres_especiales(self):
        proyectos = [
            Proyecto("Diseño & <código>", "active", 0, "Versión 1"),
            Proyecto("Proyecto B", "second", 30, "Pruebas"),
            Proyecto("Proyecto C", "paused", 100, ""),
        ]
        svg = generar_svg(proyectos)
        self.assertEqual(leer_proyectos(svg), proyectos)
        self.assertEqual(ET.fromstring(svg).get("viewBox"), "0 0 1000 270")
        self.assertIn(b"&amp; &lt;", svg)
        self.assertIn(b"SECOND PRIORITY", svg)
        self.assertIn(b"translate(0 80)", svg)

    def test_progreso(self):
        for porcentaje, final in [(0, None), (1, "5.9"), (30, "56.5"), (100, "189.5")]:
            with self.subTest(porcentaje=porcentaje):
                svg = generar_svg([Proyecto("A", "active", porcentaje, "")])
                barra = ET.fromstring(svg).find(".//{*}path[@class='done']")
                if final is None:
                    self.assertIsNone(barra)
                else:
                    self.assertEqual(barra.get("d"), f"M4.5 0H{final}")

    def test_textos_largos_reservan_espacio_para_la_fila_siguiente(self):
        proyectos = [
            Proyecto("A" * 22, "active", 1, "B" * 29),
            Proyecto("C", "paused", 50, ""),
        ]
        svg = generar_svg(proyectos)
        self.assertIn(b"translate(0 80)", svg)
        self.assertEqual(ET.fromstring(svg).get("viewBox"), "0 0 1000 270")
        self.assertEqual(leer_proyectos(svg), proyectos)

    def test_datos_invalidos(self):
        for nombre, estado, progreso in [
            (" ", "active", 5), ("A", "x", 5), ("A", "second", -1),
            ("A", "paused", 101), ("A", "active", 0.5),
        ]:
            with self.assertRaises(ValueError):
                Proyecto(nombre, estado, progreso, "")
        with self.assertRaises(ValueError):
            leer_proyectos(b"<svg/>")

    def test_no_sobrescribe_cambios_externos(self):
        with TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "proyectos.svg"
            original = generar_svg([])
            ruta.write_bytes(original)
            proyectos = [Proyecto("App", "active", 43, "Pruebas")]
            guardar(ruta, proyectos, original)
            with self.assertRaises(ValueError):
                guardar(ruta, [], original)
            self.assertEqual(leer_proyectos(ruta.read_bytes()), proyectos)
