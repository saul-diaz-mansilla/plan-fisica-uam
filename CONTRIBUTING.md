# Cómo contribuir

## Sin usar git

Abre una *issue* y elige una plantilla: proponer un cambio o corregir un error.

## Editando los archivos

1. Copia [la plantilla](cambios/_plantilla.md) en `cambios/` con un nombre descriptivo y rellénala.
2. Actualiza la cabecera de las asignaturas afectadas (ver abajo) y su apartado «Cambios propuestos».
3. Si cambian los créditos optativos de algún curso, edita `planes.yml`.
4. Ejecuta `python3 scripts/generar.py` (necesita PyYAML) para regenerar las tablas.
5. Abre una *pull request* con un solo cambio.

No edites a mano lo que hay entre las marcas `generado:inicio` y `generado:fin`.

### Cabecera de una asignatura

Los campos sin prefijo describen el plan vigente y no se tocan al proponer un cambio. `estado` puede ser:

| Estado | Qué añadir |
| --- | --- |
| `igual` | Nada |
| `modificada` | `cambio` y los `propuesta_*` que cambien |
| `eliminada` | `cambio` |
| `nueva` | `cambio`; los campos sin prefijo describen la asignatura propuesta |

Ejemplo de una asignatura que pasa a 9 créditos:

```yaml
creditos: 6
estado: modificada
propuesta_creditos: 9
cambio: cambios/nombre-de-la-ficha.md
```

Los campos posibles son `propuesta_creditos`, `propuesta_caracter`, `propuesta_cursos` y `propuesta_semestre`. Si solo cambia el temario, basta con `estado` y `cambio`.

## Criterios

- Argumenta con motivos académicos y respeta a quien imparte o cursa cada asignatura.
- Cada curso debe sumar 60 ECTS y el grado, 240. El script avisa si no cuadra.
- Incluye las objeciones que conozcas: hacen más sólida la propuesta.
- Usa enlaces Markdown relativos, no `[[wikilinks]]`, para que funcionen en GitHub y en Obsidian.
