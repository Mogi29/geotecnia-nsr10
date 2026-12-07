"""Plano DXF de la zapata aislada: planta, corte A-A, refuerzo, cartilla y notas.

El modelo está en metros a tamaño real, dentro de una hoja A3 a la escala del
plano; la presentación "A3" ya trae la ventana a esa escala. Necesita ezdxf.
"""

from __future__ import annotations

import io
from datetime import date

from .diseno import Columna, Materiales, Opciones, ResultadoZapata

ESCALAS = (20, 25, 50, 75, 100, 125)
CAPAS = {  # capa: (color, espesor de línea en centésimas de mm)
    "CONCRETO": (7, 50), "ACERO": (1, 35), "COTAS": (8, 13), "TEXTOS": (7, 18), "EJES": (4, 13), "TERRENO": (34, 25),
    "FORMATO": (7, 35)}


def posiciones_barras(r: ResultadoZapata, eje: str, recubrimiento: float) -> dict[str, list[float]]:
    """{marca: coordenadas} de las barras paralelas a B (eje "x", coordenada y) o a L (eje "y", coordenada x)."""
    ancho, lado = (r.L, r.B) if eje == "x" else (r.B, r.L)
    ref = r.refuerzo_x if eje == "x" else r.refuerzo_y
    marca = eje.upper()

    def uniforme(n, s):
        return [(i - (n - 1) / 2) * s for i in range(n)]
    if not r.banda or lado > ancho:
        return {marca: uniforme(ref["n"], ref["s"])}
    banda, ext = r.banda["refuerzo_banda"], r.banda["refuerzo_exterior"]
    centro = uniforme(banda["n"], banda["s"])
    borde = ancho / 2 - recubrimiento - ext["db"] / 2
    s = (borde - centro[-1]) / ext["n"]  # la siguiente ya es la última de la banda
    fuera = [borde - i * s for i in range(ext["n"])]
    return {f"{marca}1": centro, f"{marca}2": sorted([-y for y in fuera] + fuera)}


def plano_zapata(r: ResultadoZapata, columna: Columna, materiales: Materiales = Materiales(), opciones: Opciones = Opciones(),
                 proyecto: str = "", autor: str = "", nombre: str = "Z-1") -> bytes:
    """Archivo DXF con los mismos columna, materiales y opciones con que se diseñó `r`."""
    import ezdxf
    from ezdxf.enums import TextEntityAlignment as Al

    B, L, h, c1, c2, Df, rec = r.B, r.L, r.h, columna.c1, columna.c2, opciones.Df, opciones.recubrimiento
    E = next((e for e in ESCALAS if max(B / 0.130, L / 0.165, max(Df, h) / 0.080) <= e), ESCALAS[-1])
    k = E / 1000  # metros del modelo por milímetro de papel

    doc = ezdxf.new("R2010", setup=["linetypes"])
    doc.units = ezdxf.units.M
    doc.header["$LASTSAVEDBY"] = autor
    doc.header["$LTSCALE"] = 10 * k
    doc.styles.new("ARIAL", dxfattribs={"font": "arial.ttf"})
    for capa, (color, espesor) in CAPAS.items():
        doc.layers.add(capa, color=color, lineweight=espesor, linetype="CENTER" if capa == "EJES" else "Continuous")
    doc.dimstyles.new("COTAS", dxfattribs={
        "dimtxsty": "ARIAL", "dimtxt": 2.5 * k, "dimtsz": 1.2 * k, "dimexo": 1.5 * k, "dimexe": 1.5 * k, "dimgap": 0.8 * k,
        "dimtad": 1, "dimzin": 0, "dimdsep": ord("."), "dimlunit": 2})
    m = doc.modelspace()

    def linea(puntos, capa, cerrada=False):
        m.add_lwpolyline(puntos, close=cerrada, dxfattribs={"layer": capa})

    def rect(x1, y1, x2, y2, capa):
        linea([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], capa, True)

    def texto(t, x, y, alto=2.5, al=Al.LEFT, capa="TEXTOS", giro=0.0):
        m.add_text(t, height=alto * k, rotation=giro, dxfattribs={"layer": capa, "style": "ARIAL"}).set_placement((x, y), align=al)

    def cota(p1, p2, distancia, giro=0):
        base = (p1[0], p1[1] + distancia * k) if giro == 0 else (p1[0] + distancia * k, p1[1])
        valor = abs(p2[0] - p1[0]) if giro == 0 else abs(p2[1] - p1[1])
        decimales = 2 if abs(valor - round(valor, 2)) < 1e-6 else 3
        m.add_linear_dim(base=base, p1=p1, p2=p2, angle=giro, dimstyle="COTAS", override={"dimdec": decimales},
                         dxfattribs={"layer": "COTAS"}).render()

    filas = {f["marca"]: f for f in r.despiece}

    def rotulo_barras(marca, coordenadas):
        f = filas[marca]
        # en las franjas exteriores, la separación dentro de cada una
        s = coordenadas[1] - coordenadas[0]
        donde = {"1": " en la banda central", "2": " en las franjas exteriores"}.get(marca[1:], "")
        return f"{marca}: {f['cantidad']} {f['barra']} c/{s * 100:.0f} cm, L = {f['longitud']:.2f} m{donde}"

    # ---- Planta, con el centro de la zapata en (xp, yp)
    xp, yp = 110 * k, 165 * k
    rect(xp - B / 2, yp - L / 2, xp + B / 2, yp + L / 2, "CONCRETO")
    rect(xp - c1 / 2, yp - c2 / 2, xp + c1 / 2, yp + c2 / 2, "CONCRETO")
    barras_x, barras_y = posiciones_barras(r, "x", rec), posiciones_barras(r, "y", rec)
    for ys in barras_x.values():
        for y in ys:
            linea([(xp - B / 2 + rec, yp + y), (xp + B / 2 - rec, yp + y)], "ACERO")
    for xs in barras_y.values():
        for x in xs:
            linea([(xp + x, yp - L / 2 + rec), (xp + x, yp + L / 2 - rec)], "ACERO")
    for dx, dy in ((B / 2 + 4 * k, 0), (0, L / 2 + 4 * k)):
        linea([(xp - dx, yp - dy), (xp + dx, yp + dy)], "EJES")
    izq, abajo = xp - B / 2, yp - L / 2
    for a, b, distancia in ((0, (B - c1) / 2, -9), ((B - c1) / 2, (B + c1) / 2, -9), ((B + c1) / 2, B, -9), (0, B, -17)):
        cota((izq + a, abajo), (izq + b, abajo), distancia)
    for a, b, distancia in ((0, (L - c2) / 2, -9), ((L - c2) / 2, (L + c2) / 2, -9), ((L + c2) / 2, L, -9), (0, L, -17)):
        cota((izq, abajo + a), (izq, abajo + b), distancia, 90)
    for lado in (-1, 1):  # marcas del corte
        x = xp + lado * (B / 2 + 25 * k)
        linea([(x - 3 * k, yp), (x + 3 * k, yp)], "TEXTOS")
        texto("A", x, yp + 1.5 * k, 4, Al.BOTTOM_CENTER)
    y = abajo - 25 * k
    for marca, coordenadas in {**barras_x, **barras_y}.items():
        texto(rotulo_barras(marca, coordenadas), xp, y, 2.5, Al.MIDDLE_CENTER, "ACERO")
        y -= 4.5 * k
    texto(f"PLANTA {nombre}", xp, yp + L / 2 + 15 * k, 4, Al.BOTTOM_CENTER)
    texto(f"Escala 1:{E}", xp, yp + L / 2 + 10 * k, 2.5, Al.BOTTOM_CENTER)

    # ---- Corte A-A paralelo a B, con la base en y = yc
    xc, yc = 310 * k, 175 * k
    tope = max(Df, h + 0.30)  # la columna llega al terreno
    rect(xc - B / 2, yc, xc + B / 2, yc + h, "CONCRETO")
    for lado in (-1, 1):
        linea([(xc + lado * c1 / 2, yc + h), (xc + lado * c1 / 2, yc + tope + 4 * k)], "CONCRETO")
        linea([(xc + lado * c1 / 2, yc + Df), (xc + lado * (B / 2 + 12 * k), yc + Df)], "TERRENO")
    fx = r.despiece[0]
    db_x, gancho = r.refuerzo_x["db"], fx["gancho"]
    y = yc + rec + db_x / 2
    barra = [(xc - B / 2 + rec, y), (xc + B / 2 - rec, y)]
    if gancho:
        barra = [(barra[0][0], y + gancho), *barra, (barra[1][0], y + gancho)]
    linea(barra, "ACERO")
    for marca, xs in barras_y.items():
        db = (r.refuerzo_y if len(marca) == 1 else r.banda["refuerzo_banda" if marca[1] == "1" else "refuerzo_exterior"])["db"]
        for x in xs:
            m.add_circle((xc + x, yc + rec + db_x + db / 2), db / 2, dxfattribs={"layer": "ACERO"})
    t = r.transferencia
    y = yc + rec + db_x + r.refuerzo_y["db"]
    for lado in (-1, 1):  # espigas, con la pata hacia el centro de la columna (C.21.12.2.2)
        x = xc + lado * (c1 / 2 - 0.05)
        linea([(x - lado * min(0.15, c1 / 2 - 0.06), y), (x, y), (x, yc + tope + 4 * k)], "ACERO")
    derecha = xc + B / 2
    cota((xc - B / 2, yc), (derecha, yc), -9)
    cota((derecha, yc), (derecha, yc + h), 9, 90)
    cota((derecha, yc), (derecha, yc + Df), 17, 90)
    cota((xc - c1 / 2, yc + tope + 4 * k), (xc + c1 / 2, yc + tope + 4 * k), 5)
    texto(f"Espigas: {t['n']} {t['barra']}", xc - c1 / 2 - 3 * k, yc + h + 4 * k, 2.5, Al.BOTTOM_RIGHT, "ACERO")
    texto("Terreno", xc - B / 2 - 12 * k, yc + Df + 1 * k, 2.5, Al.BOTTOM_LEFT, "TERRENO")
    texto("CORTE A-A", xc, yc - 18 * k, 4, Al.TOP_CENTER)
    texto(f"Escala 1:{E}", xc, yc - 24 * k, 2.5, Al.TOP_CENTER)

    # ---- Cartilla de hierros
    x0, y0, fila = 222 * k, 138 * k, 6 * k
    columnas = [("Marca", 18), ("Cant.", 18), ("Barra", 18), ("Recto [m]", 26), ("Gancho [m]", 28), ("Longitud [m]", 30),
                ("Peso [kg]", 27)]
    tabla = [[c for c, _ in columnas]] + [
        [f["marca"], str(f["cantidad"]), f["barra"], f"{f['tramo_recto']:.2f}", f"2 x {f['gancho']:.2f}" if f["gancho"] else "-",
         f"{f['longitud']:.2f}", f"{f['peso']:.1f}"] for f in r.despiece]
    texto("CARTILLA DE HIERROS", x0, y0 + 2 * k, 3.5)
    ancho = sum(a for _, a in columnas) * k
    for i, valores in enumerate(tabla):
        rect(x0, y0 - (i + 1) * fila, x0 + ancho, y0 - i * fila, "FORMATO")
        x = x0
        for valor, (_, a) in zip(valores, columnas):
            texto(valor, x + a * k / 2, y0 - (i + 0.5) * fila, 2.5, Al.MIDDLE_CENTER)
            x += a * k
    y = y0 - len(tabla) * fila - 5 * k
    cant = r.cantidades
    texto(f"Acero: {cant['acero_kg']:.1f} kg    Concreto: {cant['concreto_m3']:.2f} m³    Cuantía: {cant['cuantia_kg_m3']:.1f} kg/m³",
          x0, y)

    # ---- Notas
    notas = [
        "Dimensiones en metros. Barras en octavos de pulgada.",
        f"Concreto f'c = {materiales.fc:g} MPa. Acero fy = {materiales.fy:g} MPa.",
        f"Recubrimiento contra el suelo: {rec * 100:g} cm.",
        f"Presión admisible: {r.planta['q_adm']:.0f} kPa, por confirmar en la excavación.",
        f"Espigas {t['n']} {t['barra']} (C.15.8), con al menos {t['ldc']:.2f} m dentro de la zapata. No están en la cartilla, igual que "
        "el refuerzo de la columna.",
        "Incluye las combinaciones de sismo de B.2.3 y B.2.4." if r.sismo else "NO INCLUYE VERIFICACIÓN SÍSMICA.",
        *(a for a in r.avisos if a.startswith("Zapata rectangular: en la banda")),
    ]
    m.add_mtext("NOTAS\\P" + "\\P".join(f"{i}. {n}" for i, n in enumerate(notas, 1)), dxfattribs={
        "layer": "TEXTOS", "style": "ARIAL", "char_height": 2.5 * k, "width": 180 * k, "insert": (x0, y - 6 * k), "attachment_point": 1})
    if not r.cumple:
        texto("NO CUMPLE: NO CONSTRUIR", xp, 270 * k, 8, Al.MIDDLE_CENTER, "ACERO")

    # ---- Formato A3 y rótulo
    rect(0, 0, 420 * k, 297 * k, "FORMATO")
    rect(10 * k, 10 * k, 410 * k, 287 * k, "FORMATO")
    x = 10
    for titulo, valor, a in (("PROYECTO", proyecto, 140), ("CONTENIDO", f"Zapata {nombre}: planta, corte y refuerzo", 110),
                             ("AUTOR", autor, 80), ("FECHA", date.today().strftime("%d/%m/%Y"), 35), ("ESCALA", f"1:{E}", 35)):
        rect(x * k, 10 * k, (x + a) * k, 28 * k, "FORMATO")
        texto(titulo, (x + 2) * k, 23.5 * k, 1.8)
        # shortcut: un nombre muy largo se achica en una sola línea, pasar a MTEXT si molesta
        texto(valor, (x + 2) * k, 15 * k, min(3.5, (a - 4) / max(len(valor), 1) / 0.75))
        x += a

    hoja = doc.layout("Layout1")
    hoja.page_setup(size=(420, 297), margins=(0, 0, 0, 0), units="mm")
    hoja.add_viewport(center=(210, 148.5), size=(420, 297), view_center_point=(210 * k, 148.5 * k), view_height=297 * k)
    for ventana in hoja.query("VIEWPORT"):
        ventana.dxf.layer = "0"  # AUDIT de AutoCAD marca error si la ventana de la hoja está en otra capa
    doc.layouts.rename("Layout1", "A3")
    doc.set_modelspace_vport(height=310 * k, center=(210 * k, 148.5 * k))
    salida = io.StringIO()
    doc.write(salida)
    return salida.getvalue().encode("utf-8")
