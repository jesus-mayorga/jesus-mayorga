"""Editor de escritorio para la sección de proyectos del README."""

import tkinter as tk
import webbrowser
from tkinter import messagebox, simpledialog, ttk

from proyectos import ESTADOS, SVG, Proyecto, guardar, leer_proyectos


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
