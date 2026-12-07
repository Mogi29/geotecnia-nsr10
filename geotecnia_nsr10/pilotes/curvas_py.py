"""Pilote o grupo de pilotes con carga lateral y curvas p-y (suelo no lineal).

Arena (phi > 0; API, O'Neill y Murchison, 1983):
    p = A pu tanh(k z y / (A pu)),    A = 3 - 0.8 z/D >= 0.9
    pu = min[(C1 z + C2 D) sigma'v, C3 D sigma'v]
C1, C2 y C3 salen de la cuña de Reese con alfa = phi/2, beta = 45 + phi/2 y
K0 = 0.4, iguales a los de FHWA GEC 9, apéndice A; k [kN/m3] es el módulo inicial, equivalente a nh.
Con carga cíclica A = 0.9 en toda la profundidad. Los dos valores de A siguen de cerca
los de Reese que trae GEC 9 (estática: de 2.9 en la superficie a 0.88 desde 5D; cíclica: de
0.7 a 1.1).

Arcilla (phi = 0; Matlock, 1970):
    p = 0.5 pu (y/y50)^(1/3) <= pu,   y50 = 2.5 eps50 D
    pu = min(3 + sigma'v/cu + 0.5 z/D, 9) cu D
Con carga cíclica p no pasa de 0.72 pu, que se alcanza con y = 3 y50. Por encima de la
profundidad crítica zr, donde pu llega a 9 cu D, baja en línea recta hasta
0.72 pu z/zr con y = 15 y50 y ahí se queda (GEC 9, apéndice A).

Grupo: la p de cada fila se multiplica por Pm, según su posición en la dirección de la
carga y la separación s/D (GEC 9 y AASHTO; las que van detrás trabajan menos):
    s = 3D: 0.8, 0.4 y 0.3 (tercera fila y siguientes);  s = 5D: 1.0, 0.85 y 0.7
con interpolación lineal, que se prolonga por debajo de 3D; desde 5D no cambia.

El pilote se resuelve con analisis_lateral y la rigidez secante k = p/y, que se
repite hasta que el desplazamiento no cambia. z se mide desde la superficie del
perfil. La cohesión de un suelo con fricción no se cuenta.
"""

from __future__ import annotations

import math

from ..suelo.perfil import PerfilSuelo
from .geometria import Pilote
from .lateral import ResultadoLateral, analisis_lateral
from .resortes import ResultadoResortes, grupo_resortes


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


def reaccion(perfil: PerfilSuelo, D: float, z: float, y: float, k: float, eps50: float,
             ciclica: bool = False) -> float:
    """p [kN/m] para un desplazamiento y >= 0 [m]."""
    e, sigma = perfil.estrato_en(z), perfil.esfuerzo_efectivo(z)
    if e.phi > 0:
        Apu = (0.9 if ciclica else max(3 - 0.8 * z / D, 0.9)) * pu_arena(z, D, e.phi, sigma)
        return Apu * math.tanh(k * z * y / Apu) if Apu > 0 else 0.0
    if e.c <= 0:
        return 0.0
    pu, t = pu_arcilla(z, D, e.c, sigma), y / (2.5 * eps50 * D)
    if ciclica and t > 3:
        z_zr = min((sigma / e.c + 0.5 * z / D) / 6, 1.0)
        return 0.72 * pu * (1 - (1 - z_zr) * min((t - 3) / 12, 1.0))
    return pu * min(0.5 * t ** (1 / 3), 0.72 if ciclica else 1.0)


def multiplicador_p(fila: int, s_D: float) -> float:
    """Pm de una fila (1: la delantera) con separación s/D en la dirección de la carga."""
    p3, p5 = ((0.8, 1.0), (0.4, 0.85), (0.3, 0.7))[min(fila, 3) - 1]
    return max(p3 + (p5 - p3) * (min(s_D, 5.0) - 3) / 2, 0.1)


def _secante(pilote: Pilote, perfil: PerfilSuelo, ys: list[float], k: float, eps50: float, ciclica: bool,
             Pm: float = 1.0):
    """Rigidez p/y [kN/m2] en función de la profundidad, para la deformada ys."""
    n = len(ys) - 1

    def secante(z: float) -> float:
        t = min(max((z - pilote.z_cabeza) * n / pilote.L, 0.0), n - 1e-9)
        i = int(t)
        y = max(abs(ys[i] + (ys[i + 1] - ys[i]) * (t - i)), 1e-7)
        return Pm * reaccion(perfil, pilote.D, z, y, k, eps50, ciclica) / y
    return secante


def _validar(pilote: Pilote, perfil: PerfilSuelo, k: float, eps50: float) -> None:
    if k <= 0 or not 0 < eps50 <= 0.1:
        raise ValueError("k debe ser mayor que cero y eps50 debe estar entre 0 y 0.1")
    if pilote.z_punta > perfil.profundidad_total + 1e-6:
        raise ValueError("El perfil no llega hasta la punta del pilote")


NO_CONVERGE = "El cálculo con curvas p-y no converge: la carga lateral está cerca de la resistencia del suelo"
NO_RESISTE = "El pilote se desplaza más que su diámetro: la carga lateral supera la resistencia del suelo"


def analisis_py(pilote: Pilote, perfil: PerfilSuelo, H: float, M: float = 0.0, k: float = 10000.0,
                eps50: float = 0.01, cabeza: str = "libre", ciclica: bool = False) -> ResultadoLateral:
    """Como analisis_lateral, con curvas p-y según cada estrato.

    k: módulo inicial de las arenas [kN/m3]. eps50: deformación de las arcillas
    a la mitad de la resistencia (0.02 blanda, 0.01 media, 0.005 firme). ciclica: curvas de carga cíclica (oleaje,
    viento o sismo) en vez de las de carga estática.
    """
    _validar(pilote, perfil, k, eps50)
    n = max(50, math.ceil(pilote.L / 0.1))
    ys = [1e-4] * (n + 1)
    for _ in range(400):
        r = analisis_lateral(pilote, H, M, k=_secante(pilote, perfil, ys, k, eps50, ciclica), cabeza=cabeza, n_elementos=n)
        cambio = max(abs(a - b) for a, b in zip(r.y, ys))
        tope = max(abs(y) for y in r.y)
        if tope > pilote.D:
            raise ValueError(NO_RESISTE)
        if cambio <= 1e-4 * tope:
            r.modelo = "py"
            return r
        ys = r.y
    raise ValueError(NO_CONVERGE)


def grupo_py(pilote: Pilote, perfil: PerfilSuelo, xs: list[float], kv: float, V: float, H: float = 0.0, M: float = 0.0,
             k: float = 10000.0, eps50: float = 0.01, ciclica: bool = False, union: str = "empotrada") -> ResultadoResortes:
    """Como grupo_resortes, con curvas p-y y el multiplicador de grupo de cada fila.

    La fila delantera es la del lado hacia donde empuja H."""
    _validar(pilote, perfil, k, eps50)
    filas = sorted({round(x, 6) for x in xs}, reverse=H >= 0)
    s_D = min((abs(a - b) for a, b in zip(filas, filas[1:])), default=math.inf) / pilote.D
    Pm = {x: multiplicador_p(i, s_D) for i, x in enumerate(filas, 1)}
    n = max(50, math.ceil(pilote.L / 0.1))
    ys = {x: [1e-4] * (n + 1) for x in filas}
    for _ in range(400):
        ks = {x: _secante(pilote, perfil, ys[x], k, eps50, ciclica, Pm[x]) for x in filas}
        r = grupo_resortes(pilote, xs, kv, V, H, M, k=[ks[round(x, 6)] for x in xs], union=union, n_elementos=n)
        nuevas = {round(p["x"], 6): p["y"] for p in r.pilotes}
        tope = max(abs(y) for v in nuevas.values() for y in v)
        if tope > pilote.D:
            raise ValueError(NO_RESISTE)
        if max(abs(a - b) for x in filas for a, b in zip(nuevas[x], ys[x])) <= 1e-4 * tope:
            for p in r.pilotes:
                p["Pm"] = Pm[round(p["x"], 6)]
            return r
        ys = nuevas
    raise ValueError(NO_CONVERGE)
