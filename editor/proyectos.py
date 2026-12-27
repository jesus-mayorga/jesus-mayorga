"""Lectura y generación del SVG de proyectos del perfil."""

import json
import textwrap
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from string import Template
from tempfile import NamedTemporaryFile
from xml.sax.saxutils import escape

EDITOR = Path(__file__).resolve().parent
SVG = EDITOR.parent / "working-on-projects.svg"
ESTADOS = {"active": "ACTIVE", "second": "SECOND PRIORITY", "paused": "PAUSED"}


@dataclass(frozen=True)
class Proyecto:
    nombre: str
    estado: str
    progreso: int
    siguiente: str

    def __post_init__(self):
        if not isinstance(self.nombre, str) or not self.nombre.strip():
            raise ValueError("Escribe el nombre del proyecto.")
        if self.estado not in ESTADOS:
            raise ValueError("Elige un estado válido.")
        if type(self.progreso) is not int or not 0 <= self.progreso <= 100:
            raise ValueError("El progreso debe ser un número entero entre 0 y 100.")
        if not isinstance(self.siguiente, str):
            raise ValueError("El siguiente paso debe ser texto.")


def leer_proyectos(contenido: bytes) -> list[Proyecto]:
    try:
        raiz = ET.fromstring(contenido)
        datos = raiz.findtext("{http://www.w3.org/2000/svg}metadata[@id='projects']")
        registros = json.loads(datos)
        if not isinstance(registros, list):
            raise ValueError
        return [Proyecto(**registro) for registro in registros]
    except (ET.ParseError, TypeError, ValueError, LookupError) as error:
        raise ValueError("No se pueden leer los proyectos del SVG. Revisa sus metadatos.") from error


def columna(lineas: list[str], x: int) -> str:
    return "\n".join(
        f'    <text class="value" x="{x}" y="{133 + 20 * i}">{escape(linea)}</text>'
        for i, linea in enumerate(lineas)
    )


def fila(proyecto: Proyecto, y: int) -> tuple[str, int]:
    nombre = textwrap.wrap(proyecto.nombre, width=21)
    siguiente = textwrap.wrap(proyecto.siguiente.strip() or "—", width=14)
    alto = 40 + 20 * (max(len(nombre), len(siguiente)) - 1)

    # Cada tramo tiene 14 unidades de color y 5 de separación.
    barra = ""
    if proyecto.progreso:
        tramos, resto = divmod(proyecto.progreso, 10)
        fin = 4.5 + 19 * tramos + (1.4 * resto if resto else -5)
        barra = f'\n    <path class="done" transform="translate(508 126)" d="M4.5 0H{fin:.1f}"/>'

    return f'''  <g transform="translate(0 {y})">
{columna(nombre, 58)}
    <g class="{proyecto.estado}">
      <circle class="status" cx="311" cy="127" r="5"/>
      <circle cx="311" cy="127" r="9" fill="none" stroke="currentColor" opacity=".45"/>
      <text class="value status" x="329" y="133">{ESTADOS[proyecto.estado]}</text>
    </g>
    <path class="frame" d="M508 126h194M508 122v8M702 122v8"/>
    <path class="track" transform="translate(508 126)" d="M4.5 0H189.5"/>{barra}
    <text class="muted" x="716" y="131">{proyecto.progreso}%</text>
{columna(siguiente, 812)}
  </g>
''', alto


def generar_svg(proyectos: list[Proyecto]) -> bytes:
    plantilla = Template((EDITOR / "plantilla.svg.tmpl").read_text(encoding="utf-8"))
    datos = json.dumps([asdict(p) for p in proyectos], ensure_ascii=False)
    filas = []
    y = 0
    for proyecto in proyectos:
        bloque, alto = fila(proyecto, y)
        filas.append(bloque)
        y += alto
    svg = plantilla.substitute(height=150 + y, data=escape(datos), rows="".join(filas))
    return svg.encode("utf-8")


def guardar(ruta: Path, proyectos: list[Proyecto], original: bytes) -> bytes:
    nuevo = generar_svg(proyectos)
    # Comprueba el resultado antes de reemplazar el único archivo con los datos.
    if leer_proyectos(nuevo) != proyectos:
        raise ValueError("No se han podido conservar todos los datos.")
    # En Windows, el archivo debe heredar los permisos de la carpeta del SVG.
    archivo = NamedTemporaryFile(dir=ruta.parent, suffix=".tmp", delete=False)
    temporal = Path(archivo.name)
    try:
        with archivo:
            archivo.write(nuevo)
        if ruta.read_bytes() != original:
            raise ValueError("El SVG ha cambiado fuera del editor. Vuelve a abrirlo.")
        temporal.replace(ruta)
    finally:
        temporal.unlink(missing_ok=True)
    return nuevo
