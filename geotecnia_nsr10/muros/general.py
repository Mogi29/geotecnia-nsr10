"""Estabilidad general del conjunto muro-terreno: círculos de falla que pasan
por debajo del muro, con el método de dovelas de taludes.circular.

El muro, el suelo sobre el talón y el terreno deslizan juntos hacia la
puntera. Solo se aceptan círculos que no cortan el muro: bajo la base (x entre
0 y B) el arco está en y <= 0. La resistencia en la base de cada dovela es la
del suelo que toca: el relleno detrás del muro (y > 0) y el suelo de fundación
debajo de la base y delante del muro. El peso de cada columna suma el concreto,
el relleno y la fundación que atraviesa; el sismo es la fuerza kh W.

Con agua en el relleno (Relleno.hw), la línea piezométrica va de hw en el talón
a la cara inferior de la base en la puntera, y sigue a ese nivel delante del muro.

El suelo de fundación se supone uniforme y sin fondo: los círculos se prueban
hasta una profundidad H bajo la base.

FS mínimo de la NSR-10 (Tabla H.6.9-1, estabilidad general permanente): 1.50
estático y 1.05 con el sismo de diseño. Mismas coordenadas de muros.geometria.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..empujes import SobrecargaFranja
from ..suelo.perfil import GAMMA_W
from ..taludes import buscar_circulo_critico
from .estabilidad import Relleno, SueloFundacion, plano_empuje


def _cuerda(poligono, x: float) -> tuple[float, float] | None:
    """(y inferior, y superior) de un polígono convexo en la vertical x."""
    ys = []
    for (x1, y1), (x2, y2) in zip(poligono, poligono[1:] + poligono[:1]):
        if x1 != x2 and min(x1, x2) <= x <= max(x1, x2):
            ys.append(y1 + (y2 - y1) * (x - x1) / (x2 - x1))
    return (min(ys), max(ys)) if ys else None


@dataclass
class ConjuntoMuro:
    """Terreno con el muro adentro, con la interfaz de taludes.Talud."""

    muro: object
    relleno: Relleno
    fundacion: SueloFundacion
    kh: float = 0.0
    q: float = 0.0
    franja: SobrecargaFranja | None = None

    fondo = -math.inf

    def __post_init__(self):
        if not 0 <= self.kh < 1 or self.q < 0:
            raise ValueError("kh debe estar entre 0 y 1 y la sobrecarga no puede ser negativa")
        if self.fundacion.D >= self.muro.H:
            raise ValueError("El desplante debe ser menor que la altura del muro")
        self._concreto = [(s.poligono, s.gamma) for s in self.muro.secciones_concreto()
                          if s.nombre != "Dentellón"]  # bajo la base se pesa como suelo

    def _tramos(self, x: float) -> list[tuple[float, float, float]]:
        """Materiales sobre y = 0 en la vertical x: (y inferior, y superior, gamma)."""
        m, D = self.muro, self.fundacion.D
        tramos = []
        for poligono, gamma in self._concreto:
            c = _cuerda(poligono, x)
            if c and c[1] > c[0]:
                tramos.append((*c, gamma))
        techo = max((t[1] for t in tramos), default=0.0)
        if x >= m.x_trasdos:
            hw = max(self.relleno.hw, techo)
            if hw > techo:
                tramos.append((techo, hw, self.relleno.gamma_bajo_agua))
            tramos.append((hw, m.H + (x - m.x_trasdos) * math.tan(math.radians(self.relleno.alpha)),
                           self.relleno.gamma))
        elif techo < D:
            tramos.append((techo, D, self.fundacion.gamma))
        return tramos

    def superficie(self, x: float) -> float:
        m = self.muro
        if x < 0:
            return self.fundacion.D
        if x >= m.x_trasdos:
            return m.H + (x - m.x_trasdos) * math.tan(math.radians(self.relleno.alpha))
        return max(t[1] for t in self._tramos(x))

    @property
    def quiebres(self) -> tuple[float, ...]:
        return 0.0, self.muro.x_trasdos, self.muro.B

    def columna(self, x: float, y: float) -> tuple[float, float]:
        if -1e-9 <= x <= self.muro.B + 1e-9 and y > 1e-9:
            raise ValueError("El círculo corta el muro")
        k = getattr(self.muro, "llave", 0.0)
        if k > 0 and self.muro.llave_x <= x <= self.muro.llave_x + self.muro.ancho_llave and y > -k + 1e-9:
            raise ValueError("El círculo corta el dentellón")
        f = self.fundacion
        tramos = self._tramos(x)
        if y < 0:
            tramos.append((y, 0.0, f.gamma_bajo_agua if self.relleno.hw > 0 else f.gamma))
        W = M = 0.0
        for y1, y2, gamma in tramos:
            y1 = max(y1, y)
            if y2 > y1:
                W += gamma * (y2 - y1)
                M += gamma * (y2 - y1) * ((y1 + y2) / 2 - y)
        return W, M / W if W > 0 else 0.0

    def suelo(self, x: float, y: float) -> tuple[float, float, float]:
        u = 0.0
        if self.relleno.hw > 0:
            u = GAMMA_W * max(self.relleno.hw * min(max(x / self.muro.B, 0.0), 1.0) - y, 0.0)
        if y > 0 and x > self.muro.B:
            return 0.0, self.relleno.phi, u
        return self.fundacion.c, self.fundacion.phi, u

    def carga_corona(self, x1: float, x2: float) -> float:
        total = self.q * max(x2 - max(x1, self.muro.x_trasdos), 0.0)
        if self.franja is not None:
            borde = plano_empuje(self.muro, self.relleno).x(self.muro.H) + self.franja.distancia
            total += self.franja.q * max(min(x2, borde + self.franja.ancho) - max(x1, borde), 0.0)
        return total

    def region_centros(self) -> tuple[float, float, float, float]:
        H = self.muro.H
        return -1.5 * H, self.muro.B + 0.5 * H, 0.5 * H, 4.0 * H

    def puntos_de_paso(self) -> list[tuple[float, float]]:
        # los círculos críticos rozan el extremo del talón o de la puntera, o bajan más
        H, B = self.muro.H, self.muro.B
        k = getattr(self.muro, "llave", 0.0)
        llave = [(self.muro.llave_x, -k), (self.muro.llave_x + self.muro.ancho_llave, -k)] if k > 0 else []
        return [(0.0, 0.0)] + llave + [(B, -d * H) for d in (0.0, 0.1, 0.25, 0.5, 0.75, 1.0)]


def estabilidad_general(muro, relleno: Relleno, fundacion: SueloFundacion, sobrecarga: float = 0.0,
                        kh: float = 0.0, franja: SobrecargaFranja | None = None,
                        metodo: str = "bishop") -> dict:
    """Círculo crítico bajo el muro: lo que devuelve buscar_circulo_critico
    ({"FS", "circulo", "metodo", "limites"}) más el "conjunto"."""
    conjunto = ConjuntoMuro(muro, relleno, fundacion, kh, sobrecarga, franja)
    # más dovelas que en un talud: el peso salta en las caras del muro
    return {**buscar_circulo_critico(conjunto, metodo, n=40, n_final=200), "conjunto": conjunto}
