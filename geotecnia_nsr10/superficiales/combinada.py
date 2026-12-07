"""Zapata combinada de dos columnas, rectangular o trapezoidal (NSR-10 C.15.10).

La columna 1 queda a una distancia a1 del borde. La longitud se escoge para que
el centro de la zapata quede en la resultante de servicio, y la presión sea
uniforme. Si así no alcanza a cubrir la columna 2, la zapata se alarga hasta
cubrirla y hay dos salidas:
- rectangular: la presión queda trapezoidal;
- trapezoidal, más ancha del lado de la columna 1: los anchos B1 y B2 salen de
  que el centroide quede en la resultante, a x' del borde, y la presión uniforme:
      B1 + B2 = 2A/L,   x' = (L/3) (B1 + 2 B2)/(B1 + B2)
  (Das; Bowles), con x' entre L/3 y L/2.

A lo largo es una viga rígida cargada por la presión del suelo, lineal y en
equilibrio con cada combinación mayorada. Momentos en las caras de las columnas
(C.15.4.2) y entre ellas; cortante a d de las caras; punzonamiento de cada
columna con punzonamiento_excentrico. A lo ancho, cada columna reparte su carga
en una franja de c1 + d (d/2 a cada lado), con voladizos desde su cara.
En la trapezoidal, el ancho de cada sección es el suyo: el acero a lo largo va con
la separación que pida la sección más exigida, y las barras de los lados se cortan
en el borde inclinado; el punzonamiento usa el
ancho menor de la zona de la columna, y el acero a lo ancho, el mayor de la franja.
Con un perfil de suelo, la capacidad portante usa el ancho medio y L - 2e.

Ejes: L en x, de la columna 1 a la 2; B en y; origen en el centro.
Unidades: m, kN, kN·m; f'c y fy en MPa; acero en mm2.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..estructural import barras, columna as seccion_columna, concreto, despiece
from ..suelo import PerfilSuelo
from .diseno import Cargas, Columna, Materiales, Opciones, _asentamientos, presion_efectiva, texto_geotecnia
from .medianeras import H_MAX, punzonamiento_excentrico, redondear_arriba, texto_punzonamiento


@dataclass
class ResultadoCombinada:
    columnas: tuple[Columna, Columna]
    x: tuple[float, float]  # ejes de las columnas desde el centro
    B: float  # ancho en el borde de la columna 1
    B2: float  # ancho en el otro borde; igual a B si es rectangular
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
    geotecnia: Optional[dict] = None
    asentamientos: Optional[dict] = None

    @property
    def cumple(self) -> bool:
        return all(c["cumple"] for c in (*self.punzonamiento, self.cortante, self.inferior, self.superior,
                                         *self.transversal, *self.transferencia)
                   ) and (self.asentamientos or {}).get("cumple") is not False

    @property
    def texto_ancho(self) -> str:
        return f"{self.B:.2f}" if self.B == self.B2 else f"{self.B:.2f} a {self.B2:.2f}"

    def resumen(self) -> str:
        def ref(f):
            r = f["barras"]
            return (f"Mu = {f['Mu']:.1f} kN·m, As = {f['As']:.0f} mm2 -> {r['n']} barras {r['barra']} cada "
                    f"{r['s'] * 100:.0f} cm")
        p, c = self.planta, self.cantidades
        lineas = [
            "ZAPATA COMBINADA - NSR-10",
            f"Dimensiones: largo L = {self.L:.2f} m, ancho B = {self.texto_ancho} m, h = {self.h:.2f} m (d = {self.d:.3f} m)",
            f"Ejes de las columnas a {self.L / 2 + self.x[0]:.2f} y {self.L / 2 + self.x[1]:.2f} m del borde",
            *texto_geotecnia(self.geotecnia, self.asentamientos),
            f"Servicio: P = {p['P']:.1f} kN, excentricidad {p['e']:.3f} m; q_max = {p['q_max']:.1f} <= q_ef = "
            f"{p['q_ef']:.1f} kPa, q_min = {p['q_min']:.1f} kPa",
            f"Cortante a lo largo: Vu = {self.cortante['Vu']:.1f} <= phiVc = {self.cortante['phiVc']:.1f} kN"]
        lineas += [f"Punzonamiento de la columna {i}: {texto_punzonamiento(z)}" for i, z in enumerate(self.punzonamiento, 1)]
        lineas += [f"Acero a lo largo, arriba: {ref(self.superior)}", f"Acero a lo largo, abajo: {ref(self.inferior)}"]
        lineas += [f"Acero a lo ancho bajo la columna {i}, en una franja de {t['franja']:.2f} m: {ref(t)}"
                   for i, t in enumerate(self.transversal, 1)]
        lineas += [f"Columna {i}. {seccion_columna.texto_transferencia(t)}" for i, t in enumerate(self.transferencia, 1)]
        lineas += [f"Acero: {c['acero_kg']:.1f} kg | Concreto: {c['concreto_m3']:.2f} m3", "",
                   "CUMPLE" if self.cumple else "NO CUMPLE"]
        return "\n".join(lineas + [f"Aviso: {a}" for a in self.avisos])


def plano_trapecio(P: float, M: float, L: float, B1: float, B2: float) -> tuple[float, float, float]:
    """(a, b, 0) de la presión q = a + b x bajo un trapecio, con x y M desde L/2."""
    A, xc = L * (B1 + B2) / 2, L / 3 * (B1 + 2 * B2) / (B1 + B2) - L / 2
    b = (M - P * xc) * 36 * (B1 + B2) / (L ** 3 * (B1 ** 2 + 4 * B1 * B2 + B2 ** 2))
    return P / A - b * xc, b, 0.0


def fuerzas_seccion(x: float, Pu, Mu, columnas, xs, plano, L: float, B1: float, B2: float) -> tuple[float, float]:
    """(V, M) en x, con la carga de cada columna repartida en su ancho y su
    momento en su eje. M positivo: tracción abajo."""
    a, b, _ = plano
    t, q0, m = x + L / 2, a - b * L / 2, (B2 - B1) / L
    k0, k1, k2 = B1 * q0, B1 * b + m * q0, m * b  # carga por metro: ancho por presión
    V, M = t * (k0 + t * (k1 / 2 + t * k2 / 3)), t ** 2 * (k0 / 2 + t * (k1 / 6 + t * k2 / 12))
    for P, mc, c, xc in zip(Pu, Mu, columnas, xs):
        izq = xc - c.c1 / 2
        u = min(max(x - izq, 0.0), c.c1)
        V -= P * u / c.c1
        M -= P * u / c.c1 * (x - izq - u / 2) - (mc if x > xc else 0.0)
    return V, M


def disenar_combinada(cargas: tuple[Cargas, Cargas], columnas: tuple[Columna, Columna], separacion: float,
                      q_adm: Optional[float] = None, a1: Optional[float] = None, materiales: Materiales = Materiales(),
                      opciones: Opciones = Opciones(), trapezoidal: bool = False, perfil: Optional[PerfilSuelo] = None,
                      FS: float = 3.0) -> ResultadoCombinada:
    """Diseña una zapata combinada.

    separacion: entre ejes de columnas [m].
    q_adm o perfil: la presión admisible, o el perfil de suelo para calcularla con
        el factor de seguridad FS, y los asentamientos.
    a1: del borde al eje de la columna 1 [m]; por defecto c1/2, la columna 1 medianera.
    trapezoidal: permite que B1 sea mayor que B2 si la rectangular centrada en la
        resultante no cubre la columna 2.
    cargas: la axial y Mx (positivo hacia la columna 2); My debe ser cero.
    opciones: se usan Df, gamma_prom, recubrimiento, h_inicial, barra_supuesta y asentamiento_max.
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
    for c in cargas:
        c.exigir_sin_sismo()
    capacidad = presion_efectiva(q_adm, perfil, FS, op)
    (P1, M1, _), (P2, M2, _) = (c.servicio() for c in cargas)
    if P1 <= 0 or P2 <= 0:
        raise ValueError("Las dos columnas deben tener carga de compresión")
    P = P1 + P2
    resultante = a1 + (P2 * separacion + M1 + M2) / P  # desde el borde
    L = redondear_arriba(max(2 * resultante, a1 + separacion + k2.c1 / 2))
    xs = (a1 - L / 2, a1 + separacion - L / 2)
    # fracción de B1 + B2 en el borde de la columna 2, para que el centroide quede en la resultante
    f2 = 3 * resultante / L - 1 if trapezoidal and resultante < L / 2 - 0.025 else 0.5
    if f2 == 0.5 and abs(resultante - L / 2) > L / 6:
        raise ValueError("La resultante sale del tercio medio porque la columna 1 tiene mucha más carga que la 2: aumente a1")
    medio = minimo = redondear_arriba(max(k1.c2, k2.c2) + 0.30)
    while True:
        B1, B2 = (max(redondear_arriba(2 * medio * f), minimo) for f in (1 - f2, f2))
        if max(B1, B2) > 10:
            raise ValueError("No se encontró una zapata combinada con ancho de hasta 10 m")
        a, b, _ = plano_trapecio(P, P * (resultante - L / 2), L, B1, B2)
        q_min, q_max = sorted((a - b * L / 2, a + b * L / 2))
        e = resultante - L / 3 * (B1 + 2 * B2) / (B1 + B2)
        if q_min >= -1e-9:
            q_ef, geo = capacidad((B1 + B2) / 2, L - 2 * abs(e))
            if q_max <= q_ef + 1e-9:
                break
        medio = round(medio + 0.05, 3)
    planta = {"P": P, "e": e, "q_ef": q_ef, "q_max": q_max, "q_min": q_min}

    def ancho(x):
        return B1 + (B2 - B1) * (min(max(x, -L / 2), L / 2) + L / 2) / L

    caras = [(x - c.c1 / 2, x + c.c1 / 2) for c, x in zip(columnas, xs)]
    xd = sorted({-L / 2 + L * i / 300 for i in range(301)} | {x for par in caras for x in par if abs(x) <= L / 2})
    combos, diagramas, momentos = [], {}, {}  # momentos: x fuera de las columnas -> (máximo, mínimo)
    for nombre, (Pu1, Mu1, _) in cargas[0].combinaciones_ultimas().items():
        Pu2, Mu2, _ = cargas[1].combinaciones_ultimas()[nombre]
        plano = plano_trapecio(Pu1 + Pu2, Pu1 * xs[0] + Pu2 * xs[1] + Mu1 + Mu2, L, B1, B2)
        if plano[0] < abs(plano[1]) * L / 2 - 1e-9:
            raise ValueError(f"Con la combinación {nombre} parte de la zapata se despega: aumente a1")
        args = ((Pu1, Pu2), (Mu1, Mu2), columnas, xs, plano, L, B1, B2)
        combos.append(args)
        Vd, Md = zip(*(fuerzas_seccion(x, *args) for x in xd))
        diagramas[nombre] = (xd, list(Vd), list(Md))
        for x, m in zip(xd, Md):
            if not any(a + 1e-9 < x < b - 1e-9 for a, b in caras):
                mayor, menor = momentos.get(x, (0.0, 0.0))
                momentos[x] = max(mayor, m), min(menor, m)
    Pu_max = [max(c[0][i] for c in combos) for i in (0, 1)]

    def flexion(signo, d, h):
        """Acero por metro de la sección más exigida; As es el de todo el borde ancho."""
        peor = None
        for x, par in momentos.items():
            f = concreto.acero_flexion(max(signo * m for m in par), ancho(x), d, h, mat.fc, mat.fy)
            if not f["cumple"]:
                return f
            f["As"] *= max(B1, B2) / ancho(x)
            if peor is None or (f["As"], f["Mu"]) > (peor["As"], peor["Mu"]):
                peor = f
        return peor

    db, h, rec = barras.BARRAS[op.barra_supuesta][0], op.h_inicial, op.recubrimiento
    while True:
        if h > H_MAX + 1e-9:
            raise ValueError(f"No se encontró una altura h <= {H_MAX} m que cumpla")
        d = concreto.peralte_efectivo(h, rec, db)
        criticas = [x for a, b in caras for x in (a - d, b + d)
                    if abs(x) < L / 2 and not any(m - d + 1e-9 < x < n + d - 1e-9 for m, n in caras)]
        v = {"Vu": 0.0, "phiVc": concreto.PHI_CORTANTE * concreto.resistencia_una_direccion(min(B1, B2), d, mat.fc, mat.lam),
             "relacion": 0.0}
        for x in criticas:
            Vu = max(abs(fuerzas_seccion(x, *args)[0]) for args in combos)
            phiVc = concreto.PHI_CORTANTE * concreto.resistencia_una_direccion(ancho(x), d, mat.fc, mat.lam)
            if Vu / phiVc > v["relacion"]:
                v = {"Vu": Vu, "phiVc": phiVc, "relacion": Vu / phiVc}
        v["cumple"] = v["relacion"] <= 1
        zonas = [sorted((ancho(a - d / 2), ancho(b + d / 2))) for a, b in caras]  # anchos extremos junto a cada columna
        pz = tuple(max((punzonamiento_excentrico(args[0][i], args[1][i], 0.0, xs[i], 0.0, columnas[i], d, L, zonas[i][0],
                                                 args[4], mat.fc, mat.lam) for args in combos),
                       key=lambda p: p["relacion"]) for i in (0, 1))
        inf, sup = flexion(1, d, h), flexion(-1, d, h)
        trans = []
        for (a, b), c, Pu, (_, Bt) in zip(caras, columnas, Pu_max, zonas):
            franja = min(b + d / 2, L / 2) - max(a - d / 2, -L / 2)
            Mt = Pu / Bt * ((Bt - c.c2) / 2) ** 2 / 2
            trans.append({**concreto.acero_flexion(Mt, franja, d, h, mat.fc, mat.fy), "franja": franja, "ancho": Bt})
        tb = tuple(seccion_columna.transferencia_base(Pu, c.c1, c.c2, 2 * (L / 2 - abs(x)), z[0], h, h - rec - 2 * db,
                                                      mat.fc, mat.fy, lam=mat.lam)
                   for Pu, c, x, z in zip(Pu_max, columnas, xs, zonas))
        if d >= 0.15 and all(c["cumple"] for c in (v, *pz, inf, sup, *trans, *tb)):  # d mínimo: C.15.7
            try:
                for f in (inf, sup):
                    f["barras"] = barras.seleccionar_barras(f["As"], max(B1, B2), h, rec)
                for t in trans:
                    t["barras"] = barras.seleccionar_barras(t["As"], t["franja"] + 2 * rec, h, rec)
                mayor = max(f["barras"]["db"] for f in (inf, sup, *trans))
                if mayor <= db + 1e-9:
                    break
                db = mayor
                continue
            except ValueError:
                pass  # las barras no caben: más altura
        h = round(h + 0.05, 3)

    largo = 2 * rec + (L - 2 * rec) * (B1 + B2) / 2 / max(B1, B2)  # medio, por las barras que se cortan
    peso = sum(f["barras"]["n"] * (lado - 2 * rec) * barras.PESO_LINEAL[f["barras"]["barra"]]
               for f, lado in [(inf, largo), (sup, largo), *((t, t["ancho"]) for t in trans)])
    avisos = ["Fuera de las franjas de las columnas ponga acero a lo ancho con la cuantía mínima (C.7.12.2.1); no está en "
              "las cantidades. El anclaje de las barras no se revisa: van corridas y con gancho en los extremos."]
    if B1 != B2:
        avisos.append("Las barras a lo largo se cuentan en el borde ancho y van con la misma separación en toda la zapata: "
                      "las de los lados se cortan en el borde inclinado, con gancho.")
    if abs(e) > 0.03:
        avisos.append("El centro de la zapata no coincide con la resultante: la presión queda trapezoidal.")
    asent = None
    if perfil is not None:
        asent, mas = _asentamientos(perfil, P, (B1 + B2) / 2, L, op)
        avisos += geo["avisos"] + mas
    return ResultadoCombinada(columnas, xs, B1, B2, L, h, d, planta, pz, v, inf, sup, trans, tb, diagramas,
                              despiece.cantidades([{"peso": peso}], (B1 + B2) / 2, L, h), avisos, geo, asent)
