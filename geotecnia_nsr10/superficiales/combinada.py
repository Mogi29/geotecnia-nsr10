"""Zapata combinada rectangular de dos columnas (NSR-10 C.15.10).

La columna 1 queda a una distancia a1 del borde. La longitud se escoge para que
el centro de la zapata quede en la resultante de servicio, y la presión sea
uniforme; si así no alcanza a cubrir la columna 2, la zapata se alarga y la
presión queda trapezoidal.

A lo largo es una viga rígida cargada por la presión del suelo, lineal y en
equilibrio con cada combinación mayorada. Momentos en las caras de las columnas
(C.15.4.2) y entre ellas; cortante a d de las caras; punzonamiento de cada
columna con punzonamiento_excentrico. A lo ancho, cada columna reparte su carga
en una franja de c1 + d (d/2 a cada lado), con voladizos desde su cara.

Ejes: L en x, de la columna 1 a la 2; B en y; origen en el centro.
Unidades: m, kN, kN·m; f'c y fy en MPa; acero en mm2.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..estructural import barras, columna as seccion_columna, concreto, despiece
from .dimensionamiento import plano_presiones, presiones_suelo
from .diseno import Cargas, Columna, Materiales, Opciones
from .medianeras import H_MAX, punzonamiento_excentrico, redondear_arriba


@dataclass
class ResultadoCombinada:
    columnas: tuple[Columna, Columna]
    x: tuple[float, float]  # ejes de las columnas desde el centro
    B: float
    L: float
    h: float
    d: float
    planta: dict
    punzonamiento: tuple[dict, dict]
    cortante: dict
    inferior: dict  # acero a lo largo, abajo
    superior: dict  # acero a lo largo, arriba, entre columnas
    transversal: list[dict]  # bajo cada columna
    transferencia: tuple[dict, dict]
    diagramas: dict  # combinación -> (x, V, M)
    cantidades: dict
    avisos: list = field(default_factory=list)

    @property
    def cumple(self) -> bool:
        return all(c["cumple"] for c in (*self.punzonamiento, self.cortante, self.inferior, self.superior,
                                         *self.transversal, *self.transferencia))

    def resumen(self) -> str:
        def ref(f):
            r = f["barras"]
            return (f"Mu = {f['Mu']:.1f} kN·m, As = {f['As']:.0f} mm2 -> {r['n']} barras {r['barra']} cada "
                    f"{r['s'] * 100:.0f} cm")
        p, c = self.planta, self.cantidades
        lineas = [
            "ZAPATA COMBINADA - NSR-10",
            f"Dimensiones: largo L = {self.L:.2f} m, ancho B = {self.B:.2f} m, h = {self.h:.2f} m (d = {self.d:.3f} m)",
            f"Ejes de las columnas a {self.L / 2 + self.x[0]:.2f} y {self.L / 2 + self.x[1]:.2f} m del borde",
            f"Servicio: P = {p['P']:.1f} kN, excentricidad {p['e']:.3f} m; q_max = {p['q_max']:.1f} <= q_ef = "
            f"{p['q_ef']:.1f} kPa, q_min = {p['q_min']:.1f} kPa",
            f"Cortante a lo largo: Vu = {self.cortante['Vu']:.1f} <= phiVc = {self.cortante['phiVc']:.1f} kN"]
        lineas += [f"Punzonamiento de la columna {i}, sección de {z['lados']} lados (b0 = {z['b0']:.2f} m): "
                   f"Vu = {z['Vu']:.1f} kN, Mx = {z['Mx']:.1f} kN·m; vu = {z['vu']:.0f} <= {z['phi_vn']:.0f} kPa"
                   for i, z in enumerate(self.punzonamiento, 1)]
        lineas += [f"Acero a lo largo, arriba: {ref(self.superior)}", f"Acero a lo largo, abajo: {ref(self.inferior)}"]
        lineas += [f"Acero a lo ancho bajo la columna {i}, en una franja de {t['franja']:.2f} m: {ref(t)}"
                   for i, t in enumerate(self.transversal, 1)]
        lineas += [f"Columna {i}. {seccion_columna.texto_transferencia(t)}" for i, t in enumerate(self.transferencia, 1)]
        lineas += [f"Acero: {c['acero_kg']:.1f} kg | Concreto: {c['concreto_m3']:.2f} m3", "",
                   "CUMPLE" if self.cumple else "NO CUMPLE"]
        return "\n".join(lineas + [f"Aviso: {a}" for a in self.avisos])


def fuerzas_seccion(x: float, Pu, Mu, columnas, xs, plano, L: float, B: float) -> tuple[float, float]:
    """(V, M) en x, con la carga de cada columna repartida en su ancho y su
    momento en su eje. M positivo: tracción abajo."""
    a, b, _ = plano
    t, q0, q = x + L / 2, a - b * L / 2, a + b * x
    V, M = B * (q0 + q) / 2 * t, B * t ** 2 * (2 * q0 + q) / 6
    for P, m, c, xc in zip(Pu, Mu, columnas, xs):
        izq = xc - c.c1 / 2
        u = min(max(x - izq, 0.0), c.c1)
        V -= P * u / c.c1
        M -= P * u / c.c1 * (x - izq - u / 2) - (m if x > xc else 0.0)
    return V, M


def disenar_combinada(cargas: tuple[Cargas, Cargas], columnas: tuple[Columna, Columna], separacion: float, q_adm: float,
                      a1: Optional[float] = None, materiales: Materiales = Materiales(),
                      opciones: Opciones = Opciones()) -> ResultadoCombinada:
    """Diseña una zapata combinada.

    separacion: entre ejes de columnas [m].
    a1: del borde al eje de la columna 1 [m]; por defecto c1/2, la columna 1 medianera.
    cargas: la axial y Mx (positivo hacia la columna 2); My debe ser cero.
    opciones: se usan Df, gamma_prom, recubrimiento, h_inicial y barra_supuesta.
    """
    op, mat = opciones, materiales
    k1, k2 = columnas
    a1 = k1.c1 / 2 if a1 is None else a1
    if a1 < k1.c1 / 2 - 1e-9:
        raise ValueError("La columna 1 se sale de la zapata: a1 debe ser al menos la mitad de su lado")
    if separacion <= (k1.c1 + k2.c1) / 2:
        raise ValueError("Las columnas se tocan: aumente la separación")
    if any(c.MyD or c.MyL for c in cargas):
        raise ValueError("La zapata combinada no incluye momentos en la dirección corta (My)")
    q_ef = q_adm - op.gamma_prom * op.Df
    if q_ef <= 0:
        raise ValueError("La presión admisible no alcanza para el peso del relleno")
    (P1, M1, _), (P2, M2, _) = (c.servicio() for c in cargas)
    if P1 <= 0 or P2 <= 0:
        raise ValueError("Las dos columnas deben tener carga de compresión")
    P = P1 + P2
    resultante = a1 + (P2 * separacion + M1 + M2) / P  # desde el borde
    L = redondear_arriba(max(2 * resultante, a1 + separacion + k2.c1 / 2))
    xs, e = (a1 - L / 2, a1 + separacion - L / 2), resultante - L / 2
    B = redondear_arriba(max(k1.c2, k2.c2) + 0.30)
    if abs(e) > L / 6:
        raise ValueError("La resultante sale del tercio medio porque la columna 1 tiene mucha más carga que la 2: aumente a1")
    while (q := presiones_suelo(P, P * e, 0.0, L, B))[0] > q_ef + 1e-9:
        B = round(B + 0.05, 3)
        if B > 10:
            raise ValueError("No se encontró una zapata combinada con ancho de hasta 10 m")
    planta = {"P": P, "e": e, "q_ef": q_ef, "q_max": q[0], "q_min": q[1]}

    caras = [(x - c.c1 / 2, x + c.c1 / 2) for c, x in zip(columnas, xs)]
    xd = sorted({-L / 2 + L * i / 300 for i in range(301)} | {x for par in caras for x in par if abs(x) <= L / 2})
    combos, diagramas = [], {}
    M_inf = M_sup = 0.0
    for nombre, (Pu1, Mu1, _) in cargas[0].combinaciones_ultimas().items():
        Pu2, Mu2, _ = cargas[1].combinaciones_ultimas()[nombre]
        M = Pu1 * xs[0] + Pu2 * xs[1] + Mu1 + Mu2
        if abs(M) > (Pu1 + Pu2) * L / 6:
            raise ValueError(f"Con la combinación {nombre} parte de la zapata se despega: aumente a1")
        args = ((Pu1, Pu2), (Mu1, Mu2), columnas, xs, plano_presiones(Pu1 + Pu2, M, 0.0, L, B), L, B)
        combos.append(args)
        Vd, Md = zip(*(fuerzas_seccion(x, *args) for x in xd))
        diagramas[nombre] = (xd, list(Vd), list(Md))
        fuera = [m for x, m in zip(xd, Md) if not any(a + 1e-9 < x < b - 1e-9 for a, b in caras)]
        M_inf, M_sup = max(M_inf, *fuera), max(M_sup, -min(fuera))
    Pu_max = [max(c[0][i] for c in combos) for i in (0, 1)]

    db, h, rec = barras.BARRAS[op.barra_supuesta][0], op.h_inicial, op.recubrimiento
    while True:
        if h > H_MAX + 1e-9:
            raise ValueError(f"No se encontró una altura h <= {H_MAX} m que cumpla")
        d = concreto.peralte_efectivo(h, rec, db)
        criticas = [x for a, b in caras for x in (a - d, b + d)
                    if abs(x) < L / 2 and not any(m - d + 1e-9 < x < n + d - 1e-9 for m, n in caras)]
        Vu = max((abs(fuerzas_seccion(x, *args)[0]) for x in criticas for args in combos), default=0.0)
        phiVc = concreto.PHI_CORTANTE * concreto.resistencia_una_direccion(B, d, mat.fc, mat.lam)
        v = {"Vu": Vu, "phiVc": phiVc, "relacion": Vu / phiVc, "cumple": Vu <= phiVc}
        pz = tuple(max((punzonamiento_excentrico(Pu[i], Mu[i], 0.0, xs[i], 0.0, columnas[i], d, L, B, plano, mat.fc,
                                                 mat.lam) for Pu, Mu, _, _, plano, _, _ in combos),
                       key=lambda p: p["relacion"]) for i in (0, 1))
        inf, sup = (concreto.acero_flexion(M, B, d, h, mat.fc, mat.fy) for M in (M_inf, M_sup))
        trans = []
        for (a, b), c, Pu in zip(caras, columnas, Pu_max):
            franja = min(b + d / 2, L / 2) - max(a - d / 2, -L / 2)
            Mt = Pu / B * ((B - c.c2) / 2) ** 2 / 2
            trans.append({**concreto.acero_flexion(Mt, franja, d, h, mat.fc, mat.fy), "franja": franja})
        tb = tuple(seccion_columna.transferencia_base(Pu, c.c1, c.c2, 2 * (L / 2 - abs(x)), B, h, h - rec - 2 * db,
                                                      mat.fc, mat.fy, lam=mat.lam)
                   for Pu, c, x in zip(Pu_max, columnas, xs))
        if d >= 0.15 and all(c["cumple"] for c in (v, *pz, inf, sup, *trans, *tb)):  # d mínimo: C.15.7
            try:
                for f, ancho in [(inf, B), (sup, B), *((t, t["franja"] + 2 * rec) for t in trans)]:
                    f["barras"] = barras.seleccionar_barras(f["As"], ancho, h, rec)
                mayor = max(f["barras"]["db"] for f in (inf, sup, *trans))
                if mayor <= db + 1e-9:
                    break
                db = mayor
                continue
            except ValueError:
                pass  # las barras no caben: más altura
        h = round(h + 0.05, 3)

    peso = sum(f["barras"]["n"] * (lado - 2 * rec) * barras.PESO_LINEAL[f["barras"]["barra"]]
               for f, lado in [(inf, L), (sup, L), *((t, B) for t in trans)])
    avisos = ["Fuera de las franjas de las columnas ponga acero a lo ancho con la cuantía mínima (C.7.12.2.1); no está en "
              "las cantidades. El anclaje de las barras no se revisa: van corridas y con gancho en los extremos."]
    if abs(e) > 0.03:
        avisos.append("El centro de la zapata no coincide con la resultante: la presión queda trapezoidal.")
    return ResultadoCombinada(columnas, xs, B, L, h, d, planta, pz, v, inf, sup, trans, tb, diagramas,
                              despiece.cantidades([{"peso": peso}], B, L, h), avisos)
