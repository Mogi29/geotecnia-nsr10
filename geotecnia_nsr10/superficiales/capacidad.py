"""Capacidad portante de cimentaciones superficiales.

Ecuación general de capacidad portante (Meyerhof, 1963) con:
- Factores de capacidad: Nq (Prandtl-Reissner), Nc (Prandtl), Ngamma (Vesić, 1973)
- Factores de forma: De Beer (1970)
- Factores de profundidad: Hansen (1970)

Referencia: Das, B. M. "Principios de ingeniería de cimentaciones", cap. 3.

Con un perfil de suelo (capacidad_portante_perfil) se tiene en cuenta el
nivel freático y los estratos, generalizando los tres casos de Das:
- Sobrecarga: q = sigma'_v(Df), esfuerzo efectivo al nivel de desplante.
- Peso unitario del término de Ngamma: promedio efectivo en la zona de
  falla, de Df a Df + B:  gamma_eq = [sigma'_v(Df + B) - sigma'_v(Df)] / B.
  Con el NF sobre la base da gamma' (caso I); con el NF a una distancia d
  bajo la base da gamma' + (d/B)(gamma - gamma') (caso II); con d >= B da
  gamma (caso III).

Estrato de apoyo sobre uno más débil a una distancia H bajo la base
(Meyerhof y Hanna; Das, Ec. 4.15 a 4.20), falla por punzonamiento del estrato
de arriba, escrita con esfuerzos efectivos:
  qu = qb + (1 + B/L) (2 ca H/B) + (1 + B/L) H (s'(Df) + s'(Df + H)) Ks tan(phi1)/B
       - [s'(Df + H) - s'(Df)]  <= qt
qb es la capacidad del estrato de abajo en Df + H con factores de forma, qt la
del estrato de apoyo, y Ks y ca/c1 salen de las Figuras 4.9 y 4.10 digitalizadas,
según phi1 y q2/q1.

Estrato de apoyo sobre uno más firme a una distancia H < B (Meyerhof y Hanna; Das):
  qu = qt + (qb - qt) (1 - H/B)²
con qb la capacidad de la misma zapata en el suelo de abajo. La superficie de falla
llega hasta B en arena suelta y arcilla y hasta 2B en arena densa; se usa B, que es
conservador.

Unidades: kN, m, kPa, grados.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..suelo import PerfilSuelo


@dataclass
class ParametrosSuelo:
    """Parámetros del suelo de fundación."""

    c: float  # cohesión [kPa]
    phi: float  # ángulo de fricción interna [grados]
    gamma: float  # peso unitario del suelo [kN/m3]
    FS: float = 3.0  # factor de seguridad sobre la capacidad última


def factores_capacidad(phi: float) -> tuple[float, float, float]:
    """Devuelve (Nc, Nq, Ngamma) para un ángulo de fricción phi en grados."""
    if phi < 0 or phi >= 50:
        raise ValueError("phi debe estar entre 0 y 50 grados")
    if phi == 0:
        return 5.14, 1.0, 0.0
    t = math.tan(math.radians(phi))
    Nq = math.exp(math.pi * t) * math.tan(math.radians(45 + phi / 2)) ** 2
    Nc = (Nq - 1) / t
    Ng = 2 * (Nq + 1) * t
    return Nc, Nq, Ng


def factores_forma(phi: float, B: float, L: float, Nc: float, Nq: float):
    """Factores de forma de De Beer. B es el lado menor."""
    B, L = min(B, L), max(B, L)
    t = math.tan(math.radians(phi))
    Fcs = 1 + (B / L) * (Nq / Nc)
    Fqs = 1 + (B / L) * t
    Fgs = 1 - 0.4 * (B / L)
    return Fcs, Fqs, Fgs


def factores_profundidad(phi: float, Df: float, B: float, Nc: float):
    """Factores de profundidad de Hansen. B es el lado menor."""
    k = Df / B if Df / B <= 1 else math.atan(Df / B)
    if phi == 0:
        return 1 + 0.4 * k, 1.0, 1.0
    p = math.radians(phi)
    Fqd = 1 + 2 * math.tan(p) * (1 - math.sin(p)) ** 2 * k
    Fcd = Fqd - (1 - Fqd) / (Nc * math.tan(p))
    return Fcd, Fqd, 1.0


def factores_inclinacion(phi: float, psi: float) -> tuple[float, float, float]:
    """Factores de inclinación de la carga (Meyerhof), con psi el ángulo de la
    resultante respecto a la vertical en grados:
        Fci = Fqi = (1 - psi/90)²,   Fgi = (1 - psi/phi)²  (cero si psi >= phi)."""
    psi = abs(psi)
    Fci = Fqi = (1 - psi / 90) ** 2
    Fgi = 0.0 if phi <= 0 or psi >= phi else (1 - psi / phi) ** 2
    return Fci, Fqi, Fgi


def capacidad_franja_inclinada(c: float, phi: float, gamma: float, q: float, B: float,
                               Df: float, psi: float) -> dict:
    """Capacidad portante última de una cimentación corrida (factores de forma
    iguales a 1) con carga inclinada psi grados respecto a la vertical:
        qu = c Nc Fcd Fci + q Nq Fqd Fqi + 1/2 gamma B Ng Fgd Fgi
    B es el ancho efectivo (B' = B - 2e si la carga es excéntrica) y los
    factores de profundidad se calculan con Df / B. Es la ecuación que usa
    Das para la base de los muros de contención."""
    if B <= 0:
        return {"qu": 0.0, "Nc": 0.0, "Nq": 0.0, "Ngamma": 0.0, "Fcd": 0.0, "Fqd": 0.0,
                "Fgd": 0.0, "Fci": 0.0, "Fqi": 0.0, "Fgi": 0.0}
    Nc, Nq, Ng = factores_capacidad(phi)
    Fcd, Fqd, Fgd = factores_profundidad(phi, Df, B, Nc)
    Fci, Fqi, Fgi = factores_inclinacion(phi, psi)
    qu = c * Nc * Fcd * Fci + q * Nq * Fqd * Fqi + 0.5 * gamma * B * Ng * Fgd * Fgi
    return {"qu": qu, "Nc": Nc, "Nq": Nq, "Ngamma": Ng, "Fcd": Fcd, "Fqd": Fqd, "Fgd": Fgd,
            "Fci": Fci, "Fqi": Fqi, "Fgi": Fgi}


def _ecuacion_general(c: float, phi: float, q: float, gamma_eq: float,
                      B: float, L: float, Df: float, FS: float) -> dict:
    """Ecuación general de Meyerhof con la sobrecarga q y el peso unitario
    gamma_eq del término de Ngamma ya definidos."""
    if B <= 0 or L <= 0 or Df < 0:
        raise ValueError("Dimensiones inválidas")
    Bm = min(B, L)
    Nc, Nq, Ng = factores_capacidad(phi)
    Fcs, Fqs, Fgs = factores_forma(phi, B, L, Nc, Nq)
    Fcd, Fqd, Fgd = factores_profundidad(phi, Df, Bm, Nc)

    qu = (
        c * Nc * Fcs * Fcd
        + q * Nq * Fqs * Fqd
        + 0.5 * gamma_eq * Bm * Ng * Fgs * Fgd
    )
    return {
        "qu": qu,
        "q_adm": qu / FS,
        "FS": FS,
        "q": q, "gamma_eq": gamma_eq,
        "Nc": Nc, "Nq": Nq, "Ngamma": Ng,
        "Fcs": Fcs, "Fqs": Fqs, "Fgs": Fgs,
        "Fcd": Fcd, "Fqd": Fqd, "Fgd": Fgd,
    }


def capacidad_portante(suelo: ParametrosSuelo, B: float, L: float, Df: float) -> dict:
    """Capacidad portante última y admisible (bruta) de una zapata rectangular.

    Suelo homogéneo, carga vertical centrada, nivel freático profundo, sin
    inclinación. Devuelve un diccionario con qu, q_adm y los factores usados.
    """
    return _ecuacion_general(suelo.c, suelo.phi, suelo.gamma * Df, suelo.gamma,
                             B, L, Df, suelo.FS)


# Das, Figura 4.9: Ks para phi1 de 20° a 50° cada 5° y q2/q1 = 0, 0.2, 0.4 y 1
_KS = {0.0: (0.74, 0.91, 1.15, 1.49, 2.00, 2.88, 4.42), 0.2: (1.42, 1.78, 2.28, 3.00, 4.07, 5.93, 9.17),
       0.4: (2.15, 2.75, 3.51, 4.74, 6.96, 11.37, 18.51), 1.0: (2.99, 4.22, 5.64, 7.93, 12.17, 21.04, 39.33)}
# Das, Figura 4.10: ca/c1 para q2/q1 de 0 a 1 cada 0.1
_CA = (0.632, 0.716, 0.790, 0.852, 0.904, 0.940, 0.965, 0.982, 0.992, 0.998, 1.0)


def ks_punzonamiento(phi1: float, relacion: float) -> float:
    """Ks de Meyerhof y Hanna; con phi1 < 20° se usa el valor de 20°."""
    t = min(max((phi1 - 20) / 5, 0.0), 6 - 1e-9)
    i = int(t)
    xs = list(_KS)
    valores = [_KS[x][i] + (_KS[x][i + 1] - _KS[x][i]) * (t - i) for x in xs]
    r = min(max(relacion, 0.0), 1.0)
    for x1, x2, v1, v2 in zip(xs, xs[1:], valores, valores[1:]):
        if r <= x2:
            return v1 + (v2 - v1) * (r - x1) / (x2 - x1)
    raise AssertionError  # pragma: no cover


def adhesion_punzonamiento(relacion: float) -> float:
    """ca/c1 de Meyerhof y Hanna."""
    t = min(max(relacion, 0.0), 1.0) * 10
    i = min(int(t), 9)
    return _CA[i] + (_CA[i + 1] - _CA[i]) * (t - i)


def capacidad_estratificada(perfil: PerfilSuelo, B: float, L: float, Df: float) -> list[dict]:
    """Capacidad última por punzonamiento del estrato de apoyo hacia cada estrato
    más débil bajo la base (sin el límite qt). Lista vacía si no hay."""
    Bm, Lm = min(B, L), max(B, L)
    e1, s0 = perfil.estrato_en(Df), perfil.esfuerzo_efectivo(Df)
    fondo = perfil.profundidad_total

    def superficie(e, z):  # q1 y q2: cimentación corrida en la superficie (Ec. 4.15 y 4.16)
        Nc, _, Ng = factores_capacidad(e.phi)
        b = min(Bm, fondo - z)
        gamma = (perfil.esfuerzo_efectivo(z + b) - perfil.esfuerzo_efectivo(z)) / b
        return e.c * Nc + 0.5 * gamma * Bm * Ng, gamma
    q1 = superficie(e1, Df)[0]
    filas, z = [], 0.0
    for e, e2 in zip(perfil.estratos, perfil.estratos[1:]):
        z += e.espesor
        H = z - Df
        if H <= 1e-9 or (e2.c <= 0 and e2.phi <= 0):  # sin c ni phi no hay dato de resistencia
            continue
        q2, gamma2 = superficie(e2, z)
        if q2 >= q1:
            continue
        rel, sz = q2 / q1, perfil.esfuerzo_efectivo(z)
        Nc, Nq, Ng = factores_capacidad(e2.phi)
        Fcs, Fqs, Fgs = factores_forma(e2.phi, B, L, Nc, Nq)
        qb = e2.c * Nc * Fcs + sz * Nq * Fqs + 0.5 * gamma2 * Bm * Ng * Fgs
        Ks, ca = ks_punzonamiento(e1.phi, rel), adhesion_punzonamiento(rel) * e1.c
        forma = 1 + Bm / Lm
        qu = (qb + forma * 2 * ca * H / Bm + forma * H * (s0 + sz) * Ks * math.tan(math.radians(e1.phi)) / Bm
              - (sz - s0))
        filas.append({"H": H, "estrato": e2.nombre, "q2/q1": rel, "Ks": Ks, "ca": ca, "qb": qb, "qu": qu})
    return filas


def capacidad_portante_perfil(perfil: PerfilSuelo, B: float, L: float, Df: float,
                              FS: float = 3.0) -> dict:
    """Capacidad portante a partir de un perfil de suelo con nivel freático.

    c y phi son los del estrato en el nivel de desplante. Si el siguiente es más
    firme y está a menos de B, qu aumenta; si más abajo hay uno más débil, qu se
    limita con capacidad_estratificada. La sobrecarga es
    el esfuerzo efectivo en Df y el peso unitario del término de Ngamma es
    el promedio efectivo entre Df y Df + B (ver el encabezado del módulo).
    El perfil debe llegar al menos hasta Df + B.

    Además de lo que devuelve capacidad_portante, incluye `caso_nf`
    (descripción del caso de nivel freático), `estrato` y `avisos`.
    """
    if B <= 0 or L <= 0 or Df < 0:
        raise ValueError("Dimensiones inválidas")
    Bm = min(B, L)
    fondo = Df + Bm
    if fondo > perfil.profundidad_total + 1e-9:
        raise ValueError(
            f"El perfil llega a {perfil.profundidad_total:.2f} m y debe llegar al menos "
            f"hasta Df + B = {fondo:.2f} m (zona de falla bajo la zapata)."
        )
    estrato = perfil.estrato_en(Df)
    q = perfil.esfuerzo_efectivo(Df)
    gamma_eq = (perfil.esfuerzo_efectivo(fondo) - q) / Bm

    nf = perfil.nivel_freatico
    if nf is None:
        caso = "sin nivel freático en el perfil (caso III)"
    elif nf >= fondo:
        caso = "sin efecto: NF a más de B bajo la base (caso III)"
    elif nf <= Df:
        caso = "NF sobre el nivel de desplante (caso I)"
    else:
        caso = f"NF a {nf - Df:.2f} m bajo la base, menos que B (caso II)"

    avisos = []
    r = _ecuacion_general(estrato.c, estrato.phi, q, gamma_eq, B, L, Df, FS)
    r["qt"] = r["qu"]
    i = next(i for i, e in enumerate(perfil.estratos) if e is estrato)
    H = sum(e.espesor for e in perfil.estratos[:i + 1]) - Df
    if H < Bm - 1e-9 and i + 1 < len(perfil.estratos):
        e2, b = perfil.estratos[i + 1], min(Bm, perfil.profundidad_total - Df - H)
        gamma2 = (perfil.esfuerzo_efectivo(Df + H + b) - perfil.esfuerzo_efectivo(Df + H)) / b
        qb = _ecuacion_general(e2.c, e2.phi, q, gamma2, B, L, Df, FS)["qu"]
        if qb > r["qt"]:
            r["qu"] += (qb - r["qt"]) * (1 - H / Bm) ** 2
            r["q_adm"] = r["qu"] / FS
            r["firme"] = {"H": H, "estrato": e2.nombre, "qb": qb, "qu": r["qu"]}
    for x in capacidad_estratificada(perfil, B, L, Df):
        if x["qu"] < r["qu"]:
            r.update(qu=x["qu"], q_adm=x["qu"] / FS, estratificado=x)
    z = 0.0
    for e in perfil.estratos:
        if Df + 1e-9 < z < fondo - 1e-9 and e.c <= 0 and e.phi <= 0:
            avisos.append(f"El estrato {e.nombre or 'a ' + format(z, 'g') + ' m'} no tiene c ni phi: no se revisó el "
                          "punzonamiento hacia él (Meyerhof y Hanna).")
        z += e.espesor
    if "firme" in r and "estratificado" not in r:
        x = r["firme"]
        avisos.append(f"Hay un estrato más firme a {x['H']:.2f} m bajo la base ({x['estrato'] or 'sin nombre'}): "
                      f"qu sube de {r['qt']:.0f} a {r['qu']:.0f} kPa (Meyerhof y Hanna).")
    if "estratificado" in r:
        x = r["estratificado"]
        avisos.append(f"Gobierna un estrato más débil a {x['H']:.2f} m bajo la base ({x['estrato'] or 'sin nombre'}): "
                      f"qu baja de {r['qt']:.0f} a {r['qu']:.0f} kPa (Meyerhof y Hanna).")
    r.update({"caso_nf": caso, "estrato": estrato.nombre, "avisos": avisos})
    return r
