"""Estabilidad de taludes con superficies de falla circulares (método de dovelas).

Geometría: talud simple de altura H e inclinación beta. El pie está en
(0, 0), la corona en (H / tan beta, H); el terreno es horizontal a la
izquierda del pie (y = 0) y a la derecha de la corona (y = H). La masa
desliza hacia la izquierda.

El suelo es un PerfilSuelo con profundidades medidas desde la corona
(estratos horizontales; la elevación de un punto es y = H - z). El nivel
freático es horizontal a la profundidad perfil.nivel_freatico bajo la
corona o, si varía, una línea piezométrica (Talud.piezometrica, puntos (x, y)
unidos por rectas y prolongada horizontal en los extremos). La presión de poros
en la base de cada dovela es gamma_w por la altura vertical hasta esa línea, que
es conservador si hay flujo paralelo al talud (allí es esa altura por cos^2).

Para cada dovela i (ancho b, peso W, ángulo de la base alpha, longitud de
la base l = b / cos alpha, presión de poros u):
- Fellenius (ordinario):
      FS = suma[c l + (W cos a - u l) tan phi] / suma[W sen a]
- Bishop simplificado:
      FS = suma{[c b + (W - u b) tan phi] / m_a} / suma[W sen a],
      m_a = cos a + sen a tan phi / FS   (se itera)
- Spencer (equilibrio completo, fuerzas entre dovelas paralelas, inclinadas
  theta respecto a la horizontal). En cada dovela la resultante de las
  fuerzas entre dovelas es
      Q = [c l + (W cos a - u l) tan phi - FS W sen a] / (FS m),
      m = cos(a - theta) + sen(a - theta) tan phi / FS
  y se exige equilibrio de fuerzas (suma Q = 0) y de momentos respecto al
  centro (suma Q cos(a - theta) = 0). Para cada theta se obtiene un FS de
  fuerzas y uno de momentos; se busca el theta en que coinciden. Con
  theta = 0 el FS de momentos es el de Bishop (con u l en vez de u b).
  Con phi = 0 en toda la superficie el FS de momentos no depende de theta
  y es el exacto (suma c l / suma W sen a); en círculos profundos la
  ecuación de fuerzas puede no tener solución, así que se devuelve ese FS.
Con phi = 0 los tres métodos coinciden.

Sobrecarga en la corona (uniforme q, en franja o las dos): la parte que cae
sobre la dovela se suma a W.

Sismo seudoestático: fuerza horizontal E = kh W hacia afuera del talud, a una
altura e sobre la base (el suelo a media altura de la dovela y la sobrecarga
en la superficie). En las ecuaciones anteriores:
- el momento actuante W sen a pasa a ser W sen a + E (cos a - e / R);
- la normal W cos a pasa a ser W cos a - E sen a (Fellenius y Spencer; en
  Bishop sale del equilibrio vertical y no cambia);
- en Spencer, la componente tangencial W sen a pasa a ser W sen a + E cos a, y
  el equilibrio de momentos es suma [Q cos(a - theta) + E e / R] = 0.

Embalse (agua libre sobre el terreno hasta la elevación Talud.embalse): su
presión p = gamma_w (embalse - y) es normal al terreno. En cada dovela el agua
suma p b a W y una fuerza horizontal p b tan(pendiente) hacia adentro del talud, que
entra en E con signo contrario y brazo e = h. Un talud del todo sumergido da el
mismo FS que uno seco con el peso sumergido.

Las funciones de dovelas y de búsqueda sirven para cualquier terreno que tenga
los métodos de Talud (superficie, columna, suelo, carga_corona, fondo, quiebres,
region_centros y puntos_de_paso); muros.general los usa para la estabilidad
general del conjunto muro-terreno.

Limitaciones: el nivel freático del perfil va a la altura del pie o más abajo
(si sube dentro del talud se usa la línea piezométrica); con embalse y sismo no
se incluye la presión hidrodinámica; sin coeficiente sísmico vertical ni
exceso de presión de poros por el sismo.

Referencia: Das, "Fundamentos de ingeniería geotécnica", capítulo de
estabilidad de taludes. Unidades: m, kN/m3, kPa, grados; fuerzas por metro.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..empujes import SobrecargaFranja
from ..suelo import PerfilSuelo


@dataclass
class Talud:
    H: float
    beta: float  # grados
    perfil: PerfilSuelo
    kh: float = 0.0  # coeficiente sísmico horizontal
    q: float = 0.0  # sobrecarga uniforme en toda la corona [kPa]
    franja: SobrecargaFranja | None = None  # su distancia se mide desde el borde de la corona
    piezometrica: tuple[tuple[float, float], ...] | None = None  # puntos (x, y) de izquierda a derecha

    embalse: float | None = None  # elevación del agua libre [m]; sin piezométrica, también la del agua en el talud

    def __post_init__(self):
        if not 0 <= self.kh < 1 or self.q < 0:
            raise ValueError("kh debe estar entre 0 y 1 y la sobrecarga no puede ser negativa")
        if self.H <= 0 or not 0 < self.beta <= 90:
            raise ValueError("H debe ser positiva y beta estar entre 0 y 90 grados")
        if self.perfil.profundidad_total <= self.H + 1e-9:
            raise ValueError(
                f"El perfil llega a {self.perfil.profundidad_total:g} m bajo la corona y debe pasar "
                f"de la altura del talud (H = {self.H:g} m) para que los círculos puedan cortar el pie."
            )
        nf = self.perfil.nivel_freatico
        if nf is not None and nf < self.H:
            raise ValueError(
                "El nivel freático debe estar a la altura del pie o más abajo "
                f"(profundidad >= H = {self.H} m bajo la corona): con un nivel horizontal "
                "más alto el agua aflora en la cara del talud. Use una línea piezométrica que baje hacia el pie."
            )
        if self.piezometrica is not None:
            if nf is not None:
                raise ValueError("Use el nivel freático del perfil o la línea piezométrica, no los dos")
            xs = [x for x, _ in self.piezometrica]
            if not xs or any(b <= a for a, b in zip(xs, xs[1:])):
                raise ValueError("Los puntos de la línea piezométrica deben ir de izquierda a derecha")
        if self.embalse is not None:
            if self.embalse <= 0 or self.beta > 80:
                raise ValueError("El embalse debe estar por encima del pie, y el talud no puede pasar de 80 grados")
            if nf is not None:
                raise ValueError("Con embalse no se usa el nivel freático del perfil: el agua del talud queda a su nivel")
        if ((self.piezometrica is not None or self.embalse is not None)
                and any(e.gamma_bajo_nf <= self.perfil.gamma_w for e in self.perfil.estratos)):
            raise ValueError("El peso saturado de los estratos debe ser mayor que el del agua")

    def nivel_agua(self, x: float) -> float | None:
        """Elevación del agua en la abscisa x, sin pasar de la superficie (None si no hay)."""
        if self.embalse is not None and (self.piezometrica is None or self.superficie(x) <= self.embalse):
            return min(self.embalse, self.superficie(x))
        if self.piezometrica is None:
            nf = self.perfil.nivel_freatico
            return None if nf is None else min(self.H - nf, self.superficie(x))
        p = self.piezometrica
        y = p[0][1] if x <= p[0][0] else p[-1][1]
        for (x1, y1), (x2, y2) in zip(p, p[1:]):
            if x1 < x <= x2:
                y = y1 + (y2 - y1) * (x - x1) / (x2 - x1)
        return min(y, self.superficie(x))

    @property
    def x_corona(self) -> float:
        return self.H / math.tan(math.radians(self.beta)) if self.beta < 90 else 0.0

    def superficie(self, x: float) -> float:
        """Elevación del terreno en x."""
        if x <= 0:
            return 0.0
        if x >= self.x_corona:
            return self.H
        return x * math.tan(math.radians(self.beta))

    def carga_corona(self, x1: float, x2: float) -> float:
        """Sobrecarga total [kN/m] entre las abscisas x1 y x2."""
        total = self.q * max(x2 - max(x1, self.x_corona), 0.0)
        if self.franja is not None:
            borde = self.x_corona + self.franja.distancia
            total += self.franja.q * max(min(x2, borde + self.franja.ancho) - max(x1, borde), 0.0)
        return total

    def profundidad(self, y: float) -> float:
        """Profundidad bajo la corona de un punto de elevación y."""
        return self.H - y

    @property
    def fondo(self) -> float:
        """Elevación más baja a la que puede llegar una superficie de falla."""
        return self.H - self.perfil.profundidad_total

    @property
    def quiebres(self) -> tuple[float, ...]:
        """Abscisas donde cambia la pendiente del terreno."""
        return 0.0, self.x_corona

    def columna(self, x: float, y: float) -> tuple[float, float]:
        """Peso por unidad de ancho [kPa] de la columna de suelo sobre (x, y) y
        altura de su centro sobre y [m]."""
        ys, p, agua = self.superficie(x), self.perfil, self.nivel_agua(x)
        nf = None if agua is None else self.profundidad(agua)
        return (p.esfuerzo_total(self.profundidad(y), nf) - p.esfuerzo_total(self.profundidad(ys), nf),
                (ys - y) / 2)

    def suelo(self, x: float, y: float) -> tuple[float, float, float]:
        """(c, phi, u) en el punto (x, y)."""
        z = self.profundidad(y)
        e, agua = self.perfil.estrato_en(z), self.nivel_agua(x)
        if self.embalse is not None and self.superficie(x) < self.embalse:
            agua = self.embalse
        return e.c, e.phi, 0.0 if agua is None else self.perfil.gamma_w * max(agua - y, 0.0)

    def region_centros(self) -> tuple[float, float, float, float]:
        """(x_min, x_max, y_min, y_max) de la malla inicial de centros."""
        return -1.0 * self.H, self.x_corona + 0.5 * self.H, 0.5 * self.H, 6.0 * self.H

    def puntos_de_paso(self) -> list[tuple[float, float]]:
        """Puntos por los que se hacen pasar los círculos de cada centro."""
        return [(0.0, -d * self.H) for d in (0.0, 0.1, 0.25, 0.5, 0.75, 1.0) if -d * self.H >= self.fondo + 1e-6]


@dataclass(frozen=True)
class Circulo:
    xc: float
    yc: float
    R: float

    def base(self, x: float) -> float:
        """Elevación del arco inferior en x."""
        return self.yc - math.sqrt(max(self.R ** 2 - (x - self.xc) ** 2, 0.0))


def _limites(talud: Talud, c: Circulo, muestras: int = 100) -> tuple[float, float] | None:
    """Abscisas de los extremos de la superficie de falla: el tramo continuo
    del arco bajo el terreno que sale por el lado de la corona. Si el arco
    toca el terreno en el pie (círculo de pie con el punto más bajo a la
    izquierda del pie), la superficie termina ahí. None si no corta.
    Entre dos quiebres el terreno es recto y el arco convexo, así que cada tramo
    tiene una sola zona bajo el terreno y no hace falta un muestreo fino."""
    tol = 1e-6
    x0, x1 = c.xc - c.R, c.xc + c.R
    xs = sorted({x0 + (x1 - x0) * i / muestras for i in range(muestras + 1)}
                | {x for x in talud.quiebres if x0 < x < x1})

    def adentro(x):
        return talud.superficie(x) - c.base(x) > tol

    dentro = [adentro(x) for x in xs]
    if not any(dentro):
        return None
    i1 = len(dentro) - 1 - dentro[::-1].index(True)
    i0 = i1
    while i0 > 0 and dentro[i0 - 1]:
        i0 -= 1
    if i0 == 0 or i1 == len(xs) - 1:
        # el arco inferior llega a la vertical sin salir a la superficie:
        # la masa no queda limitada por el círculo (centro demasiado bajo)
        return None

    def biseccion(afuera, dentro_):
        for _ in range(60):
            m = (afuera + dentro_) / 2
            if adentro(m):
                dentro_ = m
            else:
                afuera = m
        return (afuera + dentro_) / 2

    return biseccion(xs[i0 - 1], xs[i0]), biseccion(xs[i1 + 1], xs[i1])


def dovelas(talud: Talud, c: Circulo, n: int = 40) -> list[dict]:
    """Divide la masa deslizante en n dovelas de igual ancho. W incluye la
    sobrecarga y el agua libre, E es la fuerza sísmica menos la del agua libre y "mueve" el momento actuante sobre R."""
    lim = _limites(talud, c)
    if lim is None:
        raise ValueError("El círculo no corta el talud")
    xa, xb = lim
    # en el punto más bajo del arco y no por dovela: así no depende de n
    if c.base(min(max(c.xc, xa), xb)) < talud.fondo - 1e-9:
        raise ValueError("El círculo pasa por debajo del perfil de suelo")
    b = (xb - xa) / n
    embalse = getattr(talud, "embalse", None)  # ConjuntoMuro y las pantallas no lo tienen
    filas = []
    for i in range(n):
        xm = xa + (i + 0.5) * b
        ys, yb = talud.superficie(xm), c.base(xm)
        if ys - yb <= 0:
            continue
        h = ys - yb
        w, e = talud.columna(xm, yb)
        W_suelo = w * b
        Q = talud.carga_corona(xm - b / 2, xm + b / 2)
        A = AH = 0.0  # agua libre: fuerza vertical y horizontal
        if embalse is not None and embalse > ys:
            p = talud.perfil.gamma_w * (embalse - ys)
            A, AH = p * b, p * (talud.superficie(xm + b / 2) - talud.superficie(xm - b / 2))
        W, E = W_suelo + Q + A, talud.kh * (W_suelo + Q) - AH
        alpha = math.asin(max(-1.0, min(1.0, (xm - c.xc) / c.R)))
        mueve = (W * math.sin(alpha) + E * math.cos(alpha)
                 - (talud.kh * (W_suelo * e + Q * h) - AH * h) / c.R)
        # longitud exacta del tramo de arco (b / cos alpha la subestima en las
        # dovelas muy inclinadas)
        s1 = math.asin(max(-1.0, min(1.0, (xm - b / 2 - c.xc) / c.R)))
        s2 = math.asin(max(-1.0, min(1.0, (xm + b / 2 - c.xc) / c.R)))
        c_, phi, u = talud.suelo(xm, yb)
        filas.append({"x": xm, "b": b, "h": h, "W": W, "E": E, "mueve": mueve, "alpha": alpha,
                      "l": c.R * (s2 - s1), "u": u, "c": c_, "phi": phi})
    return filas


def fs_fellenius(talud: Talud, c: Circulo, n: int = 40) -> float:
    return _fellenius(dovelas(talud, c, n))


def _fellenius(filas: list[dict]) -> float:
    resiste = mueve = 0.0
    for d in filas:
        t = math.tan(math.radians(d["phi"]))
        N_ef = max(d["W"] * math.cos(d["alpha"]) - d["E"] * math.sin(d["alpha"]) - d["u"] * d["l"], 0.0)
        resiste += d["c"] * d["l"] + N_ef * t
        mueve += d["mueve"]
    if mueve <= 0:
        return math.inf
    return resiste / mueve


def fs_bishop(talud: Talud, c: Circulo, n: int = 40, tol: float = 1e-6) -> float:
    filas = dovelas(talud, c, n)
    mueve = sum(d["mueve"] for d in filas)
    if mueve <= 0:
        return math.inf
    FS = _fellenius(filas)
    for _ in range(100):
        resiste = 0.0
        for d in filas:
            t = math.tan(math.radians(d["phi"]))
            m_a = math.cos(d["alpha"]) + math.sin(d["alpha"]) * t / FS
            if d["alpha"] < 0 and m_a < 0.2:
                # dovelas del pie con base muy inclinada hacia arriba: m_a tiende a
                # cero y pierde sentido físico; se limita a 0.2 (Whitman y Bailey)
                m_a = 0.2
            # c * l * cos(a) es c * b con la longitud exacta del arco: con phi = 0
            # el término resistente queda c * l, igual que en Fellenius
            b_ef = d["l"] * math.cos(d["alpha"])
            resiste += (d["c"] * b_ef + max(d["W"] - d["u"] * d["b"], 0.0) * t) / m_a
        nuevo = resiste / mueve
        if abs(nuevo - FS) < tol:
            return nuevo
        FS = nuevo
    return FS


def _fs_spencer_theta(filas: list[dict], theta: float, FS: float, momentos: bool,
                      tol: float = 1e-7) -> float:
    """FS que cumple el equilibrio de momentos (o de fuerzas) con theta fija,
    por sustitución sucesiva como en Bishop."""
    for _ in range(200):
        resiste = mueve = 0.0
        for d in filas:
            a, t = d["alpha"], math.tan(math.radians(d["phi"]))
            m = math.cos(a - theta) + math.sin(a - theta) * t / FS
            if a < 0 and m < 0.2:
                m = 0.2  # mismo límite que en Bishop para las dovelas del pie
            brazo = math.cos(a - theta) if momentos else 1.0
            N_ef = max(d["W"] * math.cos(a) - d["E"] * math.sin(a) - d["u"] * d["l"], 0.0)
            T = d["W"] * math.sin(a) + d["E"] * math.cos(a)
            resiste += (d["c"] * d["l"] + N_ef * t) * brazo / m
            mueve += T * brazo / m
            if momentos:
                mueve -= T - d["mueve"]  # E e / R: E no pasa por la base de la dovela
        if mueve <= 0:
            return math.inf
        nuevo = resiste / mueve
        if abs(nuevo - FS) < tol:
            return nuevo
        FS = nuevo
    return FS


def spencer(talud: Talud, c: Circulo, n: int = 40) -> dict:
    """Método de Spencer: {"FS", "theta" [grados], "FS_momentos_0"} donde
    FS_momentos_0 es el FS de momentos con theta = 0 (theta es None con phi = 0)."""
    filas = dovelas(talud, c, n)
    if sum(d["mueve"] for d in filas) <= 0:
        return {"FS": math.inf, "theta": 0.0, "FS_momentos_0": math.inf}
    FS0 = _fellenius(filas)
    if all(d["phi"] == 0 for d in filas):
        return {"FS": FS0, "theta": None, "FS_momentos_0": FS0}

    def diferencia(th):
        Fm = _fs_spencer_theta(filas, th, FS0, True)
        return Fm - _fs_spencer_theta(filas, th, Fm, False), Fm

    # primer cambio de signo de la diferencia, desde theta = 0 hacia 60° y luego hacia -10°
    F0 = diferencia(0.0)
    for tramo in ((5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60), (-5, -10)):
        a, (fa, Fm) = 0.0, F0
        for g in tramo:
            if abs(fa) < 1e-9:
                return {"FS": Fm, "theta": math.degrees(a), "FS_momentos_0": F0[1]}
            b = math.radians(g)
            fb, Fm = diferencia(b)
            if (fa > 0) != (fb > 0):
                for _ in range(60):  # bisección
                    mitad = (a + b) / 2
                    fm, Fm = diferencia(mitad)
                    if (fm > 0) == (fa > 0):
                        a, fa = mitad, fm
                    else:
                        b = mitad
                return {"FS": Fm, "theta": math.degrees((a + b) / 2), "FS_momentos_0": F0[1]}
            a, fa = b, fb
    raise ValueError("Spencer no encontró un ángulo theta entre -10° y 60° que cumpla los dos equilibrios")


def fs_spencer(talud: Talud, c: Circulo, n: int = 40) -> float:
    return spencer(talud, c, n)["FS"]


def buscar_circulo_critico(talud: Talud, metodo: str = "bishop", divisiones: int = 15,
                           n: int = 30, n_final: int = 40) -> dict:
    """Búsqueda en malla del círculo de menor FS.

    Centros en una malla sobre el talud (x entre -1.0 H y x_corona + 0.5 H,
    y entre 0.5 H y 6.0 H; con sismo o sobrecarga los centros críticos suben);
    los centros bajos generan círculos que salen por la cara del talud. Para cada centro se prueban círculos que pasan
    por el pie y por puntos bajo el pie (hasta la base del perfil), y la
    malla se refina dos veces alrededor del mejor centro.

    Con metodo = "spencer" la búsqueda se hace con Bishop (mucho más rápido)
    y el FS de Spencer se calcula en el círculo crítico de Bishop: en
    superficies circulares los dos métodos dan FS y círculos muy parecidos.
    """
    funcion = {"bishop": fs_bishop, "fellenius": fs_fellenius, "spencer": fs_bishop}.get(metodo)
    if funcion is None:
        raise ValueError("metodo debe ser 'bishop', 'fellenius' o 'spencer'")
    puntos = talud.puntos_de_paso()

    def evaluar(xc, yc):
        mejor = None
        for x, y in puntos:
            R = math.hypot(xc - x, yc - y)
            circ = Circulo(xc, yc, R)
            try:
                fs = funcion(talud, circ, n)
            except ValueError:
                continue
            if mejor is None or fs < mejor[0]:
                mejor = (fs, circ)
        return mejor

    x_min, x_max, y_min, y_max = talud.region_centros()
    y_piso = y_min / 2
    mejor = None
    for _ in range(3):
        for i in range(divisiones + 1):
            for j in range(divisiones + 1):
                xc = x_min + (x_max - x_min) * i / divisiones
                yc = y_min + (y_max - y_min) * j / divisiones
                r = evaluar(xc, yc)
                if r and (mejor is None or r[0] < mejor[0]):
                    mejor = r
        if mejor is None:
            raise ValueError("No se encontró ningún círculo válido")
        # refinar alrededor del mejor centro
        dx, dy = (x_max - x_min) / divisiones, (y_max - y_min) / divisiones
        c = mejor[1]
        x_min, x_max = c.xc - 2 * dx, c.xc + 2 * dx
        y_min, y_max = max(c.yc - 2 * dy, y_piso), c.yc + 2 * dy
    # el FS final usa más dovelas que la búsqueda
    circ = mejor[1]
    if metodo == "spencer":
        sp = spencer(talud, circ, n_final)
        return {"FS": sp["FS"], "theta": sp["theta"], "circulo": circ, "metodo": metodo,
                "limites": _limites(talud, circ)}
    return {"FS": funcion(talud, circ, n_final), "circulo": circ, "metodo": metodo, "limites": _limites(talud, circ)}
