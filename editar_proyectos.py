"""Editor de proyectos del perfil de GitHub. Requiere Python 3.9+ con Tkinter.

Ejecuta "py editar_proyectos.py" para abrir el editor. Los proyectos se guardan
en los metadatos de working-on-projects.svg, junto a este script.
Para ejecutar las pruebas, usa "py -m unittest editar_proyectos".
"""

import json
import textwrap
import tkinter as tk
import unittest
import webbrowser
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from string import Template
from tempfile import NamedTemporaryFile, TemporaryDirectory
from tkinter import messagebox, simpledialog, ttk
from xml.sax.saxutils import escape

SVG = Path(__file__).resolve().with_name("working-on-projects.svg")
ESTADOS = {"active": "ACTIVE", "second": "SECOND PRIORITY", "paused": "PAUSED"}


PLANTILLA = Template("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 $height">
  <!-- Para cambiar los proyectos, abre editar_proyectos.py -->
  <metadata id="projects">$data</metadata>
  <style>
    text { font-family: "JetBrains Mono", Consolas, monospace; font-weight: 700; }
    .title { fill: #a8d090; font-size: 20px; }
    .label { fill: #78a870; font-size: 13px; letter-spacing: 1px; }
    .value { fill: #c6d8c3; font-size: 16px; }
    .muted { fill: #78a870; font-size: 14px; }
    .active { color: #8dbc7e; }
    .second { color: #d6b85a; }
    .paused { color: #d27070; }
    .status { fill: currentColor; }
    .accent { fill: none; stroke: #5f9368; stroke-width: 2; }
    .frame { fill: none; stroke: #456c4c; }
    .track, .done { fill: none; stroke: #78a870; stroke-dasharray: 14 5; }
    .track { opacity: .35; }
    .done { stroke: #a8d090; stroke-width: 2; }
  </style>
  <path class="accent" d="M18 32V14H246"/>
  <svg y="100%" width="1000" height="1" overflow="visible">
    <path class="accent" d="M754-14H982V-32"/>
  </svg>
  <circle cx="42" cy="34" r="4" fill="#a8d090"/>
  <text class="title" x="58" y="41">WORKING ON PROJECTS</text>
  <g class="label">
    <text x="58" y="82">PROJECT</text>
    <text x="307" y="82">STATUS</text>
    <text x="508" y="82">PROGRESS</text>
    <text x="812" y="82">NEXT STEP</text>
  </g>
  <path class="frame" d="M58 99H942"/>
$rows</svg>
""")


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
    datos = json.dumps([asdict(p) for p in proyectos], ensure_ascii=False)
    filas = []
    y = 0
    for proyecto in proyectos:
        bloque, alto = fila(proyecto, y)
        filas.append(bloque)
        y += alto
    svg = PLANTILLA.substitute(height=150 + y, data=escape(datos), rows="".join(filas))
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


def configurar_estilos(ventana):
    estilo = ttk.Style(ventana)
    estilo.theme_use("clam")
    estilo.configure(".", font=("Segoe UI", 10), background="#f3f6f4", foreground="#20372e")
    estilo.configure("Titulo.TLabel", font=("Segoe UI", 18, "bold"))
    estilo.configure("Nota.TLabel", foreground="#51695e")
    estilo.configure("TButton", padding=(12, 7), background="#e1ebe5", borderwidth=0)
    estilo.map("TButton", background=[("active", "#cfdfd5")])
    estilo.configure("Principal.TButton", background="#236445", foreground="white")
    estilo.map("Principal.TButton", background=[("active", "#194b34")])
    estilo.configure("Eliminar.TButton", foreground="#9d3838")
    estilo.configure("Treeview", rowheight=36, background="white", fieldbackground="white")
    estilo.map("Treeview", background=[("selected", "#d4ebdc")],
               foreground=[("selected", "#174b33")])
    estilo.configure("Treeview.Heading", padding=8, background="#e1ebe5")
    estilo.configure("TEntry", padding=6)
    estilo.configure("TCombobox", padding=6)
    estilo.configure("TSpinbox", padding=6)


class Formulario(simpledialog.Dialog):
    def __init__(self, ventana, proyecto):
        self.proyecto = proyecto
        super().__init__(ventana, "Editar proyecto" if proyecto else "Nuevo proyecto")

    def body(self, contenedor):
        fondo = ttk.Style().lookup(".", "background")
        self.configure(background=fondo)
        contenedor.configure(background=fondo, padx=16, pady=10)
        self.nombre = ttk.Entry(contenedor, width=44)
        self.estado = ttk.Combobox(contenedor, values=list(ESTADOS.values()), state="readonly")
        self.estado.current(0)
        self.progreso = ttk.Spinbox(contenedor, from_=0, to=100)
        self.progreso.set(0)
        self.siguiente = ttk.Entry(contenedor)
        if self.proyecto:
            self.nombre.insert(0, self.proyecto.nombre)
            self.estado.set(ESTADOS[self.proyecto.estado])
            self.progreso.set(self.proyecto.progreso)
            self.siguiente.insert(0, self.proyecto.siguiente)

        for texto, campo in [
            ("Nombre del proyecto", self.nombre),
            ("Estado", self.estado),
            ("Progreso (%)", self.progreso),
            ("Siguiente paso (opcional)", self.siguiente),
        ]:
            ttk.Label(contenedor, text=texto).pack(anchor="w", pady=(8, 3))
            campo.pack(fill="x")
        return self.nombre

    def buttonbox(self):
        botones = ttk.Frame(self, padding=(21, 0, 21, 18))
        botones.pack(fill="x")
        ttk.Button(botones, text="Guardar", style="Principal.TButton",
                   command=self.ok).pack(side="right")
        ttk.Button(botones, text="Cancelar", command=self.cancel).pack(side="right", padx=8)
        self.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)

    def validate(self):
        porcentaje = self.progreso.get().strip()
        try:
            if not porcentaje.isdecimal() or len(porcentaje) > 3:
                raise ValueError("Escribe un porcentaje entero del 0 al 100, sin el signo %.")
            self.result = Proyecto(
                self.nombre.get().strip(),
                list(ESTADOS)[self.estado.current()],
                int(porcentaje),
                self.siguiente.get().strip(),
            )
        except ValueError as error:
            messagebox.showwarning("Revisa el proyecto", str(error), parent=self)
            return False
        return True


class Editor(ttk.Frame):
    def __init__(self, ventana, ruta):
        super().__init__(ventana, padding=22)
        self.ruta = ruta
        self.original = ruta.read_bytes()
        self.proyectos = leer_proyectos(self.original)
        self.pack(fill="both", expand=True)
        ventana.title("Proyectos del perfil de GitHub")
        ventana.minsize(720, 390)
        self.crear_cabecera()
        self.crear_tabla()
        self.crear_acciones()
        self.mostrar(0)

    def crear_cabecera(self):
        cabecera = ttk.Frame(self)
        cabecera.pack(fill="x", pady=(0, 16))
        ttk.Button(cabecera, text="+ Nuevo proyecto", style="Principal.TButton",
                   command=self.nuevo).pack(side="right")
        ttk.Label(cabecera, text="Proyectos del perfil", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(cabecera, text="Los cambios se guardan en " + self.ruta.name,
                  style="Nota.TLabel").pack(anchor="w")

    def crear_tabla(self):
        tabla = ttk.Frame(self)
        tabla.pack(fill="both", expand=True)
        columnas = {"Proyecto": 215, "Estado": 165, "Progreso": 105, "Siguiente paso": 290}
        self.lista = ttk.Treeview(tabla, columns=list(columnas), show="headings",
                                  selectmode="browse", height=8)
        for nombre, ancho in columnas.items():
            self.lista.heading(nombre, text=nombre, anchor="w")
            self.lista.column(nombre, width=ancho, stretch=nombre in ("Proyecto", "Siguiente paso"))
        scroll = ttk.Scrollbar(tabla, command=self.lista.yview)
        scroll.pack(side="right", fill="y")
        self.lista.configure(yscrollcommand=scroll.set)
        self.lista.pack(fill="both", expand=True)
        self.lista.bind("<<TreeviewSelect>>", self.actualizar_botones)
        self.lista.bind("<Double-1>", self.doble_clic)
        self.lista.bind("<Return>", self.editar)
        self.vacio = ttk.Label(tabla, text="Pulsa «+ Nuevo proyecto» para añadir el primero.",
                               background="white", foreground="#51695e")

    def crear_acciones(self):
        acciones = ttk.Frame(self)
        acciones.pack(fill="x", pady=(16, 0))
        self.edicion = ttk.Button(acciones, text="Editar", command=self.editar)
        self.subir = ttk.Button(acciones, text="Subir", command=lambda: self.mover(-1))
        self.bajar = ttk.Button(acciones, text="Bajar", command=lambda: self.mover(1))
        self.borrar = ttk.Button(acciones, text="Eliminar", command=self.eliminar,
                                 style="Eliminar.TButton")
        for boton in (self.edicion, self.subir, self.bajar, self.borrar):
            boton.pack(side="left", padx=(0, 8))
        ttk.Button(acciones, text="Ver SVG", command=self.ver_svg).pack(side="right")

    def ver_svg(self):
        if not webbrowser.open(self.ruta.as_uri()):
            messagebox.showerror("No se pudo abrir la vista previa", str(self.ruta), parent=self)

    def mostrar(self, indice):
        self.lista.delete(*self.lista.get_children())
        for i, p in enumerate(self.proyectos):
            self.lista.insert("", "end", iid=str(i), values=(
                p.nombre, ESTADOS[p.estado], f"{p.progreso}%", p.siguiente or "—"))
        if self.proyectos:
            self.vacio.place_forget()
            fila = str(min(indice, len(self.proyectos) - 1))
            self.lista.selection_set(fila)
            self.lista.focus(fila)
            self.lista.see(fila)
        else:
            self.vacio.place(relx=0.5, rely=0.55, anchor="center")
        self.actualizar_botones()

    def seleccion(self):
        filas = self.lista.selection()
        return int(filas[0]) if filas else None

    def actualizar_botones(self, evento=None):
        i = self.seleccion()
        self.edicion["state"] = self.borrar["state"] = "disabled" if i is None else "normal"
        self.subir["state"] = "disabled" if not i else "normal"
        self.bajar["state"] = "disabled" if i is None or i == len(self.proyectos) - 1 else "normal"

    def aplicar(self, proyectos, indice):
        try:
            self.original = guardar(self.ruta, proyectos, self.original)
        except (OSError, ValueError, KeyError) as error:
            messagebox.showerror("No se pudo guardar el SVG", str(error), parent=self)
            return
        self.proyectos = proyectos
        self.mostrar(indice)

    def nuevo(self):
        proyecto = Formulario(self, None).result
        if proyecto:
            self.aplicar(self.proyectos + [proyecto], len(self.proyectos))

    def doble_clic(self, evento):
        if self.lista.identify_row(evento.y):
            self.editar()

    def editar(self, evento=None):
        i = self.seleccion()
        if i is None:
            return
        cambio = Formulario(self, self.proyectos[i]).result
        if cambio:
            proyectos = self.proyectos.copy()
            proyectos[i] = cambio
            self.aplicar(proyectos, i)

    def mover(self, salto):
        i = self.seleccion()
        proyectos = self.proyectos.copy()
        proyectos.insert(i + salto, proyectos.pop(i))
        self.aplicar(proyectos, i + salto)

    def eliminar(self):
        i = self.seleccion()
        if messagebox.askyesno("Eliminar proyecto", f"¿Eliminar «{self.proyectos[i].nombre}»?",
                               parent=self):
            self.aplicar(self.proyectos[:i] + self.proyectos[i + 1:], i)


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


if __name__ == "__main__":
    ventana = tk.Tk()
    configurar_estilos(ventana)
    try:
        Editor(ventana, SVG)
    except (OSError, ValueError) as error:
        messagebox.showerror("No se pudo abrir el SVG", str(error), parent=ventana)
        ventana.destroy()
    else:
        ventana.mainloop()
