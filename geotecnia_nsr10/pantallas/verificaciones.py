"""Verificaciones de la pantalla que no salen del diagrama de presión neta.

- Estabilidad general: círculos que pasan por debajo de la punta, con las
  dovelas de taludes.circular. El agua está al mismo nivel a los dos lados, así
  que bajo el nivel freático se usa gamma' sin presión de poros. FS mínimo de la
  NSR-10 (Tabla H.6.9-1): 1.50 permanente, 1.30 temporal.
- Sifonamiento del fondo si la excavación se bombea: gradiente de salida junto a
  una pantalla en un estrato profundo, i = h / (pi D) (Harr, 1962), con h la
  diferencia de nivel del agua y D el empotramiento. FS = i_cr / i, con
  i_cr = gamma' / gamma_w. Das recomienda un FS de 1.5. El diagrama de presión
  neta no incluye el empuje de esa diferencia de agua.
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


class _CorteConPantalla(Talud):
    """Corte vertical cuyos círculos pasan por la punta de la pantalla o más abajo."""

    punta = 0.0

    def puntos_de_paso(self):
        return [(0.0, -self.punta - d * self.H) for d in (0.0, 0.1, 0.25, 0.5, 0.75, 1.0)]


def estabilidad_general(r: ResultadoTablestaca, sobrecarga: float = 0.0, metodo: str = "bishop") -> dict:
    """Círculo crítico bajo la punta: lo que devuelve buscar_circulo_critico, con el
    origen al pie de la excavación, más el "talud"."""
    t = r.datos
    H = t.L1 + t.L2
    sumergido = t.gamma_sat - t.gamma_w if t.nivel_freatico else t.gamma
    estratos = [Estrato(2 * (H + r.D) + H, sumergido, phi=t.phi)]
    if t.L1 > 0:
        estratos.insert(0, Estrato(t.L1, t.gamma, phi=t.phi))
    corte = _CorteConPantalla(H, 90, PerfilSuelo(estratos), q=sobrecarga)
    corte.punta = r.D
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
    sumergido = t.gamma_sat - t.gamma_w if t.nivel_freatico else t.gamma

    def sigma(l):
        z = t.ancla + (libre + l / 2) * math.sin(psi)
        return t.gamma * min(z, t.L1) + sumergido * max(z - t.L1, 0.0)

    def sobra(l):
        return math.pi * diametro * l * sigma(l) * K * math.tan(phi) - FS * T

    if sigma(1.0) <= 0:
        raise ValueError("El bulbo queda en la superficie: baje el ancla o inclínela")
    b = 1.0
    while sobra(b) < 0:
        b *= 2
    bulbo = _raiz(sobra, 0.0, b)
    return {"T": T, "libre": libre, "bulbo": bulbo, "total": libre + bulbo, "sigma_v": sigma(bulbo), "K": K,
            "As": T / (0.60 * fpu) * 1000, "FS": FS}
