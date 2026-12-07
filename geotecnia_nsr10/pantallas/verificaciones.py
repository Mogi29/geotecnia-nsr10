"""Verificaciones de la pantalla que no salen del diagrama de presión neta.

- Estabilidad general: círculos que pasan por debajo de la punta, con las
  dovelas de taludes.circular. Bajo el nivel del agua de la excavación se usa gamma'; si
  afuera está más alta, la diferencia es presión de poros en las bases detrás de
  la pantalla, sin pérdidas por el flujo (conservador). FS mínimo de la NSR-10 
  (Tabla H.6.9-1): 1.50 permanente, 1.30 temporal.
- Sifonamiento del fondo si la excavación se bombea: gradiente de salida junto a
  una pantalla en un estrato profundo, i = h / (pi D) (Harr, 1962), con h la
  diferencia de nivel del agua y D el empotramiento. FS = i_cr / i, con
  i_cr = gamma' / gamma_w. Das recomienda un FS de 1.5.
- Reducción de momentos de Rowe (1952, 1957) para pantallas ancladas con soporte
  libre, leída de las figuras de Das: la pantalla flexible se deforma y el momento
  es menor que el teórico. Flexibilidad rho = 10.91e-7 H'^4 / (E I), con H' la
  longitud total en m, E en MPa e I en m4/m; en arcilla depende también del número
  de estabilidad Sn = 1.25 c / s y de alfa = L / H'. Fuera de las figuras, hacia
  el lado rígido, no se reduce.
- Tirante inyectado en arena (Das, Ec. 9.96): Pult = pi d l sigma'v K tan phi,
  con sigma'v en el centro del bulbo y K = K0 si se inyecta a presión o Ka si no.
  El bulbo empieza 1.5 m más allá de la cuña activa, que sale del punto de
  presión neta nula.

Unidades: m, kN, kPa, kN/m3, grados.
"""

from __future__ import annotations

import math

from ..suelo import Estrato, PerfilSuelo
from ..taludes import Talud, buscar_circulo_critico
from .tablestacas import ResultadoTablestaca, _raiz

# Rowe en arena: Md / Mmax según log rho (Das, figura de arena suelta y de arena densa o grava)
ROWE_ARENA = {"suelta": [(-3.475, 1.0), (-3.25, 0.81), (-3.0, 0.657), (-2.75, 0.537), (-2.5, 0.45), (-2.25, 0.394),
                         (-2.0, 0.378)],
              "densa": [(-4.0, 0.839), (-3.75, 0.722), (-3.5, 0.621), (-3.25, 0.536), (-3.0, 0.467), (-2.75, 0.414),
                        (-2.5, 0.378), (-2.25, 0.355), (-2.0, 0.35)]}
# Rowe en arcilla: {log rho: {alfa: Md / Mmax en cada Sn}}; la curva de alfa 0.8 y log rho -2.6 se prolongó bajo Sn = 0.5
_SN = (0.25, 0.30, 0.34, 0.40, 0.44, 0.50, 0.60, 0.80, 1.00, 1.20, 1.40, 1.75)
ROWE_ARCILLA = {
    -3.1: {0.6: (1.0, 0.832, 0.748, 0.691, 0.670, 0.647, 0.620, 0.585, 0.564, 0.550, 0.542, 0.536),
           0.7: (1.0, 0.953, 0.886, 0.826, 0.796, 0.763, 0.722, 0.671, 0.644, 0.628, 0.620, 0.614),
           0.8: (1.0, 1.0, 1.0, 0.972, 0.944, 0.907, 0.860, 0.790, 0.747, 0.716, 0.696, 0.675)},
    -2.6: {0.6: (1.0, 0.795, 0.720, 0.653, 0.623, 0.586, 0.552, 0.517, 0.495, 0.480, 0.472, 0.464),
           0.7: (1.0, 1.0, 0.983, 0.842, 0.786, 0.723, 0.654, 0.574, 0.534, 0.515, 0.507, 0.504),
           0.8: (1.0, 1.0, 1.0, 0.982, 0.961, 0.930, 0.878, 0.772, 0.667, 0.594, 0.583, 0.565)},
    -2.0: {0.6: (1.0, 1.0, 0.789, 0.610, 0.578, 0.550, 0.517, 0.480, 0.459, 0.445, 0.439, 0.435),
           0.7: (1.0, 1.0, 1.0, 0.875, 0.809, 0.736, 0.653, 0.559, 0.515, 0.496, 0.488, 0.485),
           0.8: (1.0, 1.0, 1.0, 1.0, 0.998, 0.969, 0.922, 0.829, 0.744, 0.666, 0.597, 0.522)}}


def _interpolar(x: float, puntos) -> float:
    """Interpolación lineal en [(x, y)]: 1 (sin reducción) antes del primer punto, el último valor después."""
    if x < puntos[0][0]:
        return 1.0
    for (x1, y1), (x2, y2) in zip(puntos, puntos[1:]):
        if x <= x2:
            return y1 + (y2 - y1) * (x - x1) / (x2 - x1)
    return puntos[-1][1]


def reduccion_rowe(r: ResultadoTablestaca, inercia: float, E: float = 207000.0, densidad: str = "suelta") -> dict:
    """Momento de diseño de una pantalla anclada: inercia en m4/m y E en MPa.
    densidad ("suelta" o "densa") de la arena bajo el fondo; en arcilla no se usa."""
    t = r.datos
    if t.ancla is None:
        raise ValueError("La reducción de Rowe es para pantallas ancladas")
    if inercia <= 0 or E <= 0:
        raise ValueError("La inercia y el módulo deben ser mayores que cero")
    log_rho = math.log10(10.91e-7 * r.longitud ** 4 / (E * inercia))
    if t.c is None:
        factor = _interpolar(log_rho, ROWE_ARENA[densidad])
    else:
        Sn, alfa = 1.25 * t.c / t.carga_dragado, (t.L1 + t.L2) / r.longitud
        # alfa al revés: antes de la primera curva (0.8) no hay reducción, después de la última (0.6) se usa la de 0.6
        factor = _interpolar(log_rho, [(k, _interpolar(-alfa, [(-a, _interpolar(Sn, list(zip(_SN, v))))
                                                               for a, v in sorted(curvas.items(), reverse=True)]))
                                       for k, curvas in sorted(ROWE_ARCILLA.items())])
    return {"log_rho": log_rho, "factor": factor, "M": factor * r.M_max}


class _CorteConPantalla(Talud):
    """Corte vertical cuyos círculos pasan por la punta de la pantalla o más abajo."""

    punta = 0.0
    h_agua = nivel = 0.0  # diferencia de agua y elevación del nivel freático detrás

    def suelo(self, x, y):
        c, phi, _ = super().suelo(x, y)
        return c, phi, self.perfil.gamma_w * min(self.h_agua, max(self.nivel - y, 0.0)) if x > 0 else 0.0

    def puntos_de_paso(self):
        return [(0.0, -self.punta - d * self.H) for d in (0.0, 0.1, 0.25, 0.5, 0.75, 1.0)]


def estabilidad_general(r: ResultadoTablestaca, sobrecarga: float = 0.0, metodo: str = "bishop") -> dict:
    """Círculo crítico bajo la punta: lo que devuelve buscar_circulo_critico, con el
    origen al pie de la excavación, más el "talud"."""
    t = r.datos
    H = t.L1 + t.L2
    seco, fondo = t.L2 - t.h_agua, 2 * (H + r.D)
    estratos = [Estrato(e, g, phi=t.phi) for e, g in [(t.L1, t.gamma), (t.h_agua, t.gamma_sat)] if e > 0]
    if t.c is None:
        estratos.append(Estrato(seco + fondo, t.gamma_sumergido, phi=t.phi))
    else:
        # el peso de la arcilla bajo el fondo casi se cancela en el momento respecto al centro: se usa el de la arena
        estratos += [Estrato(seco, t.gamma_sumergido, phi=t.phi)] if seco > 1e-9 else []
        estratos.append(Estrato(fondo, t.gamma_sumergido, c=t.c))
    corte = _CorteConPantalla(H, 90, PerfilSuelo(estratos, gamma_w=t.gamma_w), q=sobrecarga)
    corte.punta, corte.h_agua, corte.nivel = r.D, t.h_agua, t.L2
    return {**buscar_circulo_critico(corte, metodo), "talud": corte}


def sifonamiento(h: float, D: float, gamma_sat: float, gamma_w: float = 9.81) -> dict:
    """FS contra el sifonamiento con una diferencia de nivel del agua h."""
    if h < 0 or D <= 0 or gamma_sat <= gamma_w:
        raise ValueError("h no puede ser negativa, D debe ser mayor que cero y gamma_sat mayor que gamma_w")
    i, icr = h / (math.pi * D), (gamma_sat - gamma_w) / gamma_w
    return {"i": i, "i_critico": icr, "FS": icr / i if i > 0 else math.inf}


def disenar_tirante(r: ResultadoTablestaca, separacion: float, inclinacion: float = 15.0, diametro: float = 0.15,
                    FS: float = 2.0, inyectado: bool = True, fpu: float = 1860.0) -> dict:
    """Tirante de una pantalla anclada: carga, longitud libre y longitud del bulbo
    para el FS dado, y área del acero con T <= 0.60 fpu As (fpu en MPa)."""
    t = r.datos
    if t.ancla is None:
        raise ValueError("La pantalla no tiene ancla")
    if separacion <= 0 or diametro <= 0 or FS < 1 or not 0 <= inclinacion <= 45 or fpu <= 0:
        raise ValueError("Datos del tirante inválidos")
    psi, phi = math.radians(inclinacion), math.radians(t.phi)
    T = r.F_ancla * separacion / math.cos(psi)
    cuna = math.tan(math.pi / 4 - phi / 2)
    z_giro = t.L1 + t.L2 + r.L3
    libre = (z_giro - t.ancla) * cuna / (math.cos(psi) + cuna * math.sin(psi)) + 1.5
    K = 1 - math.sin(phi) if inyectado else r.Ka

    def sigma(l):
        z = t.ancla + (libre + l / 2) * math.sin(psi)
        return t.gamma * min(z, t.L1) + t.gamma_sumergido * max(z - t.L1, 0.0)

    def sobra(l):
        return math.pi * diametro * l * sigma(l) * K * math.tan(phi) - FS * T

    if sigma(1.0) <= 0:
        raise ValueError("El bulbo queda en la superficie: baje el ancla o inclínela")
    b = 1.0
    while sobra(b) < 0:
        b *= 2
    bulbo = _raiz(sobra, 0.0, b)
    if t.c is not None and t.ancla + (libre + bulbo) * math.sin(psi) > t.L1 + t.L2:
        raise ValueError("El bulbo entra en la arcilla, y la ecuación es para arena: suba el ancla o reduzca la inclinación")
    return {"T": T, "libre": libre, "bulbo": bulbo, "total": libre + bulbo, "sigma_v": sigma(bulbo), "K": K,
            "As": T / (0.60 * fpu) * 1000, "FS": FS}
