"""Anclajes, traslapos, despiece y cantidades del muro en voladizo, a partir del
refuerzo de muros.diseno.

- Arranques de la pantalla: gancho de 90° en la base, con ldh de C.12.5.2 por
  0.7 (C.12.5.3 a: recubrimiento lateral de 65 mm o más y 50 mm en la extensión
  del gancho), y traslapo Clase B de 1.3 ld sobre la base (C.12.15.1 y
  C.12.15.2: todas las barras se empalman en la sección de momento máximo).
- Puntera y talón: la barra pasa ld más allá de la sección crítica (la cara de
  la pantalla) y hacia el extremo del voladizo se ancla recta o con gancho. El
  refuerzo superior del talón usa psi_t = 1.3 si tiene más de 300 mm de concreto
  debajo (C.12.2.4).
- Dentellón: barras de la cara delantera ancladas con gancho en la base.
- Las barras longitudinales de más de 12 m llevan traslapos de 1.3 ld.

No incluye desperdicio, alambre ni juntas. Unidades: m, kg.
"""

from __future__ import annotations

import math

from ..estructural.barras import BARRAS, PESO_LINEAL
from ..estructural.despiece import longitud_desarrollo_gancho, longitud_desarrollo_recta
from .diseno import DisenoMuro

LARGO_COMERCIAL = 12.0  # [m]
REC_EXTREMOS = 0.05  # [m], en los extremos del muro y en la corona


def despiece_muro(d: DisenoMuro, longitud: float = 10.0) -> dict:
    """{"filas": cartilla de hierros (formato de estructural.tabla_despiece),
    "cantidades": acero y concreto, "anclajes": chequeos de desarrollo}."""
    if longitud <= 0:
        raise ValueError("La longitud del muro debe ser mayor que cero")
    m, mat = d.muro, d.materiales
    if not all("barra" in p for p in (d.pantalla, d.talon, d.puntera, d.llave) if p):
        raise ValueError("El refuerzo no cumple: ajuste los espesores antes del despiece")
    hb, p, B = m.espesor_base, m.puntera, m.B
    filas, anclajes = [], []

    def ld(barra, psi_t=1.0):
        return max(psi_t * longitud_desarrollo_recta(BARRAS[barra][0], mat.fc, mat.fy), 0.30)

    def ldh(barra):
        db = BARRAS[barra][0]
        return max(0.7 * longitud_desarrollo_gancho(db, mat.fc, mat.fy), 8 * db, 0.15)

    def cantidad(tramo, s):
        return math.ceil(round(tramo / s, 9)) + 1

    def fila(marca, uso, n, barra, largo, forma="recta"):
        filas.append({"marca": marca, "uso": uso, "cantidad": n, "barra": barra, "longitud": largo,
                      "forma": forma, "peso": n * largo * PESO_LINEAL[barra]})

    def ancla(uso, requerida, disponible, referencia):
        anclajes.append({"uso": uso, "requerida": requerida, "disponible": disponible,
                         "cumple": requerida <= disponible + 1e-9, "referencia": referencia})

    def longitudinal(marca, uso, n, barra):
        largo = longitud - 2 * REC_EXTREMOS
        empalmes = max(math.ceil(round(largo / LARGO_COMERCIAL, 9)) - 1, 0)
        fila(marca, uso, n, barra, largo + empalmes * 1.3 * ld(barra), "con traslapos" if empalmes else "recta")

    util = longitud - 2 * REC_EXTREMOS
    Hp = m.altura_pantalla

    # pantalla, cara trasera: arranque con gancho en la base y barra traslapada
    barra, s = d.pantalla["barra"], d.pantalla["s"]
    db, n = BARRAS[barra][0], cantidad(util, s)
    en_base, traslapo = hb - mat.rec_base_inferior, 1.3 * ld(barra)
    ancla("Arranque de la pantalla en la base", ldh(barra), en_base, "C.12.5")
    if traslapo < Hp - REC_EXTREMOS:
        fila("P1", "Pantalla, arranques", n, barra, 12 * db + en_base + traslapo, "gancho 90°")
        fila("P2", "Pantalla, cara trasera", n, barra, Hp - REC_EXTREMOS)
    else:
        traslapo = 0.0  # muro bajo: una sola barra hasta la corona
        fila("P1", "Pantalla, cara trasera", n, barra, 12 * db + en_base + Hp - REC_EXTREMOS, "gancho 90°")
    if d.vertical_delantero:
        v = d.vertical_delantero
        fila("P3", "Pantalla, cara delantera", cantidad(util, v["s"]), v["barra"],
             12 * v["db"] + en_base + Hp - REC_EXTREMOS, "gancho 90°")
    h = d.horizontal
    capas = 2 if h["caras"] == "en cada cara" else 1
    longitudinal("P4", "Pantalla, horizontal", capas * cantidad(Hp - REC_EXTREMOS, h["s"]), h["barra"])

    def voladizo(marca, uso, parte, vuelo, psi_t):
        """Barras transversales de la base que cubren un voladizo."""
        barra = parte["barra"]
        desarrollo, libre = ld(barra, psi_t), vuelo - REC_EXTREMOS
        gancho = 0.0
        if desarrollo > libre:
            gancho = 12 * BARRAS[barra][0]
            ancla(f"{uso}, hacia el extremo (con gancho)", ldh(barra), libre, "C.12.5")
        else:
            ancla(f"{uso}, hacia el extremo", desarrollo, libre, "C.12.2")
        interior = B - vuelo - REC_EXTREMOS
        ancla(f"{uso}, más allá de la pantalla", desarrollo, interior, "C.12.2")
        fila(marca, uso, cantidad(util, parte["s"]), barra, libre + gancho + min(desarrollo, interior),
             "gancho 90°" if gancho else "recta")

    if d.puntera:
        voladizo("B1", "Puntera, cara inferior", d.puntera, p, 1.0)
    superior = d.talon["cara"] == "superior"
    voladizo("B2", f"Talón, cara {d.talon['cara']}", d.talon, m.talon,
             1.3 if superior and hb - mat.rec_base_superior > 0.30 else 1.0)
    r = d.reparticion_base
    longitudinal("B3", "Base, repartición", cantidad(B - 2 * REC_EXTREMOS, r["s"]), r["barra"])
    if d.llave:
        barra = d.llave["barra"]
        ancla("Dentellón en la base", ldh(barra), hb - mat.rec_base_superior, "C.12.5")
        fila("D1", "Dentellón, cara delantera", cantidad(util, d.llave["s"]), barra,
             12 * BARRAS[barra][0] + hb - mat.rec_base_superior + m.llave - mat.rec_base_inferior, "gancho 90°")

    acero = sum(f["peso"] for f in filas)
    concreto = sum(s.area for s in m.secciones_concreto()) * longitud
    return {"filas": filas, "anclajes": anclajes, "traslapo": traslapo, "longitud": longitud,
            "cantidades": {"acero_kg": acero, "concreto_m3": concreto, "cuantia_kg_m3": acero / concreto}}
