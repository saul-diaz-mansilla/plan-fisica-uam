# Cómo contribuir

## Sin usar git

- **Votar:** abre la votación desde la [lista de propuestas](propuestas/README.md) y reacciona al primer mensaje con 👍 o 👎.
- **Proponer o corregir:** abre una *issue* y elige una plantilla. Las propuestas se pueden votar desde ese momento.

## Editando los archivos

1. Abre una *issue* con la plantilla de propuesta: servirá para votar.
2. Copia [la plantilla](propuestas/_plantilla.md) en `propuestas/` con un nombre descriptivo y rellénala. Pon en `votacion` el número de la *issue*.
3. Ejecuta `python3 scripts/generar.py` (necesita PyYAML) para actualizar las tablas.
4. Abre una *pull request* con una sola propuesta.

Las notas de `asignaturas/` describen el plan vigente y no se tocan al hacer una propuesta. Tampoco se edita a mano lo que hay entre las marcas `generado:inicio` y `generado:fin`, ni el apartado «Cambios propuestos» de las asignaturas.

### Cabecera de una propuesta

```yaml
titulo: "Título de la propuesta"
estado: en debate
votacion: 12
cambios:
  electromagnetismo-i: {contenido: [bibliografia]}
  optica: {creditos: 9, semestre: 2, contenido: [temario]}
  fisica-de-fluidos: {eliminada: true}
  asignatura-nueva: {nueva: true}
optatividad:
  - {curso: 3, semestre: 2, creditos: -6}
```

- Cada clave de `cambios` es el nombre del archivo de la asignatura, sin `.md`.
- Se pueden cambiar `creditos`, `caracter`, `cursos` y `semestre`. En `contenido` se indica si cambia el `temario` o la `bibliografia`; el detalle va en el texto de la ficha.
- Una asignatura nueva necesita además su nota en `asignaturas/`, con `vigente: false` en la cabecera.
- `optatividad` suma o resta créditos optativos en un curso y semestre. Es opcional.
- Los estados posibles están explicados en la [lista de propuestas](propuestas/README.md).

### PDF para el decanato

`python3 scripts/exportar.py nombre-de-la-propuesta` genera un PDF en `pdf/` (necesita los paquetes `markdown` y `weasyprint`). GitHub también los genera en cada cambio: se descargan desde la pestaña *Actions*.

## Criterios

- Argumenta con motivos académicos y respeta a quien imparte o cursa cada asignatura.
- Cada propuesta debe cuadrar por sí sola: 60 ECTS por curso, 30 por semestre y al menos 60 de formación básica. El script avisa si no cuadra.
- Incluye las objeciones que conozcas: hacen más sólida la propuesta.
- Usa enlaces Markdown relativos, no `[[wikilinks]]`, para que funcionen en GitHub y en Obsidian.
