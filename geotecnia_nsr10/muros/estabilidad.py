"""Estabilidad externa de muros de contención: volcamiento, deslizamiento,
excentricidad y capacidad portante de la base, comparadas con los factores
de seguridad indirectos mínimos de la NSR-10 (Tabla H.6.9-1 y, para la
capacidad portante, Tabla H.4.7-1).

Empuje de tierras
- Muro en voladizo: empuje activo de Rankine sobre el trasdós virtual, el
  plano vertical que pasa por el extremo del talón, de altura
      H' = H + (longitud del talón) tan(alpha),
  inclinado alpha (paralelo al relleno). El suelo sobre el talón se mueve
  con el muro y su peso cuenta como fuerza estabilizante.
- Muro de gravedad: empuje activo de Coulomb sobre la cara trasera del
  cuerpo prolongada hasta la cara inferior de la base (H' = H), con
  fricción muro-relleno delta (por defecto 2/3 phi) e inclinado
  delta + theta respecto a la horizontal. No se cuenta el peso del suelo
  sobre la cara trasera ni sobre el talón.
En los dos casos Pa = 1/2 gamma H'^2 Ka actúa a H'/3 sobre la cara inferior
de la base. Una sobrecarga uniforme q sobre el relleno agrega
Ka q H' cos(theta) cos(alpha) / cos(theta - alpha), aplicado a H'/2. Una
sobrecarga en franja (empujes.SobrecargaFranja, a una distancia b' del plano
del empuje) agrega una fuerza horizontal por elasticidad (Das, Ec. 7.33 a
7.39), sin componente vertical ni peso sobre el muro.

Sismo (coeficientes kh, kv): incremento de Mononobe-Okabe
dPAE = 1/2 gamma H'^2 [(1 - kv) KAE - Ka], aplicado a 0.6 H' (Seed y
Whitman, como lo presenta Das), más las fuerzas de inercia kh W del muro y
del suelo sobre el talón; los pesos se multiplican por (1 - kv).

Verificaciones (Das, "Principios de ingeniería de cimentaciones", capítulo
de muros de contención):
- Volcamiento respecto a la punta de la puntera: FS = suma MR / suma Mo.
- Deslizamiento: FS = [suma V tan(k1 phi2) + B k2 c2 + Pp] / suma Fh. La
  NSR-10 (H.6.7 b) exige garantizarlo sin el empuje pasivo frente a la
  puntera, así que Pp solo se suma en un valor informativo.
  Un dentellón bajo la base (MuroVoladizo.llave, H.6.7 b-3) de profundidad k sí
  aporta: el empuje pasivo del suelo frente a él, entre D y D + k,
      Pk = 1/2 gamma Kp [(D + k)^2 - D^2] + 2 c raíz(Kp) k,
  sin contar el aumento de presión por la carga de la base (conservador).
- Excentricidad: e = B/2 - (suma MR - suma Mo) / suma V.
- Capacidad portante: ecuación de Meyerhof para cimentación corrida con
  ancho efectivo B' = B - 2e, factores de profundidad con D/B' y de
  inclinación de la carga psi = atan(suma Fh / suma V); FS = qu / q_max.

La sobrecarga sobre el talón no se cuenta como fuerza estabilizante en el
volcamiento ni en el deslizamiento (puede no estar presente), pero sí en la
capacidad portante. El suelo sobre la puntera no se cuenta (conservador).

Agua en el relleno (Relleno.hw, altura del agua sobre la cara inferior de la
base; 0 = relleno drenado, lo normal porque la NSR-10 H.6.5 exige filtros y
drenajes). Cuando no se puede drenar, el empuje del agua se suma al de tierras:
- empuje activo con el esfuerzo efectivo: gamma sobre el agua y
  gamma' = gamma_sat - gamma_w debajo;
- empuje del agua 1/2 gamma_w hw^2, normal al plano del empuje, a hw/3;
- subpresión triangular en la base, de gamma_w hw en el talón a cero en la
  puntera (el agua delante del muro está al nivel de la base);
- el suelo sobre el talón pesa gamma_sat bajo el agua, y la capacidad portante
  usa gamma' de la fundación;
- el incremento sísmico usa el peso total medio del relleno (gamma_sat bajo el
  agua), como si el agua se moviera con el suelo.

Unidades: m, kN, kPa, kN/m3, grados; fuerzas y momentos por metro de muro.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..empujes import SobrecargaFranja, ka_coulomb, ka_rankine, kae_mononobe_okabe, kp_rankine
from ..suelo.perfil import GAMMA_W
from ..superficiales.capacidad import capacidad_franja_inclinada
from .geometria import MuroGravedad, MuroVoladizo, Seccion

# NSR-10 Tabla H.6.9-1 (deslizamiento, volcamiento, excentricidad y estabilidad
# general permanente, que calcula muros.general) y
# Tabla H.4.7-1 (capacidad portante: CM + CV normal y con sismo seudoestático)
LIMITES_NSR10 = {
    "estático": {"deslizamiento": 1.60, "volcamiento": 3.00, "excentricidad": 1 / 6, "portante": 3.0,
                 "general": 1.50},
    "sismo": {"deslizamiento": 1.05, "volcamiento": 2.00, "excentricidad": 1 / 4, "portante": 1.5,
              "general": 1.05},
}
D_MINIMO_NSR10 = 1.0  # H.6.7 (a): desplante mínimo bajo el terreno frente al muro [m]


@dataclass
class Relleno:
    """Relleno granular detrás del muro (sin cohesión)."""

    gamma: float  # peso unitario [kN/m3]
    phi: float  # ángulo de fricción [grados]
    alpha: float = 0.0  # inclinación de la superficie del relleno [grados]
    delta: float | None = None  # fricción muro-relleno en muros de gravedad; None = 2/3 phi
    Ka: float | None = None  # coeficiente activo impuesto (por ejemplo, del estudio de suelos)
    hw: float = 0.0  # altura del agua sobre la cara inferior de la base [m]
    gamma_sat: float | None = None  # peso unitario bajo el agua; None = gamma

    def __post_init__(self):
        if self.gamma <= 0 or not 0 < self.phi < 50:
            raise ValueError("El relleno necesita gamma > 0 y phi entre 0 y 50 grados")
        if not 0 <= self.alpha < self.phi:
            raise ValueError("La inclinación del relleno debe estar entre 0 y phi")
        if self.Ka is not None and not 0 < self.Ka < 1:
            raise ValueError("Ka debe estar entre 0 y 1")
        if self.hw < 0 or (self.hw > 0 and self.gamma_bajo_agua <= GAMMA_W):
            raise ValueError("La altura del agua no puede ser negativa y gamma_sat debe ser mayor que el del agua")

    @property
    def gamma_bajo_agua(self) -> float:
        return self.gamma_sat if self.gamma_sat is not None else self.gamma

    def empuje(self, K: float, H: float, hw: float) -> tuple[float, float]:
        """(P, y): empuje del suelo [kN/m] con coeficiente K en una altura H, con el
        agua a hw sobre su base, y altura de la resultante. Con hw = 0 es
        1/2 gamma H^2 K a H/3."""
        hw = min(hw, H)
        seco, sumergido = H - hw, self.gamma_bajo_agua - GAMMA_W if hw > 0 else 0.0
        partes = [(self.gamma * seco ** 2 / 2, hw + seco / 3), (self.gamma * seco * hw, hw / 2),
                  (sumergido * hw ** 2 / 2, hw / 3)]
        P = sum(p for p, _ in partes)
        return K * P, sum(p * y for p, y in partes) / P


@dataclass
class SueloFundacion:
    """Suelo bajo la base del muro."""

    gamma: float  # [kN/m3]
    phi: float  # [grados]
    c: float = 0.0  # [kPa]
    D: float = 1.0  # profundidad de la cara inferior de la base bajo el terreno frente al muro [m]
    k1: float = 2 / 3  # fricción base-suelo: delta' = k1 phi
    k2: float = 2 / 3  # adhesión base-suelo: ca = k2 c
    gamma_sat: float | None = None  # solo si hay agua en el relleno; None = gamma

    def __post_init__(self):
        if self.gamma <= 0 or not 0 <= self.phi < 50 or self.c < 0 or self.D < 0:
            raise ValueError("Suelo de fundación inválido")

    @property
    def gamma_bajo_agua(self) -> float:
        return self.gamma_sat if self.gamma_sat is not None else self.gamma


@dataclass(frozen=True)
class PlanoEmpuje:
    """Plano sobre el que actúa el empuje: trasdós virtual (voladizo) o cara
    trasera prolongada (gravedad)."""

    x0: float  # abscisa del plano en y = 0 [m]
    altura: float  # H' [m]
    theta: float  # inclinación respecto a la vertical [grados]
    delta: float  # ángulo de la fuerza respecto a la normal al plano [grados]
    teoria: str

    def x(self, y: float) -> float:
        return self.x0 - y * math.tan(math.radians(self.theta))

    @property
    def angulo(self) -> float:
        """Ángulo de la fuerza respecto a la horizontal [grados]."""
        return self.delta + self.theta


def plano_empuje(muro, relleno: Relleno) -> PlanoEmpuje:
    if isinstance(muro, MuroVoladizo):
        talon_total = muro.B - muro.x_trasdos
        H = muro.H + talon_total * math.tan(math.radians(relleno.alpha))
        return PlanoEmpuje(muro.B, H, 0.0, relleno.alpha, "Rankine (trasdós virtual)")
    if isinstance(muro, MuroGravedad):
        theta = muro.theta
        x0 = muro.x_trasdos + muro.H * math.tan(math.radians(theta))
        delta = relleno.delta if relleno.delta is not None else 2 / 3 * relleno.phi
        return PlanoEmpuje(x0, muro.H, theta, delta, "Coulomb (cara trasera)")
    raise TypeError("Tipo de muro desconocido")


def secciones_suelo(muro, relleno: Relleno) -> list[Seccion]:
    """Suelo que se mueve con el muro: el que está sobre el talón de un muro
    en voladizo, hasta el trasdós virtual."""
    if not isinstance(muro, MuroVoladizo):
        return []
    xt, B, hb, H = muro.x_trasdos, muro.B, muro.espesor_base, muro.H
    y_extremo = H + (B - xt) * math.tan(math.radians(relleno.alpha))
    poligono = ((xt, hb), (B, hb), (B, y_extremo), (xt, H))
    secciones = [Seccion("Relleno sobre el talón", poligono, relleno.gamma, "suelo")]
    if relleno.hw > hb and relleno.gamma_bajo_agua != relleno.gamma:
        agua = ((xt, hb), (B, hb), (B, relleno.hw), (xt, relleno.hw))
        secciones.append(Seccion("Saturación del relleno sobre el talón", agua,
                                 relleno.gamma_bajo_agua - relleno.gamma, "suelo"))
    return secciones


def coeficientes(muro, relleno: Relleno, kh: float = 0.0, kv: float = 0.0) -> dict:
    """Ka estático (el impuesto o el de la teoría) y, con sismo, KAE y el Ka de
    Coulomb consistente con él (para el incremento dPAE)."""
    plano = plano_empuje(muro, relleno)
    if plano.theta == 0 and plano.delta == relleno.alpha:
        Ka_teoria = ka_rankine(relleno.phi, relleno.alpha)
    else:
        Ka_teoria = ka_coulomb(relleno.phi, plano.delta, plano.theta, relleno.alpha)
    Ka = relleno.Ka if relleno.Ka is not None else Ka_teoria
    r = {"Ka": Ka, "Ka_teoria": Ka_teoria, "KAE": None}
    if kh > 0 or kv != 0:
        r["KAE"] = kae_mononobe_okabe(relleno.phi, kh, kv, plano.delta, plano.theta, relleno.alpha)
        r["Ka_MO"] = ka_coulomb(relleno.phi, plano.delta, plano.theta, relleno.alpha)
    return r


def _fuerza(nombre, tipo, carga, V, H, x, y, solo_portante=False) -> dict:
    """carga: tipo de carga de la NSR-10 (B.2.4) para las combinaciones del
    diseño estructural: D (concreto), H (peso y empuje del suelo), L
    (sobrecarga) o E (sismo)."""
    return {"nombre": nombre, "tipo": tipo, "carga": carga, "V": V, "H": H, "x": x, "y": y,
            "M_estabilizante": V * x, "M_volcante": H * y if H else 0.0,
            "solo_portante": solo_portante}


def fuerzas_muro(muro, relleno: Relleno, sobrecarga: float = 0.0, kh: float = 0.0,
                 kv: float = 0.0, franja: SobrecargaFranja | None = None) -> tuple[list[dict], dict]:
    """Fuerzas sobre el muro por metro: pesos (V hacia abajo) y empujes (H hacia
    la puntera), con su punto de aplicación (x, y) respecto a la punta de la
    puntera. Devuelve (fuerzas, datos del empuje)."""
    if sobrecarga < 0 or kh < 0 or not -0.5 < kv < 0.5:
        raise ValueError("Sobrecarga y kh no pueden ser negativos; |kv| < 0.5")
    if relleno.hw > muro.H:
        raise ValueError("El agua no puede estar por encima de la corona del muro")
    plano = plano_empuje(muro, relleno)
    k = coeficientes(muro, relleno, kh, kv)
    a = math.radians(plano.angulo)
    Hp, hw = plano.altura, relleno.hw

    fuerzas = []
    for s in muro.secciones_concreto() + secciones_suelo(muro, relleno):
        x, y = s.centroide
        carga = "D" if s.material == "concreto" else "H"
        fuerzas.append(_fuerza(s.nombre, "peso", carga, s.peso * (1 - kv), 0.0, x, y))
    if kh > 0:
        for s in muro.secciones_concreto() + secciones_suelo(muro, relleno):
            x, y = s.centroide
            fuerzas.append(_fuerza(f"Inercia: {s.nombre.lower()}", "sismo", "E", 0.0, kh * s.peso, x, y))

    Pa, y = relleno.empuje(k["Ka"], Hp, hw)
    fuerzas.append(_fuerza("Empuje activo", "empuje", "H", Pa * math.sin(a), Pa * math.cos(a),
                           plano.x(y), y))
    Pw = GAMMA_W * hw ** 2 / 2
    if hw > 0:
        fuerzas.append(_fuerza("Empuje del agua", "agua", "H", Pw * math.tan(math.radians(plano.theta)), Pw,
                               plano.x(hw / 3), hw / 3))
        fuerzas.append(_fuerza("Subpresión en la base", "agua", "H", -GAMMA_W * hw * muro.B / 2, 0.0,
                               2 / 3 * muro.B, 0.0))
    Pq = 0.0
    if sobrecarga > 0:
        t, al = math.radians(plano.theta), math.radians(relleno.alpha)
        Pq = k["Ka"] * sobrecarga * Hp * math.cos(t) * math.cos(al) / math.cos(t - al)
        y = Hp / 2
        fuerzas.append(_fuerza("Empuje por sobrecarga", "sobrecarga", "L", Pq * math.sin(a),
                               Pq * math.cos(a), plano.x(y), y))
        if isinstance(muro, MuroVoladizo):
            ancho = muro.B - muro.x_trasdos
            fuerzas.append(_fuerza("Sobrecarga sobre el talón", "sobrecarga", "L", sobrecarga * ancho, 0.0,
                                   muro.x_trasdos + ancho / 2, None, solo_portante=True))
    Pf = 0.0
    if franja is not None and franja.q > 0:
        Pf, y = franja.empuje(Hp)
        fuerzas.append(_fuerza("Empuje por sobrecarga en franja", "sobrecarga", "L", 0.0, Pf, plano.x(y), y))
    dPAE = 0.0
    if k["KAE"] is not None:
        g = (relleno.gamma * (Hp ** 2 - hw ** 2) + relleno.gamma_bajo_agua * hw ** 2) / Hp ** 2
        dPAE = 0.5 * g * Hp ** 2 * ((1 - kv) * k["KAE"] - k["Ka_MO"])
        y = 0.6 * Hp
        fuerzas.append(_fuerza("Incremento sísmico del empuje", "sismo", "E", dPAE * math.sin(a),
                               dPAE * math.cos(a), plano.x(y), y))
    datos = {"plano": plano, **k, "Pa": Pa, "Pw": Pw, "Pq": Pq, "Pf": Pf, "dPAE": dPAE,
             "Ph": Pa * math.cos(a), "Pv": Pa * math.sin(a)}
    return fuerzas, datos


def presiones_contacto(V: float, e: float, B: float) -> tuple[float, float, float]:
    """Presiones en la punta de la puntera y en el extremo del talón y longitud
    de contacto. e > 0 si la resultante cae hacia la puntera."""
    if V <= 0 or abs(e) >= B / 2:
        raise ValueError("La resultante cae fuera de la base: el muro se vuelca")
    if abs(e) <= B / 6:
        q1, q2 = V / B * (1 + 6 * e / B), V / B * (1 - 6 * e / B)
        return q1, q2, B
    largo = 3 * (B / 2 - abs(e))
    qmax = 2 * V / largo
    return (qmax, 0.0, largo) if e > 0 else (0.0, qmax, largo)


@dataclass
class ResultadoMuro:
    condicion: str  # "estático" o "sismo"
    muro: object
    fuerzas: list[dict]
    empuje: dict
    V: float
    Fh: float
    MR: float
    Mo: float
    FS_volcamiento: float
    FS_deslizamiento: float
    FS_deslizamiento_pasivo: float
    Pp: float
    Pk: float  # resistencia del dentellón [kN/m]
    e: float
    q_puntera: float
    q_talon: float
    contacto: float
    capacidad: dict
    FS_portante: float
    chequeos: list[dict] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    @property
    def B(self) -> float:
        return self.muro.B

    @property
    def cumple(self) -> bool:
        return all(c["cumple"] for c in self.chequeos)

    def resumen(self) -> str:
        m, emp = self.muro, self.empuje
        plano = emp["plano"]
        lineas = [
            f"MURO {'EN VOLADIZO' if m.tipo == 'voladizo' else 'DE GRAVEDAD'} - condición {self.condicion}",
            f"B = {m.B:.2f} m   H = {m.H:.2f} m",
            f"Empuje: {plano.teoria}, H' = {plano.altura:.3f} m, Ka = {emp['Ka']:.4f}"
            + (f", KAE = {emp['KAE']:.4f}" if emp["KAE"] is not None else ""),
            f"  Pa = {emp['Pa']:.2f} kN/m  (Ph = {emp['Ph']:.2f}, Pv = {emp['Pv']:.2f}), "
            f"inclinado {plano.angulo:.2f}° sobre la horizontal",
            "",
            f"{'Fuerza':34s} {'V [kN]':>9s} {'H [kN]':>9s} {'x [m]':>7s} {'y [m]':>7s} "
            f"{'MR [kN·m]':>10s} {'Mo [kN·m]':>10s}",
        ]
        for f in self.fuerzas:
            y = "-" if f["y"] is None else f"{f['y']:.3f}"
            nota = "  (solo capacidad portante)" if f["solo_portante"] else ""
            lineas.append(f"{f['nombre']:34s} {f['V']:9.2f} {f['H']:9.2f} {f['x']:7.3f} {y:>7s} "
                          f"{f['M_estabilizante']:10.2f} {f['M_volcante']:10.2f}{nota}")
        lineas += [
            f"{'Suma':34s} {self.V:9.2f} {self.Fh:9.2f} {'':7s} {'':7s} {self.MR:10.2f} {self.Mo:10.2f}",
            "",
            f"FS volcamiento = {self.FS_volcamiento:.2f}",
            f"FS deslizamiento sin pasivo = {self.FS_deslizamiento:.2f}"
            f"   (con pasivo Pp = {self.Pp:.1f} kN/m: {self.FS_deslizamiento_pasivo:.2f})",
            *([f"  incluye el dentellón: Pk = {self.Pk:.1f} kN/m"] if self.Pk > 0 else []),
            f"e = {self.e:.3f} m (B/6 = {m.B / 6:.3f} m), q puntera = {self.q_puntera:.1f} kPa, "
            f"q talón = {self.q_talon:.1f} kPa",
            f"qu = {self.capacidad['qu']:.1f} kPa (B' = {self.capacidad['B_ef']:.3f} m, "
            f"psi = {self.capacidad['psi']:.2f}°), FS capacidad portante = {self.FS_portante:.2f}",
            "",
            "Chequeos (NSR-10):",
        ]
        for c in self.chequeos:
            lineas.append(f"  {c['verificacion']:42s} {c['valor']:8.3f} {c['operador']} {c['limite']:.3f}"
                          f"  {'cumple' if c['cumple'] else 'NO CUMPLE'}  ({c['referencia']})")
        for a in self.avisos:
            lineas.append(f"Aviso: {a}")
        return "\n".join(lineas)


def analizar_muro(muro, relleno: Relleno, fundacion: SueloFundacion, sobrecarga: float = 0.0,
                  kh: float = 0.0, kv: float = 0.0, limites: dict | None = None,
                  franja: SobrecargaFranja | None = None) -> ResultadoMuro:
    """Estabilidad externa en una condición (estática si kh = 0, sísmica si kh > 0)."""
    condicion = "sismo" if kh > 0 else "estático"
    lim = (limites or LIMITES_NSR10)[condicion]
    fuerzas, emp = fuerzas_muro(muro, relleno, sobrecarga, kh, kv, franja)
    B = muro.B

    estab = [f for f in fuerzas if not f["solo_portante"]]
    V = sum(f["V"] for f in estab)
    Fh = sum(f["H"] for f in estab)
    MR = sum(f["M_estabilizante"] for f in estab)
    Mo = sum(f["M_volcante"] for f in estab)
    FS_volc = MR / Mo if Mo > 0 else math.inf

    f2 = fundacion
    resiste = V * math.tan(math.radians(f2.k1 * f2.phi)) + B * f2.k2 * f2.c
    Kp = kp_rankine(f2.phi)
    Pp = 0.5 * Kp * f2.gamma * f2.D ** 2 + 2 * f2.c * math.sqrt(Kp) * f2.D
    k_llave = getattr(muro, "llave", 0.0)
    g_llave = f2.gamma_bajo_agua - GAMMA_W if relleno.hw > 0 else f2.gamma
    # esfuerzo efectivo medio frente al dentellón, por Kp, más la cohesión
    Pk = (Kp * (f2.gamma * f2.D + g_llave * k_llave / 2) + 2 * f2.c * math.sqrt(Kp)) * k_llave
    resiste += Pk
    FS_desl = resiste / Fh if Fh > 0 else math.inf
    FS_desl_p = (resiste + Pp) / Fh if Fh > 0 else math.inf
    e = B / 2 - (MR - Mo) / V

    # capacidad portante: incluye la sobrecarga sobre el talón
    extra = [f for f in fuerzas if f["solo_portante"]]
    Vb = V + sum(f["V"] for f in extra)
    eb = B / 2 - (MR + sum(f["M_estabilizante"] for f in extra) - Mo) / Vb
    q1, q2, contacto = presiones_contacto(Vb, eb, B)
    psi = math.degrees(math.atan(Fh / Vb))
    B_ef = B - 2 * abs(eb)
    g_base = f2.gamma_bajo_agua - GAMMA_W if relleno.hw > 0 else f2.gamma
    if g_base <= 0:
        raise ValueError("Con agua en el relleno, gamma_sat de la fundación debe ser mayor que el del agua")
    cap = capacidad_franja_inclinada(f2.c, f2.phi, g_base, f2.gamma * f2.D, B_ef, f2.D, psi)
    cap.update({"psi": psi, "B_ef": B_ef, "e": eb, "V": Vb})
    FS_port = cap["qu"] / max(q1, q2)

    chequeos = [
        {"verificacion": "Deslizamiento (sin empuje pasivo)", "valor": FS_desl, "operador": ">=",
         "limite": lim["deslizamiento"], "referencia": "Tabla H.6.9-1 y H.6.7 (b)"},
        {"verificacion": "Volcamiento: momento resistente / actuante", "valor": FS_volc,
         "operador": ">=", "limite": lim["volcamiento"], "referencia": "Tabla H.6.9-1"},
        {"verificacion": "Volcamiento: excentricidad e/B", "valor": abs(e) / B, "operador": "<=",
         "limite": lim["excentricidad"], "referencia": "Tabla H.6.9-1"},
        {"verificacion": "Capacidad portante", "valor": FS_port, "operador": ">=",
         "limite": lim["portante"], "referencia": "Tabla H.4.7-1"},
    ]
    for c in chequeos:
        c["cumple"] = c["valor"] >= c["limite"] if c["operador"] == ">=" else c["valor"] <= c["limite"] + 1e-12

    avisos = []
    if f2.D < D_MINIMO_NSR10:
        avisos.append(f"La base está a {f2.D:.2f} m bajo el terreno frente al muro; la NSR-10 (H.6.7 a) "
                      f"pide desplantarla al menos a {D_MINIMO_NSR10:.1f} m.")
    if contacto < B - 1e-9:
        avisos.append(f"La base no está comprimida en todo su ancho (contacto {contacto:.2f} m de "
                      f"{B:.2f} m): la resultante cae fuera del tercio central.")
    if relleno.hw > 0:
        avisos.append(f"Relleno con agua hasta {relleno.hw:.2f} m sobre la base. La NSR-10 (H.6.5) exige "
                      "filtros y drenajes detrás del muro aunque se diseñe para la presión del agua.")
    if relleno.Ka is not None:
        avisos.append(f"Se usó Ka = {relleno.Ka:.4f} dado por el usuario (la teoría da "
                      f"{emp['Ka_teoria']:.4f}).")

    return ResultadoMuro(condicion, muro, fuerzas, emp, V, Fh, MR, Mo, FS_volc, FS_desl, FS_desl_p,
                         Pp, Pk, e, q1, q2, contacto, cap, FS_port, chequeos, avisos)


def verificar_muro(muro, relleno: Relleno, fundacion: SueloFundacion, sobrecarga: float = 0.0,
                   kh: float = 0.0, kv: float = 0.0, limites: dict | None = None,
                   franja: SobrecargaFranja | None = None) -> dict:
    """Condición estática y, si kh > 0, condición sísmica seudoestática."""
    r = {"estático": analizar_muro(muro, relleno, fundacion, sobrecarga, 0.0, 0.0, limites, franja),
         "sismo": None}
    if kh > 0:
        r["sismo"] = analizar_muro(muro, relleno, fundacion, sobrecarga, kh, kv, limites, franja)
    return r
