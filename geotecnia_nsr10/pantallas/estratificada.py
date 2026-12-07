"""Muro pantalla con una fila de anclas en un perfil de estratos con c y phi,
terreno inclinado detrás y excavación seca (soporte libre en la punta).

Presiones horizontales a la profundidad z desde la corona:
- Estrato con phi > 0, en esfuerzos efectivos, más el agua:
      activa = max(Ka cos(d) s'v - 2 c' Kahc, k_min s'v)
      pasiva = [Kp s'v + 2 c' raíz(Kp)] cos(d) / FS
  Ka es el de Coulomb con terreno inclinado beta y fricción d = r phi;
  Kahc = cos phi cos beta cos d / (1 + sen(phi + d - beta)).
  Kp sale de las tablas de Caquot y Kérisel (superficie de falla curva).
- Estrato con phi = 0, en esfuerzos totales (el agua va incluida), con c = cu y
  adhesión a entre la pantalla y el suelo:
      activa = max(sv - 2 cu raíz(1 + a/cu), k_min sv)
      pasiva = sv + 2 (cu / FS) raíz(1 + a/cu)
k_min es la presión mínima de diseño: evita que la cohesión anule el empuje.

Agua: detrás, el nivel freático del perfil; delante, al nivel del fondo (o el
del perfil si está más abajo). Hidrostática a los dos lados, sin flujo bajo la punta: es
para suelos arcillosos. En arena el flujo reduce el pasivo y hay que revisar el sifonamiento.

Equilibrio: D sale del momento nulo respecto al ancla y la fuerza del ancla, de la
suma de fuerzas horizontales. Se integra hacia abajo con el punto medio.

Referencias: las expresiones de Kahc y de la adhesión y las tablas de Kp son las de
la ayuda en línea de GEO5. GEO5 multiplica además el Ka de Coulomb por un coeficiente de
Caquot cercano a 1 cuyo exponente no publica; aquí no se usa.

Unidades: m, kN, kPa, kN/m3, grados; fuerzas y momentos por metro de muro.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache

from ..empujes import ka_coulomb, kp_caquot_kerisel
from ..muros.diseno import disenar_franja
from ..suelo import Estrato, PerfilSuelo
from ..taludes import Talud, buscar_circulo_critico

PASO = 0.005  # m, integración


@dataclass
class PantallaEstratificada:
    """perfil: detrás de la pantalla, desde la corona, con su nivel freático. H: altura
    libre. ancla: profundidad bajo la corona. beta: inclinación del terreno detrás.
    relacion_delta: delta / phi. k_min: presión activa mínima como fracción de la
    vertical. adhesiones: a de cada estrato [kPa], solo cuenta con phi = 0."""

    perfil: PerfilSuelo
    H: float
    ancla: float
    beta: float = 0.0
    relacion_delta: float = 0.0
    k_min: float = 0.2
    FS_pasivo: float = 1.0
    aumento: float = 0.3
    adhesiones: tuple[float, ...] = ()

    def __post_init__(self):
        if not 0 <= self.ancla < self.H:
            raise ValueError("El ancla debe estar entre la corona y el fondo de la excavación")
        if self.perfil.profundidad_total <= self.H:
            raise ValueError("El perfil debe pasar del fondo de la excavación")
        if not 0 <= self.relacion_delta <= 1 or not 0 <= self.k_min < 1:
            raise ValueError("delta / phi debe estar entre 0 y 1, y la presión mínima entre 0 y 1")
        if self.FS_pasivo < 1 or self.aumento < 0:
            raise ValueError("El FS del pasivo debe ser al menos 1 y el aumento no puede ser negativo")
        if not 0 <= self.beta < min((e.phi for e in self.perfil.estratos if e.phi > 0), default=45):
            raise ValueError("La inclinación del terreno debe ser menor que phi")
        self.adhesiones = tuple(self.adhesiones) or (0.0,) * len(self.perfil.estratos)
        if len(self.adhesiones) != len(self.perfil.estratos) or min(self.adhesiones) < 0:
            raise ValueError("Hace falta una adhesión, no negativa, por estrato")
        self._k = [self._coeficientes(e, a) for e, a in zip(self.perfil.estratos, self.adhesiones)]
        nf = self.perfil.nivel_freatico
        # delante: los mismos estratos desde el fondo, con el agua a ese nivel o más abajo
        self._frente = PerfilSuelo(self._bajo(self.H), None if nf is None else max(nf - self.H, 0.0),
                                   self.perfil.gamma_w)

    def _bajo(self, z: float) -> list[Estrato]:
        techos = self.perfil._techos
        return [Estrato(t2 - max(t1, z), e.gamma, e.gamma_sat, e.c, e.phi)
                for e, t1, t2 in zip(self.perfil.estratos, techos, techos[1:]) if t2 - z > 1e-9]

    def _coeficientes(self, e: Estrato, a: float) -> dict:
        """Coeficientes horizontales: Ka y Kp del esfuerzo vertical, Kac y Kpc de 2c."""
        if e.phi == 0:
            k = math.sqrt(1 + a / e.c) if e.c > 0 else 1.0
            return {"Ka": 1.0, "Kac": k, "Kp": 1.0, "Kpc": k}
        d = self.relacion_delta * e.phi
        f, b, dr = (math.radians(x) for x in (e.phi, self.beta, d))
        kp = kp_caquot_kerisel(e.phi, d)
        return {"Ka": ka_coulomb(e.phi, d, alpha=self.beta) * math.cos(dr),
                "Kac": math.cos(f) * math.cos(b) * math.cos(dr) / (1 + math.sin(f + dr - b)),
                "Kp": kp * math.cos(dr), "Kpc": math.sqrt(kp) * math.cos(dr)}

    @property
    def coeficientes(self) -> list[dict]:
        """Coeficientes de cada estrato, para la tabla de resultados."""
        return [{"Estrato": e.nombre or f"Estrato {i}", **k}
                for i, (e, k) in enumerate(zip(self.perfil.estratos, self._k), 1)]

    def presiones(self, z: float) -> tuple[float, float]:
        """Presión total horizontal detrás (activa) y delante (pasiva) a la profundidad z."""
        e = self.perfil.estrato_en(z)
        k = self._k[next(i for i, x in enumerate(self.perfil.estratos) if x is e)]
        drenado = e.phi > 0

        def vertical(perfil, z):
            u = perfil.presion_poros(z) if drenado else 0.0
            return perfil.esfuerzo_total(z) - u, u
        sv, u = vertical(self.perfil, z)
        atras = max(k["Ka"] * sv - 2 * e.c * k["Kac"], self.k_min * sv) + u
        if z < self.H:
            return atras, 0.0
        sv, u = vertical(self._frente, z - self.H)
        if drenado:
            return atras, (k["Kp"] * sv + 2 * e.c * k["Kpc"]) / self.FS_pasivo + u
        return atras, sv + 2 * e.c * k["Kpc"] / self.FS_pasivo


@dataclass
class ResultadoPantalla:
    datos: PantallaEstratificada
    D_teorica: float
    D: float
    F_ancla: float
    M_max: float
    z_M_max: float
    V_max: float
    diagrama: list = field(repr=False)  # (z, activa, pasiva) hasta la punta teórica

    @property
    def longitud(self) -> float:
        return self.datos.H + self.D

    def resumen(self) -> str:
        d, p = self.datos, self.datos.perfil
        nf = "sin nivel freático" if p.nivel_freatico is None else f"nivel freático a {p.nivel_freatico:g} m"
        l = ["MURO PANTALLA ANCLADO EN ESTRATOS, SOPORTE LIBRE",
             f"Altura libre = {d.H:.2f} m, ancla a {d.ancla:.2f} m, {nf} detrás y el agua al nivel del fondo delante"
             if p.nivel_freatico is not None else f"Altura libre = {d.H:.2f} m, ancla a {d.ancla:.2f} m, {nf}",
             f"Terreno inclinado {d.beta:g}°, delta/phi = {d.relacion_delta:g}, presión mínima {d.k_min:g} de la vertical, "
             f"FS del pasivo = {d.FS_pasivo:g}", "Activo de Coulomb y pasivo de Caquot-Kérisel (phi = 0: esfuerzos totales)"]
        for e, a, k in zip(p.estratos, d.adhesiones, d.coeficientes):
            l.append(f"  {k['Estrato']}: espesor {e.espesor:g} m, gamma = {e.gamma:g}, gamma_sat = {e.gamma_bajo_nf:g} kN/m3, "
                     f"c = {e.c:g} kPa, phi = {e.phi:g}°" + (f", a = {a:g} kPa" if e.phi == 0 else "")
                     + f"; Ka = {k['Ka']:.3f}, Kac = {k['Kac']:.3f}, Kp = {k['Kp']:.3f}, Kpc = {k['Kpc']:.3f}")
        return "\n".join(l + [
            f"D teórica = {self.D_teorica:.2f} m; D de diseño = {self.D:.2f} m (+{100 * d.aumento:.0f} %); "
            f"longitud total = {self.longitud:.2f} m",
            f"Fuerza en el ancla = {self.F_ancla:.1f} kN/m (horizontal)",
            f"Momento máximo = {self.M_max:.1f} kN·m/m a z = {self.z_M_max:.2f} m; cortante máximo = {self.V_max:.1f} kN/m"])


def analizar_pantalla(t: PantallaEstratificada) -> ResultadoPantalla:
    nf, fondo = t.perfil.nivel_freatico, t.perfil.profundidad_total
    cortes = sorted({0.0, t.ancla, t.H, *t.perfil._techos} | ({nf} if nf is not None and nf < fondo else set()))
    puntos, diagrama = [], []  # (z, dz, presión neta); (z, activa, pasiva)
    momento = fuerza = 0.0  # respecto al ancla, positivo hacia la excavación
    D = None
    for z1, z2 in zip(cortes, cortes[1:]):
        n = max(math.ceil((z2 - z1) / PASO), 1)
        dz = (z2 - z1) / n
        for i in range(n):
            z = z1 + (i + 0.5) * dz
            a, p = t.presiones(z)
            m = (a - p) * dz * (z - t.ancla)
            if z1 >= t.H and momento + m <= 0:
                if not puntos or momento <= 0:
                    raise ValueError("El ancla está muy abajo: la pantalla giraría hacia la excavación por encima de ella")
                paso = dz * momento / -m
                D = z - dz / 2 + paso - t.H
                puntos.append((z - dz / 2 + paso / 2, paso, a - p))
                diagrama.append((t.H + D, a, p))
                fuerza += (a - p) * paso
                break
            momento += m
            fuerza += (a - p) * dz
            puntos.append((z, dz, a - p))
            diagrama.append((z, a, p))
        if D is not None:
            break
    if D is None:
        raise ValueError("No hay equilibrio dentro del perfil: profundice el último estrato o revise la resistencia del suelo")
    if t.H + D * (1 + t.aumento) > fondo:
        raise ValueError("La pantalla pasa del fondo del perfil: profundice el último estrato")
    V = M = V_max = M_max = z_M = 0.0
    anclado = False
    for z, dz, q in puntos:
        if not anclado and z > t.ancla:
            V -= fuerza
            V_max, anclado = max(V_max, abs(V)), True
        M += V * dz + q * dz ** 2 / 2
        V += q * dz
        V_max = max(V_max, abs(V))
        if abs(M) > abs(M_max):
            M_max, z_M = M, z + dz / 2
    return ResultadoPantalla(t, D, D * (1 + t.aumento), fuerza, abs(M_max), z_M, V_max, diagrama)


def disenar_concreto(r: ResultadoPantalla, espesor: float, fc: float = 21.0, fy: float = 420.0, rec: float = 0.075) -> dict:
    """Refuerzo vertical por cara y cortante de la pantalla de concreto, con 1.6 H (NSR-10 B.2.4-2)
    y recubrimiento de 75 mm, vaciada contra el suelo (C.7.7.1)."""
    if espesor <= rec + 0.05 or fc <= 0 or fy <= 0:
        raise ValueError("Espesor o materiales inválidos")
    return disenar_franja(1.6 * r.M_max, 1.6 * r.V_max, espesor, rec, fc, fy)


@lru_cache
def _cuna(phi: float, beta: float, delta: float) -> float:
    """Ángulo con la horizontal del plano de la cuña activa de Coulomb [grados]."""
    if phi == 0:
        return 45.0

    def empuje(g):
        return (math.cos(math.radians(g)) * math.sin(math.radians(g - phi))
                / (math.sin(math.radians(g - beta)) * math.cos(math.radians(g - phi - delta))))
    return max((phi + 0.1 * i for i in range(1, int((90 - phi) * 10))), key=empuje)


def revisar_ancla(r: ResultadoPantalla, separacion: float, libre: float, bulbo: float, adherencia: float,
                  diametro: float = 0.15, inclinacion: float = 0.0, fpu: float = 1860.0) -> dict:
    """Ancla de longitudes dadas: carga, FS al arrancamiento del bulbo, pi d l adherencia / T
    (Das, 8.ª ed., Ec. 14.95), longitud libre mínima (1.5 m más allá de la cuña activa que sale del
    punto de presión neta nula) y acero con T <= 0.60 fpu As."""
    if min(separacion, libre, bulbo, adherencia, diametro, fpu) <= 0 or not 0 <= inclinacion <= 45:
        raise ValueError("Datos del ancla inválidos")
    t, psi = r.datos, math.radians(inclinacion)
    T = r.F_ancla * separacion / math.cos(psi)
    # la cuña sube desde el punto de presión neta nula hasta cortar el ancla
    z = next((z for z, a, p in r.diagrama if z >= t.H and p >= a), t.H + r.D_teorica)
    x = 0.0
    while z > t.ancla + x * math.tan(psi):
        e = t.perfil.estrato_en(z)
        x += 0.01 / math.tan(math.radians(_cuna(e.phi, t.beta, t.relacion_delta * e.phi)))
        z -= 0.01
    return {"T": T, "FS": math.pi * diametro * bulbo * adherencia / T, "libre_min": x / math.cos(psi) + 1.5,
            "As": T / (0.60 * fpu) * 1000}


class _CorteInclinado(Talud):
    """Corte vertical con el terreno inclinado detrás; círculos por la punta o más abajo."""

    punta = pendiente = 0.0

    def superficie(self, x):
        return self.H + x * self.pendiente if x > 0 else 0.0

    def columna(self, x, y):
        ys = self.superficie(x)
        extra, nf = max(ys - self.H, 0.0), self.profundidad(self.nivel_agua(x)) if self.piezometrica else None
        p, g = self.perfil, self.perfil.estratos[0].gamma
        if y >= self.H:
            return g * (ys - y), (ys - y) / 2
        arriba = self.profundidad(min(ys, self.H))
        return (p.esfuerzo_total(self.profundidad(y), nf) - p.esfuerzo_total(arriba, nf) + g * extra, (ys - y) / 2)

    def suelo(self, x, y):
        return super().suelo(x, min(y, self.H))

    def puntos_de_paso(self):
        return [(0.0, y) for d in (0.0, 0.1, 0.25, 0.5, 0.75, 1.0)
                if (y := -self.punta - d * self.H) >= self.fondo + 1e-6]


def estabilidad_pantalla(r: ResultadoPantalla, metodo: str = "bishop") -> dict:
    """Círculo crítico bajo la punta (no cuenta el ancla): lo que devuelve
    buscar_circulo_critico, con el origen al pie de la excavación."""
    t, nf = r.datos, r.datos.perfil.nivel_freatico
    agua = None
    if nf is not None:
        agua = ((-1e-6, t.H - max(nf, t.H)), (0.0, t.H - nf))
    corte = _CorteInclinado(t.H, 90, PerfilSuelo(t.perfil.estratos, gamma_w=t.perfil.gamma_w), piezometrica=agua)
    corte.punta, corte.pendiente = r.D, math.tan(math.radians(t.beta))
    return {**buscar_circulo_critico(corte, metodo), "talud": corte}
