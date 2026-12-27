#!/usr/bin/env python3
"""Genera las tablas de los planes a partir de las cabeceras de asignaturas/.

  python3 scripts/generar.py              actualiza las tablas
  python3 scripts/generar.py --comprobar  no escribe; falla si algo no cuadra
"""
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote

import yaml

RAIZ = Path(__file__).resolve().parent.parent
CAMPOS = ("creditos", "caracter", "cursos", "semestre")
CARACTERES = {"FB": "Formación básica", "OB": "Obligatorias", "OP": "Optativas", "TFG": "Trabajo Fin de Grado"}
ESTADOS = ("igual", "modificada", "nueva", "eliminada")
SEMESTRES = ("anual", 1, 2)
ORDINAL = {1: "Primer", 2: "Segundo", 3: "Tercer", 4: "Cuarto"}
OFICIAL = {"FB": 60, "OB": 120, "OP": 48, "TFG": 12}
INICIO, FIN = "<!-- generado:inicio -->", "<!-- generado:fin -->"

errores, avisos = [], []


def leer_asignaturas():
    notas = []
    for ruta in sorted((RAIZ / "asignaturas").glob("*.md")):
        m = re.match(r"---\n(.*?)\n---\n", ruta.read_text(encoding="utf-8"), re.S)
        if not m:
            errores.append(f"{ruta.name}: falta la cabecera")
            continue
        try:
            n = yaml.safe_load(m.group(1))
        except yaml.YAMLError as e:
            errores.append(f"{ruta.name}: cabecera no válida: {e}")
            continue
        n["ruta"] = f"asignaturas/{ruta.name}"
        faltan = [c for c in ("nombre", "estado", *CAMPOS) if c not in n]
        if faltan:
            errores.append(f"{ruta.name}: faltan {', '.join(faltan)}")
            continue
        if n["estado"] not in ESTADOS:
            errores.append(f"{ruta.name}: estado desconocido «{n['estado']}»")
        if n["estado"] != "igual" and not n.get("cambio"):
            errores.append(f"{ruta.name}: falta «cambio» con la ficha que lo justifica")
        propuestos = [c for c in CAMPOS if f"propuesta_{c}" in n]
        if propuestos and n["estado"] != "modificada":
            errores.append(f"{ruta.name}: tiene campos propuesta_* pero su estado no es «modificada»")
        for prefijo in ("", "propuesta_"):
            if n.get(prefijo + "caracter", "OB") not in CARACTERES:
                errores.append(f"{ruta.name}: {prefijo}caracter no válido")
            if n.get(prefijo + "semestre", 1) not in SEMESTRES:
                errores.append(f"{ruta.name}: {prefijo}semestre no válido")
        notas.append(n)
    return notas


def plan(notas, cual):
    """Asignaturas tal y como quedan en el plan vigente o en el propuesto."""
    fuera = "nueva" if cual == "vigente" else "eliminada"
    res = []
    for n in notas:
        if n["estado"] == fuera:
            continue
        a = {k: n[k] for k in ("nombre", "ruta", *CAMPOS)}
        if cual == "propuesto":
            a.update({c: n[f"propuesta_{c}"] for c in CAMPOS if f"propuesta_{c}" in n})
        res.append(a)
    return res


def tabla(cabecera, filas):
    filas = [cabecera, ["---"] * len(cabecera), *filas]
    return "\n".join("| " + " | ".join(map(str, f)) + " |" for f in filas)


def enlace(a):
    return f"[{a['nombre']}]({a['ruta']})"


def balance(asignaturas, optatividad):
    """Créditos por curso y carácter."""
    b = {c: dict.fromkeys(CARACTERES, 0) for c in ORDINAL}
    for a in asignaturas:
        if a["caracter"] != "OP":
            b[a["cursos"][0]][a["caracter"]] += a["creditos"]
    for o in optatividad:
        b[o["curso"]]["OP"] += o["creditos"]
    return b


def totales(b):
    return {k: sum(fila[k] for fila in b.values()) for k in CARACTERES}


def orden(a):
    # NFD separa las tildes para que «Álgebra» vaya junto a «Análisis».
    return (SEMESTRES.index(a["semestre"]), unicodedata.normalize("NFD", a["nombre"]).encode("ascii", "ignore"))


def seccion_plan(asignaturas, optatividad):
    b = balance(asignaturas, optatividad)
    t = totales(b)
    partes = ["## Créditos", tabla(
        ["Curso", *CARACTERES.values(), "Total"],
        [[f"{c}.º", *b[c].values(), sum(b[c].values())] for c in b]
        + [["**Total**", *(f"**{v}**" for v in t.values()), f"**{sum(t.values())}**"]])]
    for c, ordinal in ORDINAL.items():
        filas = [(a["semestre"], [enlace(a), a["creditos"], a["caracter"], a["semestre"]])
                 for a in sorted(asignaturas, key=orden) if a["caracter"] != "OP" and a["cursos"][0] == c]
        filas += [(o["semestre"], ["*Optativas*", o["creditos"], "OP", o["semestre"]])
                  for o in optatividad if o["curso"] == c]
        filas.sort(key=lambda f: SEMESTRES.index(f[0]))
        partes += [f"## {ordinal} curso", tabla(["Asignatura", "ECTS", "Carácter", "Semestre"], [f for _, f in filas])]
    ops = sorted((a for a in asignaturas if a["caracter"] == "OP"), key=lambda a: (a["cursos"], *orden(a)))
    partes += ["## Optativas", tabla(
        ["Asignatura", "ECTS", "Cursos", "Semestre"],
        [[enlace(a), a["creditos"], ", ".join(f"{c}.º" for c in a["cursos"]), a["semestre"]] for a in ops])]
    return "\n\n".join(partes)


def describir(a):
    if a is None:
        return "—"
    cursos = ", ".join(f"{c}.º" for c in a["cursos"])
    sem = "anual" if a["semestre"] == "anual" else f"sem. {a['semestre']}"
    return f"{a['creditos']} ECTS, {a['caracter']}, {cursos}, {sem}"


def seccion_comparativa(notas, vig, prop, bv, bp):
    v, p = ({a["ruta"]: a for a in x} for x in (vig, prop))
    filas = [[enlace(n), n["estado"], describir(v.get(n["ruta"])), describir(p.get(n["ruta"])),
              f"[Ficha]({n.get('cambio')})"] for n in notas if n["estado"] != "igual"]
    cambios = tabla(["Asignatura", "Estado", "Vigente", "Propuesto", "Motivo"], filas) if filas \
        else "Todavía no se ha incorporado ningún cambio: el plan propuesto coincide con el vigente."
    tv, tp = totales(bv), totales(bp)
    filas = [[f"{c}.º curso", sum(bv[c].values()), sum(bp[c].values())] for c in bv]
    filas += [[CARACTERES[k], tv[k], tp[k]] for k in CARACTERES]
    filas += [["Total", sum(tv.values()), sum(tp.values())]]
    filas = [[n, a, d, f"{d - a:+d}" if d != a else "="] for n, a, d in filas]
    return "\n\n".join(["## Cambios por asignatura", cambios, "## Balance de créditos",
                        tabla(["", "Vigente", "Propuesto", "Diferencia"], filas)])


def actualizar(nombre, contenido, comprobar):
    ruta = RAIZ / nombre
    texto = ruta.read_text(encoding="utf-8")
    if texto.count(INICIO) != 1 or texto.count(FIN) != 1:
        errores.append(f"{nombre}: faltan las marcas de contenido generado")
        return
    antes, resto = texto.split(INICIO)
    nuevo = f"{antes}{INICIO}\n\n{contenido}\n\n{FIN}{resto.split(FIN)[1]}"
    if nuevo != texto:
        if comprobar:
            errores.append(f"{nombre}: desactualizado; ejecuta python3 scripts/generar.py")
        else:
            ruta.write_text(nuevo, encoding="utf-8")
            print(f"Actualizado {nombre}")


def comprobar_enlaces():
    for ruta in RAIZ.rglob("*.md"):
        for destino in re.findall(r"\]\(([^)\s]+)\)", ruta.read_text(encoding="utf-8")):
            if re.match(r"[a-z]+:|#", destino):
                continue
            if not (ruta.parent / unquote(destino.split("#")[0])).exists():
                errores.append(f"{ruta.relative_to(RAIZ)}: enlace roto a {destino}")


def main():
    comprobar = "--comprobar" in sys.argv[1:]
    datos = yaml.safe_load((RAIZ / "planes.yml").read_text(encoding="utf-8"))
    notas = leer_asignaturas()
    if not errores:
        opt = {k: datos[k]["optatividad"] for k in ("vigente", "propuesto")}
        vig, prop = plan(notas, "vigente"), plan(notas, "propuesto")
        bv, bp = balance(vig, opt["vigente"]), balance(prop, opt["propuesto"])
        if totales(bv) != OFICIAL:
            errores.append(f"El plan vigente no coincide con el BOE: {totales(bv)}")
        for c in ORDINAL:
            if sum(bv[c].values()) != 60:
                errores.append(f"Plan vigente: {c}.º suma {sum(bv[c].values())} ECTS, no 60")
            # El propuesto puede estar a medias mientras se debate: solo avisa.
            if sum(bp[c].values()) != 60:
                avisos.append(f"Plan propuesto: {c}.º suma {sum(bp[c].values())} ECTS, no 60")
        if totales(bp)["FB"] < 60:
            avisos.append(f"Plan propuesto: la formación básica baja a {totales(bp)['FB']} ECTS")
        actualizar("plan-vigente.md", seccion_plan(vig, opt["vigente"]), comprobar)
        actualizar("plan-propuesto.md", seccion_plan(prop, opt["propuesto"]), comprobar)
        actualizar("comparativa.md", seccion_comparativa(notas, vig, prop, bv, bp), comprobar)
    comprobar_enlaces()
    for a in avisos:
        print(f"Aviso: {a}")
    for e in errores:
        print(f"Error: {e}", file=sys.stderr)
    if not errores:
        print(f"Correcto: {len(notas)} asignaturas")
    return bool(errores)


if __name__ == "__main__":
    sys.exit(main())
