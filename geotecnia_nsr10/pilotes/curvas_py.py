"""Pilote con carga lateral y curvas p-y (suelo no lineal).

Arena (phi > 0; API, O'Neill y Murchison, 1983), con carga estática:
    p = A pu tanh(k z y / (A pu)),    A = 3 - 0.8 z/D >= 0.9
    pu = min[(C1 z + C2 D) sigma'v, C3 D sigma'v]
C1, C2 y C3 salen de la cuña de Reese con alfa = phi/2, beta = 45 + phi/2 y
K0 = 0.4, iguales a los de FHWA GEC 9, apéndice A; k [kN/m3] es el módulo inicial, equivalente a nh.

Arcilla (phi = 0; Matlock, 1970), con carga estática:
    p = 0.5 pu (y/y50)^(1/3) <= pu,   y50 = 2.5 eps50 D
    pu = min(3 + sigma'v/cu + 0.5 z/D, 9) cu D

El pilote se resuelve con analisis_lateral y la rigidez secante k = p/y, que se
repite hasta que el desplazamiento no cambia. z se mide desde la superficie del
perfil. La cohesión de un suelo con fricción no se cuenta.
"""

from __future__ import annotations

import math

from ..suelo.perfil import PerfilSuelo
from .geometria import Pilote
from .lateral import ResultadoLateral, analisis_lateral


def pu_arena(z: float, D: float, phi: float, sigma: float) -> float:
    """Resistencia última [kN/m] de la arena a la profundidad z."""
    f = math.radians(phi)
    a, b = f / 2, math.pi / 4 + f / 2
    Kp, K0 = math.tan(b) ** 2, 0.4
    Ka = 1 / Kp
    C1 = math.tan(b) * (Kp * math.tan(a)
                        + K0 * (math.tan(f) * math.sin(b) * (1 / math.cos(a) + 1) - math.tan(a)))
    C2, C3 = Kp - Ka, Kp ** 2 * (Kp + K0 * math.tan(f)) - Ka
    return min(C1 * z + C2 * D, C3 * D) * sigma


def pu_arcilla(z: float, D: float, cu: float, sigma: float) -> float:
    """Resistencia última [kN/m] de la arcilla a la profundidad z."""
    return min(3 + sigma / cu + 0.5 * z / D, 9.0) * cu * D


def reaccion(perfil: PerfilSuelo, D: float, z: float, y: float, k: float, eps50: float) -> float:
    """p [kN/m] para un desplazamiento y >= 0 [m]."""
    e, sigma = perfil.estrato_en(z), perfil.esfuerzo_efectivo(z)
    if e.phi > 0:
        Apu = max(3 - 0.8 * z / D, 0.9) * pu_arena(z, D, e.phi, sigma)
        return Apu * math.tanh(k * z * y / Apu) if Apu > 0 else 0.0
    if e.c <= 0:
        return 0.0
    return pu_arcilla(z, D, e.c, sigma) * min(0.5 * (y / (2.5 * eps50 * D)) ** (1 / 3), 1.0)


def analisis_py(pilote: Pilote, perfil: PerfilSuelo, H: float, M: float = 0.0, k: float = 10000.0,
                eps50: float = 0.01, cabeza: str = "libre") -> ResultadoLateral:
    """Como analisis_lateral, con curvas p-y según cada estrato.

    k: módulo inicial de las arenas [kN/m3]. eps50: deformación de las arcillas
    a la mitad de la resistencia (0.02 blanda, 0.01 media, 0.005 firme).
    """
    if k <= 0 or not 0 < eps50 <= 0.1:
        raise ValueError("k debe ser mayor que cero y eps50 debe estar entre 0 y 0.1")
    if pilote.z_punta > perfil.profundidad_total + 1e-6:
        raise ValueError("El perfil no llega hasta la punta del pilote")
    n = max(50, math.ceil(pilote.L / 0.1))
    h, D = pilote.L / n, pilote.D
    ys = [1e-4] * (n + 1)

    def secante(z: float) -> float:
        t = min(max((z - pilote.z_cabeza) / h, 0.0), n - 1e-9)
        i = int(t)
        y = max(abs(ys[i] + (ys[i + 1] - ys[i]) * (t - i)), 1e-7)
        return reaccion(perfil, D, z, y, k, eps50) / y

    for _ in range(400):
        r = analisis_lateral(pilote, H, M, k=secante, cabeza=cabeza, n_elementos=n)
        cambio = max(abs(a - b) for a, b in zip(r.y, ys))
        tope = max(abs(y) for y in r.y)
        if tope > D:
            raise ValueError("El pilote se desplaza más que su diámetro: la carga lateral supera la resistencia "
                             "del suelo")
        if cambio <= 1e-4 * tope:
            r.modelo = "py"
            return r
        ys = r.y
    raise ValueError("El cálculo con curvas p-y no converge: la carga lateral está cerca de la resistencia del suelo")
