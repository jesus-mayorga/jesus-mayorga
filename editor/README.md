# Editor de proyectos

Abre **Editar proyectos.pyw** con doble clic. También puedes ejecutar desde la raíz del repositorio

```powershell
py "editor/Editar proyectos.pyw"
```

Requiere Python 3.9 o posterior con Tkinter. Usa únicamente la biblioteca estándar.

1. Pulsa **+ Nuevo proyecto**, escribe el nombre y elige el estado y el porcentaje. El siguiente paso es opcional.
2. Pulsa **Guardar**. Para editar una fila, haz doble clic en ella. **Subir**, **Bajar** y **Eliminar** guardan el cambio en el momento.
3. Pulsa **Ver SVG** para comprobar el resultado. Para publicarlo, incluye `working-on-projects.svg` en tu siguiente commit y haz push.

El SVG guarda la lista de proyectos en sus metadatos. Conserva ese archivo al cambiar de equipo y evita eliminar los metadatos con un optimizador de imágenes.

## Personalización

- En `plantilla.svg.tmpl` puedes cambiar el título, las columnas, la tipografía y los colores.
- En `proyectos.py`, `ESTADOS` contiene las etiquetas y `fila()` define el dibujo de cada proyecto. Para añadir un estado, crea también su clase de color en la plantilla.
- El editor aplica los cambios de diseño la próxima vez que guardes un proyecto.

Para ejecutar las pruebas desde la raíz, usa `py -m unittest discover -s editor`.
