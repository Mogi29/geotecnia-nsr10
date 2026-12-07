"""Tablestacas (pantallas) en arena o hincadas en arcilla: en voladizo y
ancladas con soporte libre.

Método del diagrama de presión neta de Das ("Principles of Foundation
Engineering", capítulo de tablestacas). Detrás hay arena con c' = 0 y Rankine:
    Ka = tan²(45 - phi/2),  Kp = tan²(45 + phi/2) / FS
Bajo el nivel de dragado (excavación) sigue la misma arena, o hay arcilla
saturada con phi = 0 y cohesión c / FS.

El nivel freático está a L1 bajo la corona; L2 es la altura entre el nivel
freático y el dragado (L = L1 + L2 es la altura libre). Sin nivel freático,
L2 = 0 y debajo del dragado se usa gamma en lugar de gamma'.

Presión neta bajo el dragado, a una profundidad y, positiva hacia la
excavación, si atrás es activa y adelante pasiva (n), o al contrario, como
pasa junto a la punta de una pantalla en voladizo (m):
    arena:   n = Ka s'a - Kp s'f + w,   m = Kp s'a - Ka s'f + w
    arcilla: n = s - 4c,                m = s + 4c
con s'a y s'f los esfuerzos verticales efectivos atrás y adelante, w la presión
neta del agua y s = gamma L1 + gamma' L2 + gamma_w h.

Agua a distinto nivel: h es lo que está más baja del lado de la excavación. En
arena fluye por debajo de la punta con el gradiente i = h / (L2 + 2D), constante
a lo largo de la pantalla: el peso efectivo es gamma' + i gamma_w atrás y
gamma' - i gamma_w adelante, y w es cero en la punta. En arcilla no hay flujo.

Equilibrio, con A la resultante de n y M su momento de volcamiento:
- Anclada, soporte libre: D sale del momento nulo respecto al ancla; F = A.
- Voladizo: a L5 de la punta la presión pasa de n a m en línea recta. De las
  fuerzas, L5 = -2A / (m - n) con n y m en la punta, y D sale del momento nulo
  respecto a la punta, M + (m - n) L5² / 6 = 0.
Sin diferencia de agua son las ecuaciones de cuarto grado (voladizo en arena),
cúbica (anclada en arena) y de segundo grado (arcilla) del libro.

La profundidad de construcción se aumenta (Das: 20 a 30 % en voladizo y 30 a
40 % anclada en arena; 40 a 60 % en voladizo en arcilla) o se usa FS desde el
principio. El momento máximo se obtiene integrando el diagrama, con la fuerza
del ancla.

Unidades: m, kN, kPa, kN/m3, grados; fuerzas y momentos por metro de muro.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from ..empujes import ka_rankine, kp_rankine
from ..suelo import GAMMA_W


@dataclass
class Tablestaca:
    """Datos de la pantalla. Con nivel_freatico=False, L2 debe ser 0 y no se
    usa gamma_sat. ancla: profundidad l1 del ancla bajo la corona (None =
    voladizo). c: cohesión no drenada de la arcilla bajo el dragado (None = arena).
    FS_Kp divide a Kp, o a c en arcilla; aumento: fracción que se suma a D."""

    L1: float
    L2: float
    gamma: float
    phi: float
    gamma_sat: Optional[float] = None
    ancla: Optional[float] = None
    FS_Kp: float = 1.0
    aumento: float = 0.3
    gamma_w: float = GAMMA_W
    nivel_freatico: bool = True
    sigma_adm: Optional[float] = None  # esfuerzo admisible del acero [kPa], para el módulo de sección
    c: Optional[float] = None
    h_agua: float = 0.0  # cuánto más baja está el agua del lado de la excavación

    def __post_init__(self):
        if self.L1 < 0 or self.L2 < 0 or self.L1 + self.L2 <= 0:
            raise ValueError("L1 y L2 no pueden ser negativos y la altura libre debe ser mayor que cero")
        if not 0 < self.phi < 50 or self.gamma <= 0:
            raise ValueError("phi debe estar entre 0 y 50 grados y gamma ser positivo")
        if self.nivel_freatico:
            if self.gamma_sat is None or self.gamma_sat <= self.gamma_w:
                raise ValueError("Con nivel freático hace falta gamma_sat mayor que gamma_w")
        elif self.L2 > 0:
            raise ValueError("Sin nivel freático, toda la altura libre va en L1 (L2 = 0)")
        if self.ancla is not None and not 0 <= self.ancla <= self.L1:
            raise ValueError("El ancla debe estar entre la corona y el nivel freático (0 <= l1 <= L1)")
        if self.FS_Kp < 1 or self.aumento < 0:
            raise ValueError("FS_Kp debe ser al menos 1 y el aumento no puede ser negativo")
        if not 0 <= self.h_agua <= self.L2 + 1e-9:
            raise ValueError("La diferencia de nivel del agua va de cero a L2: adentro no baja del fondo de la excavación")
        if self.c is not None and 4 * self.c / self.FS_Kp <= self.carga_dragado:
            raise ValueError(f"La arcilla es muy blanda para esta altura: 4c / FS debe ser mayor que "
                             f"{self.carga_dragado:.1f} kPa, la carga a nivel del fondo")

    @property
    def gamma_sumergido(self) -> float:
        return self.gamma_sat - self.gamma_w if self.nivel_freatico else self.gamma

    @property
    def carga_dragado(self) -> float:
        """Carga detrás menos delante a nivel del dragado [kPa], en esfuerzos totales."""
        return self.gamma * self.L1 + self.gamma_sumergido * self.L2 + self.gamma_w * self.h_agua


@dataclass
class ResultadoTablestaca:
    datos: Tablestaca
    Ka: float
    Kp: float
    sigma1: float
    sigma2: float
    L3: float  # del dragado al punto de presión nula (0 en arcilla)
    P: float
    z_barra: float
    L4: float
    D_teorica: float
    D: float
    longitud: float
    F_ancla: Optional[float]
    M_max: float
    z_M_max: float
    S_requerido: Optional[float]
    diagrama: list = field(repr=False)  # (z, presión neta) para dibujar

    @property
    def tipo(self) -> str:
        return "voladizo" if self.datos.ancla is None else "anclada (soporte libre)"

    def resumen(self) -> str:
        d = self.datos
        l = [f"TABLESTACA EN {'ARENA' if d.c is None else 'ARCILLA'}, {self.tipo.upper()} (Das)",
             f"L1 = {d.L1:.2f} m, L2 = {d.L2:.2f} m, gamma = {d.gamma:g}, "
             f"gamma_sat = {d.gamma_sat if d.nivel_freatico else '-'} kN/m3, phi = {d.phi:g}°",
             f"Ka = {self.Ka:.4f}, Kp = {self.Kp:.4f} (FS sobre Kp = {d.FS_Kp:g})",
             *([] if d.c is None else [f"Arcilla bajo el fondo: c = {d.c:g} kPa (FS = {d.FS_Kp:g})"]),
             *([f"Agua {d.h_agua:.2f} m más baja en la excavación"] if d.h_agua else []),
             f"sigma1' = {self.sigma1:.2f} kPa, sigma2' = {self.sigma2:.2f} kPa, L3 = {self.L3:.3f} m",
             f"P = {self.P:.2f} kN/m a {self.z_barra:.3f} m sobre el punto de presión nula",
             f"L4 = {self.L4:.3f} m; D teórica = {self.D_teorica:.3f} m; "
             f"D de diseño = {self.D:.2f} m (+{100 * d.aumento:.0f} %)",
             f"Longitud total = {self.longitud:.2f} m"]
        if self.F_ancla is not None:
            l.append(f"Fuerza en el ancla (a {d.ancla:.2f} m) = {self.F_ancla:.2f} kN/m")
        l.append(f"Momento máximo = {self.M_max:.2f} kN·m/m a z = {self.z_M_max:.2f} m")
        if self.S_requerido is not None:
            l.append(f"Módulo de sección requerido = {self.S_requerido * 1e6:.0f} cm3/m "
                     f"(sigma_adm = {d.sigma_adm / 1000:g} MPa)")
        return "\n".join(l)


def _raiz(f, a: float, b: float) -> float:
    """Raíz de f en [a, b] por bisección (f(a) y f(b) de signo contrario)."""
    fa = f(a)
    for _ in range(200):
        m = (a + b) / 2
        fm = f(m)
        if (fm > 0) == (fa > 0):
            a, fa = m, fm
        else:
            b = m
    return (a + b) / 2


def _momentos(diagrama: list, ancla: Optional[tuple[float, float]], pasos: int = 4000):
    """Momento flector máximo (en valor absoluto) y su profundidad, integrando
    la presión neta desde la corona (regla del trapecio) con la fuerza del
    ancla como carga puntual opuesta."""
    z_fin = diagrama[-1][0]

    def p(z):
        for (z1, p1), (z2, p2) in zip(diagrama, diagrama[1:]):
            if z1 <= z <= z2:
                return p1 if z2 == z1 else p1 + (p2 - p1) * (z - z1) / (z2 - z1)
        return 0.0
    dz = z_fin / pasos
    V = M = 0.0
    mejor = (0.0, 0.0)
    anclado = False
    for i in range(pasos):
        z0, z1 = i * dz, (i + 1) * dz
        if ancla and not anclado and z1 >= ancla[0]:
            # integrar hasta el ancla, aplicar F y seguir
            dz1 = ancla[0] - z0
            pm = (p(z0) + p(ancla[0])) / 2
            M += V * dz1 + pm * dz1 ** 2 / 2
            V += pm * dz1
            V -= ancla[1]
            dz2 = z1 - ancla[0]
            pm2 = (p(ancla[0]) + p(z1)) / 2
            M += V * dz2 + pm2 * dz2 ** 2 / 2
            V += pm2 * dz2
            anclado = True
        else:
            pm = (p(z0) + p(z1)) / 2
            M += V * dz + pm * dz ** 2 / 2
            V += pm * dz
        if abs(M) > abs(mejor[0]):
            mejor = (M, z1)
    return abs(mejor[0]), mejor[1]


def _diagrama(t: Tablestaca, D: float) -> tuple[list, float]:
    """Presión neta n desde la corona hasta la punta, [(z, n)], y m en la punta."""
    Ka, Kp, H = ka_rankine(t.phi), kp_rankine(t.phi) / t.FS_Kp, t.L1 + t.L2
    i = t.h_agua / (t.L2 + 2 * D) if t.c is None and t.h_agua else 0.0
    atras, adelante = t.gamma_sumergido + i * t.gamma_w, t.gamma_sumergido - i * t.gamma_w

    def agua(z):
        if not t.nivel_freatico:
            return 0.0
        dentro = max(z - t.L1 - t.h_agua, 0.0) + i * max(z - H, 0.0)
        return t.gamma_w * ((1 - i) * max(z - t.L1, 0.0) - dentro)

    def activa(z):
        return Ka * (t.gamma * min(z, t.L1) + atras * max(z - t.L1, 0.0)) + agua(z)
    arriba = [(z, activa(z)) for z in sorted({0.0, t.L1, min(t.L1 + t.h_agua, H), H})]
    if t.c is not None:
        s, c = t.carga_dragado, t.c / t.FS_Kp
        return arriba + [(H, s - 4 * c), (H + D, s - 4 * c)], s + 4 * c
    n = activa(H + D) - Kp * adelante * D
    sv = t.gamma * t.L1 + atras * (t.L2 + D)
    return arriba + [(H + D, n)], Kp * sv - Ka * adelante * D + agua(H + D)


def _resultante(diagrama: list, z0: float) -> tuple[float, float]:
    """Área del diagrama y su momento respecto a z0 (positivo si queda por debajo)."""
    A = M = 0.0
    for (z1, p1), (z2, p2) in zip(diagrama, diagrama[1:]):
        a1, a2 = p1 * (z2 - z1) / 2, p2 * (z2 - z1) / 2
        A += a1 + a2
        M += a1 * ((2 * z1 + z2) / 3 - z0) + a2 * ((z1 + 2 * z2) / 3 - z0)
    return A, M


def analizar_tablestaca(t: Tablestaca) -> ResultadoTablestaca:
    Ka, Kp, H = ka_rankine(t.phi), kp_rankine(t.phi) / t.FS_Kp, t.L1 + t.L2
    if t.c is None and Kp <= Ka:
        raise ValueError("Con ese FS sobre Kp el pasivo neto es nulo o negativo")

    def falta(D):
        """Momento sin equilibrar: positivo si a la pantalla le falta profundidad."""
        diagrama, m = _diagrama(t, D)
        if t.ancla is not None:
            return _resultante(diagrama, t.ancla)[1]
        A, M = _resultante(diagrama, H + D)
        return 2 * A ** 2 / (3 * (m - diagrama[-1][1])) - M
    if falta(0.0) <= 0:
        raise ValueError("El ancla está muy abajo: la pantalla giraría hacia la excavación por encima de ella")
    b = 0.5
    while falta(b) > 0:
        b *= 2
        if b > 1000:
            raise ValueError("No se encontró una profundidad que dé equilibrio")
    D = _raiz(falta, 0.0, b)
    if t.c is None and t.h_agua * t.gamma_w >= t.gamma_sumergido * (t.L2 + 2 * D):
        raise ValueError("El flujo del agua levanta el fondo de la excavación: baje la diferencia de nivel")

    diagrama, m = _diagrama(t, D)
    n = diagrama[-1][1]
    L3 = 0.0 if t.c is not None else D * diagrama[-2][1] / (diagrama[-2][1] - n)
    corte = [x for x in diagrama if x[0] <= H][:-1 if t.c is not None else None] + ([(H + L3, 0.0)] if L3 else [])
    P, M = _resultante(corte, H + L3)
    F = ancla = None
    if t.ancla is not None:
        F = _resultante(diagrama, 0.0)[0]
        ancla = (t.ancla, F)
    else:
        L5 = -2 * _resultante(diagrama, 0.0)[0] / (m - n)
        n5 = n if t.c is not None else n * (D - L3 - L5) / (D - L3)
        diagrama[-1:] = [(H + D - L5, n5), (H + D, m)]
    Mmax, zM = _momentos(diagrama, ancla)
    s1, s2 = (next(p for z, p in diagrama if z == z0) for z0 in (t.L1, H))
    Dd = D * (1 + t.aumento)
    S = Mmax / t.sigma_adm if t.sigma_adm else None
    return ResultadoTablestaca(t, Ka, Kp, s1, s2, L3, P, -M / P, D - L3, D, Dd, H + Dd, F, Mmax, zM, S, diagrama)
