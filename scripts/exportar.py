#!/usr/bin/env python3
"""Exporta propuestas a PDF, para llevarlas al decanato por separado.

  python3 scripts/exportar.py            todas
  python3 scripts/exportar.py nombre     solo propuestas/nombre.md

Necesita los paquetes markdown y weasyprint. Los PDF se guardan en pdf/.
"""
import re
import sys
from datetime import date
from pathlib import Path

import markdown
from weasyprint import HTML

RAIZ = Path(__file__).resolve().parent.parent
CSS = """
@page { size: A4; margin: 2.2cm;
  @bottom-left { content: "Propuesta de mejora del Grado en Física (UAM) · FECHA"; font: 8pt sans-serif; color: #666 }
  @bottom-right { content: counter(page) " / " counter(pages); font: 8pt sans-serif; color: #666 } }
body { font: 10.5pt/1.5 serif }
h1, h2 { font-family: sans-serif; line-height: 1.25; break-after: avoid }
h1 { font-size: 18pt } h2 { font-size: 12.5pt; margin-top: 1.4em }
table { border-collapse: collapse; width: 100%; font-size: 9.5pt; break-inside: avoid }
th, td { border-bottom: .5pt solid #aaa; padding: 4pt 6pt; text-align: left }
"""


def exportar(ruta):
    texto = ruta.read_text(encoding="utf-8")
    texto = re.sub(r"\A---\n.*?\n---\n", "", texto, flags=re.S)
    texto = re.sub(r"<!--.*?-->", "", texto, flags=re.S)
    texto = re.sub(r"^\*\*(Estado|Comparte asignaturas con):\*\*.*\n", "", texto, flags=re.M)
    # Los enlaces entre notas no sirven en papel: se deja solo el texto.
    texto = re.sub(r"\[([^\]]+)\]\((?!https?:)[^)]*\)", r"\1", texto)
    cuerpo = markdown.markdown(texto, extensions=["tables", "sane_lists"])
    css = CSS.replace("FECHA", date.today().strftime("%d/%m/%Y"))
    destino = RAIZ / "pdf" / f"{ruta.stem}.pdf"
    destino.parent.mkdir(exist_ok=True)
    HTML(string=f'<html lang="es"><meta charset="utf-8"><style>{css}</style>{cuerpo}</html>').write_pdf(destino)
    print(destino.relative_to(RAIZ))


if __name__ == "__main__":
    nombres = sys.argv[1:] or sorted(p.stem for p in (RAIZ / "propuestas").glob("*.md")
                                     if p.name != "README.md" and not p.name.startswith("_"))
    for nombre in nombres:
        exportar(RAIZ / "propuestas" / f"{nombre}.md")
