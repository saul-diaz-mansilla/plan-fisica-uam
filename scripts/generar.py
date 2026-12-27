#!/usr/bin/env python3
"""Genera las tablas de los planes a partir de las cabeceras de
asignaturas/ (plan vigente) y propuestas/ (cambios sobre él).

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
# Las propuestas activas se aplican todas juntas en el plan propuesto.
ACTIVAS = ("principal", "presentada", "aceptada")
ESTADOS = (*ACTIVAS, "alternativa", "descartada")
CONTENIDOS = {"temario": "temario", "bibliografia": "bibliografía"}
SEMESTRES = ("anual", 1, 2)
ORDINAL = {1: "Primer", 2: "Segundo", 3: "Tercer", 4: "Cuarto"}
OFICIAL = {"FB": 60, "OB": 120, "OP": 48, "TFG": 12}
REPO = "https://github.com/saul-diaz-mansilla/plan-fisica-uam"
INICIO, FIN = "<!-- generado:inicio -->", "<!-- generado:fin -->"

errores, avisos = [], []


def leer_cabeceras(carpeta):
    for ruta in sorted((RAIZ / carpeta).glob("*.md")):
        if ruta.name.startswith("_") or ruta.name == "README.md":
            continue
        m = re.match(r"---\n(.*?)\n---\n", ruta.read_text(encoding="utf-8"), re.S)
        try:
            datos = yaml.safe_load(m.group(1)) if m else None
        except yaml.YAMLError as e:
            errores.append(f"{ruta.name}: cabecera no válida: {e}")
            continue
        if not isinstance(datos, dict):
            errores.append(f"{ruta.name}: falta la cabecera")
            continue
        yield ruta.stem, {**datos, "ruta": f"{carpeta}/{ruta.name}"}


def validar(origen, campos):
    if campos.get("caracter", "OB") not in CARACTERES:
        errores.append(f"{origen}: carácter no válido")
    if campos.get("semestre", 1) not in SEMESTRES:
        errores.append(f"{origen}: semestre no válido")
    cursos = campos.get("cursos", [1])
    if not isinstance(cursos, list) or not cursos or not set(cursos) <= set(ORDINAL):
        errores.append(f"{origen}: cursos no válidos")
    if not isinstance(campos.get("creditos", 6), int):
        errores.append(f"{origen}: créditos no válidos")


def leer_asignaturas():
    notas = {}
    for clave, n in leer_cabeceras("asignaturas"):
        faltan = [c for c in ("nombre", *CAMPOS) if c not in n]
        if faltan:
            errores.append(f"{clave}: faltan {', '.join(faltan)}")
        validar(clave, n)
        notas[clave] = n
    return notas


def leer_propuestas(notas):
    propuestas = {}
    for clave, p in leer_cabeceras("propuestas"):
        propuestas[clave] = p
        if not p.get("titulo"):
            errores.append(f"{clave}: falta el título")
        if p.get("estado") not in ESTADOS:
            errores.append(f"{clave}: estado desconocido «{p.get('estado')}»")
        if not p.get("votacion"):
            avisos.append(f"{clave}: falta el número de la issue de votación")
        p["cambios"] = p.get("cambios") or {}
        p["optatividad"] = p.get("optatividad") or []
        if not p["cambios"] and not p["optatividad"]:
            errores.append(f"{clave}: no indica ningún cambio")
        for asignatura, cambio in p["cambios"].items():
            origen = f"{clave}: {asignatura}"
            if asignatura not in notas:
                errores.append(f"{origen}: no existe esa asignatura")
                continue
            if not isinstance(cambio, dict) or not cambio:
                errores.append(f"{origen}: indica qué cambia")
                p["cambios"][asignatura] = {}
                continue
            desconocidos = set(cambio) - {*CAMPOS, "contenido", "nueva", "eliminada"}
            if desconocidos:
                errores.append(f"{origen}: campos desconocidos: {', '.join(sorted(desconocidos))}")
            if not set(cambio.get("contenido", [])) <= set(CONTENIDOS):
                errores.append(f"{origen}: contenido solo admite {', '.join(CONTENIDOS)}")
            if bool(cambio.get("nueva")) == notas[asignatura].get("vigente", True):
                errores.append(f"{origen}: «nueva: true» va con «vigente: false» en la nota de la asignatura")
            validar(origen, cambio)
        for o in p["optatividad"]:
            if not isinstance(o, dict) or set(o) != {"curso", "semestre", "creditos"} or o["curso"] not in ORDINAL:
                errores.append(f"{clave}: optatividad necesita curso, semestre y creditos")
    return propuestas


def aplicar(notas, optatividad, propuestas):
    """Plan que resulta de aplicar unas propuestas al vigente: (asignaturas, optatividad)."""
    plan = {k: {c: n[c] for c in ("nombre", "ruta", *CAMPOS)} for k, n in notas.items() if n.get("vigente", True)}
    opt = {(o["curso"], o["semestre"]): o["creditos"] for o in optatividad}
    fijados, eliminadas = {}, set()
    for clave, p in propuestas.items():
        for asignatura, cambio in p["cambios"].items():
            if cambio.get("nueva"):
                plan[asignatura] = {c: notas[asignatura][c] for c in ("nombre", "ruta", *CAMPOS)}
            if cambio.get("eliminada"):
                eliminadas.add(asignatura)
            for campo in CAMPOS:
                if campo not in cambio:
                    continue
                valor, otra = fijados.setdefault((asignatura, campo), (cambio[campo], clave))
                if valor != cambio[campo]:
                    errores.append(f"{otra} y {clave} se contradicen en {asignatura} ({campo}): "
                                   "marca una como «alternativa»")
        for o in p["optatividad"]:
            lugar = (o["curso"], o["semestre"])
            opt[lugar] = opt.get(lugar, 0) + o["creditos"]
    for (asignatura, campo), (valor, _) in fijados.items():
        if asignatura in plan:
            plan[asignatura][campo] = valor
    for asignatura in eliminadas:
        plan.pop(asignatura, None)
    return plan, [{"curso": c, "semestre": s, "creditos": n} for (c, s), n in sorted(opt.items()) if n]


def tabla(cabecera, filas):
    filas = [cabecera, ["---"] * len(cabecera), *filas]
    return "\n".join("| " + " | ".join(map(str, f)) + " |" for f in filas)


def enlace(a, base=""):
    return f"[{a.get('titulo') or a['nombre']}]({base}{a['ruta']})"


def balance(asignaturas, optatividad):
    """Créditos por curso y carácter."""
    b = {c: dict.fromkeys(CARACTERES, 0) for c in ORDINAL}
    for a in asignaturas:
        if a["caracter"] != "OP":
            b[a["cursos"][0]][a["caracter"]] += a["creditos"]
    for o in optatividad:
        b[o["curso"]]["OP"] += o["creditos"]
    return b


def balance_semestres(asignaturas, optatividad):
    """Créditos por (curso, semestre); las anuales cuentan mitad y mitad."""
    b = {(c, s): 0 for c in ORDINAL for s in (1, 2)}
    for a in asignaturas:
        if a["caracter"] != "OP":
            for s in (1, 2):
                b[a["cursos"][0], s] += {"anual": a["creditos"] / 2, s: a["creditos"]}.get(a["semestre"], 0)
    for o in optatividad:
        b[o["curso"], o["semestre"]] += o["creditos"]
    return b


def problemas(asignaturas, optatividad):
    b = balance(asignaturas, optatividad)
    res = [f"{c}.º suma {sum(f.values())} ECTS, no 60" for c, f in b.items() if sum(f.values()) != 60]
    res += [f"el semestre {s} de {c}.º suma {n:g} ECTS, no 30"
            for (c, s), n in balance_semestres(asignaturas, optatividad).items() if n != 30]
    if totales(b)["FB"] < 60:
        res.append(f"la formación básica baja a {totales(b)['FB']} ECTS")
    return res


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


def filas_cambios(claves, propuestas, vig, prop, base=""):
    """Una fila por asignatura: enlace, situación vigente y situación propuesta."""
    filas = []
    for k in claves:
        v, p = vig.get(k), prop.get(k)
        contenidos = {c for x in propuestas for c in x["cambios"].get(k, {}).get("contenido", [])}
        despues = describir(p)
        if contenidos:
            nuevos = "nuevo contenido: " + ", ".join(CONTENIDOS[c] for c in CONTENIDOS if c in contenidos)
            despues = nuevos if v == p else f"{despues}; {nuevos}"
        filas.append([enlace(p or v, base), describir(v), "se elimina" if p is None else despues])
    return filas


def tabla_creditos(vigente, propuesto):
    """Solo las filas que cambian."""
    bv, bp = balance(*vigente), balance(*propuesto)
    sv, sp = balance_semestres(*vigente), balance_semestres(*propuesto)
    tv, tp = totales(bv), totales(bp)
    filas = [(f"{c}.º curso", sum(bv[c].values()), sum(bp[c].values())) for c in bv]
    filas += [(f"{c}.º, semestre {s}", sv[c, s], sp[c, s]) for c, s in sv]
    filas += [(CARACTERES[k], tv[k], tp[k]) for k in CARACTERES]
    filas += [("Total", sum(tv.values()), sum(tp.values()))]
    filas = [[n, f"{a:g}", f"{d:g}", f"{d - a:+g}"] for n, a, d in filas if a != d]
    if not filas:
        return "Los créditos por curso, semestre y carácter no cambian."
    return tabla(["Créditos", "Vigente", "Propuesto", "Diferencia"], filas)


def seccion_comparativa(propuestas, vigente, propuesto):
    if not propuestas:
        return "Todavía no hay propuestas activas: el plan propuesto coincide con el vigente."
    vig, prop = vigente[0], propuesto[0]
    claves = sorted({k for p in propuestas for k in p["cambios"]})
    filas = filas_cambios(claves, propuestas, vig, prop)
    for k, fila in zip(claves, filas):
        fila.append("<br>".join(enlace(p) for p in propuestas if k in p["cambios"]))
    return "\n\n".join(["## Cambios por asignatura",
                        tabla(["Asignatura", "Vigente", "Propuesto", "Propuestas"], filas),
                        "## Balance de créditos",
                        tabla_creditos((vig.values(), vigente[1]), (prop.values(), propuesto[1]))])


def votar(p):
    return f"[Votar]({REPO}/issues/{p['votacion']})" if p.get("votacion") else "—"


def relacionadas(clave, propuestas):
    """Otras propuestas no descartadas que afectan a las mismas asignaturas."""
    return [p for k, p in propuestas.items() if k != clave and p["estado"] != "descartada"
            and set(p["cambios"]) & set(propuestas[clave]["cambios"])]


def seccion_ficha(p, otras, vigente, aislada):
    vig, prop = vigente[0], aislada[0]
    partes = [f"**Estado:** {p['estado']} · {votar(p)}"]
    if otras:
        partes.append("**Comparte asignaturas con:** "
                      + ", ".join(f"{enlace(o, '../')} ({o['estado']})" for o in otras))
    partes.append("## Efecto sobre el plan vigente")
    if p["cambios"]:
        partes.append(tabla(["Asignatura", "Vigente", "Propuesto"],
                            filas_cambios(p["cambios"], [p], vig, prop, "../")))
    partes.append(tabla_creditos((vig.values(), vigente[1]), (prop.values(), aislada[1])))
    return "\n\n".join(partes)


def seccion_indice(propuestas, notas):
    if not propuestas:
        return "Todavía no hay ninguna."
    return tabla(["Propuesta", "Estado", "Asignaturas", "Votación"], [
        [f"[{p['titulo']}]({k}.md)", p["estado"],
         ", ".join(enlace(notas[a], "../") for a in p["cambios"]) or "—", votar(p)]
        for k, p in propuestas.items()])


def actualizar_nota(nota, propias, comprobar):
    """Reescribe el apartado «Cambios propuestos», siempre el último de la nota."""
    ruta = RAIZ / nota["ruta"]
    texto = ruta.read_text(encoding="utf-8")
    titulo = "## Cambios propuestos\n"
    if texto.count(titulo) != 1:
        errores.append(f"{nota['ruta']}: debe tener un apartado «Cambios propuestos»")
        return
    lista = "\n".join(f"- {enlace(p, '../')} ({p['estado']})" for p in propias) or "Ninguno por ahora."
    escribir(ruta, texto, texto.split(titulo)[0] + titulo + f"\n{lista}\n", comprobar)


def actualizar(nombre, contenido, comprobar):
    ruta = RAIZ / nombre
    texto = ruta.read_text(encoding="utf-8")
    if texto.count(INICIO) != 1 or texto.count(FIN) != 1:
        errores.append(f"{nombre}: faltan las marcas de contenido generado")
        return
    antes, resto = texto.split(INICIO)
    nuevo = f"{antes}{INICIO}\n\n{contenido}\n\n{FIN}{resto.split(FIN)[1]}"
    escribir(ruta, texto, nuevo, comprobar)


def escribir(ruta, texto, nuevo, comprobar):
    nombre = ruta.relative_to(RAIZ)
    if nuevo == texto:
        return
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
    optatividad = yaml.safe_load((RAIZ / "planes.yml").read_text(encoding="utf-8"))["optatividad"]
    notas = leer_asignaturas()
    propuestas = leer_propuestas(notas)
    if not errores:
        activas = {k: p for k, p in propuestas.items() if p["estado"] in ACTIVAS}
        vigente = aplicar(notas, optatividad, {})
        propuesto = aplicar(notas, optatividad, activas)
        aisladas = {k: aplicar(notas, optatividad, {k: p}) for k, p in propuestas.items()}
    if not errores:
        plan_v, plan_p = (vigente[0].values(), vigente[1]), (propuesto[0].values(), propuesto[1])
        if totales(balance(*plan_v)) != OFICIAL:
            errores.append(f"El plan vigente no coincide con el BOE: {totales(balance(*plan_v))}")
        errores.extend(f"Plan vigente: {x}" for x in problemas(*plan_v))
        # Una propuesta puede estar a medias mientras se debate: solo avisa.
        avisos.extend(f"Plan propuesto: {x}" for x in problemas(*plan_p))
        for k, (asignaturas, opt) in aisladas.items():
            if propuestas[k]["estado"] != "descartada":
                avisos.extend(f"{k}, por sí sola: {x}" for x in problemas(asignaturas.values(), opt))
            ficha = seccion_ficha(propuestas[k], relacionadas(k, propuestas), vigente, (asignaturas, opt))
            actualizar(f"propuestas/{k}.md", ficha, comprobar)
        actualizar("plan-vigente.md", seccion_plan(*plan_v), comprobar)
        actualizar("plan-propuesto.md", seccion_plan(*plan_p), comprobar)
        actualizar("comparativa.md", seccion_comparativa(list(activas.values()), vigente, propuesto), comprobar)
        actualizar("propuestas/README.md", seccion_indice(propuestas, notas), comprobar)
        for k, n in notas.items():
            propias = [p for p in propuestas.values() if k in p["cambios"] and p["estado"] != "descartada"]
            actualizar_nota(n, propias, comprobar)
    comprobar_enlaces()
    for a in avisos:
        print(f"Aviso: {a}")
    for e in errores:
        print(f"Error: {e}", file=sys.stderr)
    if not errores:
        print(f"Correcto: asignaturas: {len(notas)}, propuestas: {len(propuestas)}")
    return bool(errores)


if __name__ == "__main__":
    sys.exit(main())
