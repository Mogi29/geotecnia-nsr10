"""Zapatas medianeras y esquineras (NSR-10 C.11.11, C.15 y H.4).

La columna de una medianera queda en el borde izquierdo (x = -B/2) y la de una
esquinera, en la esquina de abajo a la izquierda. La excentricidad
e = (B - c1)/2 se resuelve de dos formas:

- Con viga de contrapeso hasta una columna interior a una distancia s entre
  ejes: la viga toma el momento y la presión queda uniforme. Por equilibrio, la
  columna interior se descarga dP = (P e - Mx)/(s - e) y la zapata recibe
  R = P + dP. La viga se diseña con Mu = Pu e - Mux y Vu = dPu. La zapata se
  diseña con toda la reacción R, sin la ayuda de la viga (conservador).
- Sin viga: la zapata recibe el momento P e. Como la resultante queda bajo la
  columna, el contacto es de solo 1.5 c1: sirve con cargas pequeñas.

Punzonamiento con la columna cerca de un borde: de la sección de cuatro lados y
las que se prolongan hasta el borde (3 o 2 lados) se toma la de menor perímetro
(C.11.11.1.2). El momento que pasa por excentricidad del cortante (C.11.11.7) sale del
equilibrio del bloque que encierra la sección:

    vu = Vu/(b0 d) + gamma_v M c/J <= phi Vc/(b0 d)

Con un perfil de suelo, la capacidad portante se calcula con el área efectiva
(B - 2 ex) x (L - 2 ey) y se compara con la presión máxima.

Ejes: B en x (del borde hacia adentro), L en y, origen en el centro de la base.
Unidades: m, kN, kN·m; f'c y fy en MPa; acero en mm2.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from ..estructural import barras, columna as seccion_columna, concreto, despiece
from .dimensionamiento import plano_presiones, presiones_suelo
from ..suelo import PerfilSuelo
from .diseno import Cargas, Columna, Materiales, Opciones, _asentamientos, _integrar, presion_efectiva, texto_geotecnia

POSICIONES = {"medianera": "Medianera", "esquinera": "Esquinera"}
H_MAX = 2.5  # altura máxima que se prueba [m]
A_ESTRIBO = 71.0  # rama de estribo #3 [mm2]
DB_ESTRIBO = 0.0095


def redondear_arriba(x: float) -> float:
    """Múltiplo de 5 cm."""
    return round(math.ceil(x / 0.05 - 1e-6) * 0.05, 3)


def _bloque(plano, x1, x2, y1, y2, xg=0.0, yg=0.0) -> tuple[float, float, float]:
    """Fuerza y momentos respecto a (xg, yg) de la presión en un rectángulo."""
    a, b, c = plano
    if x2 <= x1 or y2 <= y1:
        return 0.0, 0.0, 0.0
    if min(a + b * x + c * y for x in (x1, x2) for y in (y1, y2)) >= 0:
        w, l = x2 - x1, y2 - y1
        xm, ym = (x1 + x2) / 2, (y1 + y2) / 2
        N = (a + b * xm + c * ym) * w * l
        return N, N * (xm - xg) + b * l * w ** 3 / 12, N * (ym - yg) + c * w * l ** 3 / 12
    return (_integrar(plano, x1, x2, y1, y2), _integrar(plano, x1, x2, y1, y2, lambda x, y: x - xg),
            _integrar(plano, x1, x2, y1, y2, lambda x, y: y - yg))


def propiedades_seccion(lados: list[tuple], d: float) -> dict:
    """b0, centroide y J de una sección crítica hecha de lados (x1, y1, x2, y2)
    paralelos a los ejes. Jx es la del momento que actúa en la dirección x."""
    largos = [math.hypot(x2 - x1, y2 - y1) for x1, y1, x2, y2 in lados]
    b0 = sum(largos)
    xg = sum(l * (x1 + x2) / 2 for l, (x1, _, x2, _) in zip(largos, lados)) / b0
    yg = sum(l * (y1 + y2) / 2 for l, (_, y1, _, y2) in zip(largos, lados)) / b0
    Jx = Jy = 0.0
    for l, (x1, y1, x2, y2) in zip(largos, lados):
        propio = d * l ** 3 / 12 + l * d ** 3 / 12
        en_x = abs(y1 - y2) < 1e-12
        Jx += l * d * ((x1 + x2) / 2 - xg) ** 2 + (propio if en_x else 0.0)
        Jy += l * d * ((y1 + y2) / 2 - yg) ** 2 + (0.0 if en_x else propio)
    return {"b0": b0, "xg": xg, "yg": yg, "Jx": Jx, "Jy": Jy}


def punzonamiento_excentrico(Pu: float, Mux: float, Muy: float, x0: float, y0: float, columna: Columna, d: float,
                             B: float, L: float, plano, fc: float, lam: float = 1.0, ejes_viga: tuple = ()) -> dict:
    """Punzonamiento de una columna con centro en (x0, y0).

    ejes_viga: direcciones ("x", "y") en las que una viga toma el momento, que
    entonces no pasa por la sección crítica.
    Devuelve lados = 0 si toda sección a d/2 sale de la base por lados opuestos."""
    X = (x0 - columna.c1 / 2 - d / 2, x0 + columna.c1 / 2 + d / 2)
    Y = (y0 - columna.c2 / 2 - d / 2, y0 + columna.c2 / 2 + d / 2)
    beta = max(columna.c1, columna.c2) / min(columna.c1, columna.c2)
    menor = {"Vu": 0.0, "b0": math.inf, "lados": 0, "Mx": 0.0, "My": 0.0, "vu": 0.0, "phi_vn": 0.0, "relacion": 0.0,
            "cumple": True, "x": X, "y": Y}
    for ix in (None, 0, 1):  # lado que se prolonga hasta el borde, en x y en y
        for iy in (None, 0, 1):
            x = [-B / 2 if ix == 0 else X[0], B / 2 if ix == 1 else X[1]]
            y = [-L / 2 if iy == 0 else Y[0], L / 2 if iy == 1 else Y[1]]
            if x[0] < -B / 2 - 1e-9 or x[1] > B / 2 + 1e-9 or y[0] < -L / 2 - 1e-9 or y[1] > L / 2 + 1e-9:
                continue  # un lado quedaría por fuera de la base
            lados = [(x[i], y[0], x[i], y[1]) for i in (0, 1) if i != ix]
            lados += [(x[0], y[i], x[1], y[i]) for i in (0, 1) if i != iy]
            p = propiedades_seccion(lados, d)
            if p["b0"] >= menor["b0"]:
                continue
            N, Nx, Ny = _bloque(plano, *x, *y, p["xg"], p["yg"])
            Vu = max(Pu - N, 0.0)
            Mx = 0.0 if "x" in ejes_viga else abs(Pu * (x0 - p["xg"]) + Mux - Nx)
            My = 0.0 if "y" in ejes_viga else abs(Pu * (y0 - p["yg"]) + Muy - Ny)
            b1, b2 = x[1] - x[0], y[1] - y[0]
            vu = (Vu / (p["b0"] * d)
                  + (1 - 1 / (1 + 2 / 3 * math.sqrt(b1 / b2))) * Mx * max(x[1] - p["xg"], p["xg"] - x[0]) / p["Jx"]
                  + (1 - 1 / (1 + 2 / 3 * math.sqrt(b2 / b1))) * My * max(y[1] - p["yg"], p["yg"] - y[0]) / p["Jy"])
            Vc = concreto.resistencia_dos_direcciones(p["b0"], d, fc, beta, {4: 40, 3: 30, 2: 20}[len(lados)], lam)
            phi_vn = concreto.PHI_CORTANTE * Vc / (p["b0"] * d)
            menor = {"Vu": Vu, "b0": p["b0"], "lados": len(lados), "Mx": Mx, "My": My, "vu": vu, "phi_vn": phi_vn,
                     "relacion": vu / phi_vn, "cumple": vu <= phi_vn, "x": tuple(x), "y": tuple(y)}
    return menor


def texto_punzonamiento(z: dict) -> str:
    if not z["lados"]:
        return "no aplica, la sección crítica sale de la zapata por dos lados opuestos: rige el cortante en una dirección"
    return (f"sección de {z['lados']} lados (b0 = {z['b0']:.2f} m): Vu = {z['Vu']:.1f} kN, Mx = {z['Mx']:.1f} kN·m, "
            f"My = {z['My']:.1f} kN·m; vu = {z['vu']:.0f} <= {z['phi_vn']:.0f} kPa")


def viga_contrapeso(Mu: float, Vu: float, b: float, h: float, mat: Materiales, recubrimiento: float = 0.05) -> dict:
    """Refuerzo superior en una capa y estribos #3 de dos ramas.

    Mínimo de flexión de C.10.5.1; estribos con los límites de C.11.4.5 y C.11.4.6.3."""
    d = h - recubrimiento - DB_ESTRIBO - 0.0127
    if b <= 0 or d <= 0:
        raise ValueError("La sección de la viga de contrapeso es muy pequeña")
    phi, raiz = concreto.PHI_CORTANTE, math.sqrt(mat.fc)
    f = concreto.acero_flexion(Mu, b, d, h, mat.fc, mat.fy)
    Vc = concreto.resistencia_una_direccion(b, d, mat.fc, mat.lam)
    Vs = max(Vu / phi - Vc, 0.0)
    r = {"b": b, "h": h, "d": d, "Mu": Mu, "Vu": Vu, "As": None, "barras": None, "phiVc": phi * Vc,
         "phiVn_max": phi * (Vc + 660 * raiz * b * d)}
    if f["cumple"]:
        r["As"] = max(f["As_req"], max(0.25 * raiz, 1.4) / mat.fy * b * d * 1e6)
        for barra, (db, Ab) in barras.BARRAS.items():
            n = max(2, math.ceil(r["As"] / Ab - 1e-9))
            if (b - 2 * recubrimiento - 2 * DB_ESTRIBO - n * db) / (n - 1) >= max(0.025, db):  # C.7.6.1
                r["barras"] = {"barra": barra, "n": n, "As_prov": n * Ab}
                break
    s = min(d / 4, 0.30) if Vs > 330 * raiz * b * d else min(d / 2, 0.60)
    s = min(s, 2 * A_ESTRIBO * mat.fy / (max(0.062 * raiz, 0.35) * b * 1e6))
    if Vs > 0:
        s = min(s, 2 * A_ESTRIBO * mat.fy * d / (Vs * 1000))
    r["s"] = math.floor(s / 0.025 + 1e-9) * 0.025
    r["cumple"] = r["barras"] is not None and Vu <= r["phiVn_max"] and r["s"] >= 0.05
    return r


@dataclass
class ResultadoMedianera:
    posicion: str
    columna: Columna
    B: float
    L: float
    h: float
    d: float
    planta: dict
    punzonamiento: dict
    cortante_x: dict
    cortante_y: dict
    flexion_x: dict
    flexion_y: dict
    refuerzo_x: dict
    refuerzo_y: dict
    despiece: list
    cantidades: dict
    transferencia: dict
    vigas: dict = field(default_factory=dict)  # viga de contrapeso de cada dirección, "x" y "y"
    avisos: list = field(default_factory=list)
    geotecnia: Optional[dict] = None
    asentamientos: Optional[dict] = None

    @property
    def cumple(self) -> bool:
        return all(c["cumple"] for c in (self.punzonamiento, self.cortante_x, self.cortante_y, self.flexion_x,
                                         self.flexion_y, self.transferencia, *self.vigas.values(),
                                         *(f["anclaje"] for f in self.despiece))
                   ) and (self.asentamientos or {}).get("cumple") is not False

    def resumen(self) -> str:
        p = self.planta
        lineas = [
            f"ZAPATA {POSICIONES[self.posicion].upper()} - NSR-10",
            f"Dimensiones: B = {self.B:.2f} m, L = {self.L:.2f} m, h = {self.h:.2f} m (d = {self.d:.3f} m)",
            *texto_geotecnia(self.geotecnia, self.asentamientos),
            f"Servicio: P = {p['P']:.1f} kN, reacción R = {p['R']:.1f} kN; q_max = {p['q_max']:.1f} <= q_ef = "
            f"{p['q_ef']:.1f} kPa; contacto {100 * p['contacto']:.0f} %",
            f"Punzonamiento: {texto_punzonamiento(self.punzonamiento)}"]
        for e, v, f, r in (("x", self.cortante_x, self.flexion_x, self.refuerzo_x),
                           ("y", self.cortante_y, self.flexion_y, self.refuerzo_y)):
            lineas.append(f"Dirección {e}: Vu = {v['Vu']:.1f} <= phiVc = {v['phiVc']:.1f} kN; Mu = {f['Mu']:.1f} kN·m, "
                          f"As = {f['As']:.0f} mm2 -> {r['n']} barras {r['barra']} cada {r['s'] * 100:.0f} cm")
        for e, v in self.vigas.items():
            b = v["barras"]
            lineas.append(f"Viga de contrapeso en {e}, {v['b']:.2f} x {v['h']:.2f} m: excentricidad {v['e']:.2f} m; la "
                          f"columna interior se descarga {v['descarga']:.1f} kN; Mu = {v['Mu']:.1f} kN·m, "
                          f"Vu = {v['Vu']:.1f} kN -> "
                          + (f"{b['n']} barras {b['barra']} arriba y estribos #3 cada {v['s'] * 100:.1f} cm" if b
                             else "la sección no alcanza") + f" -> {'cumple' if v['cumple'] else 'NO CUMPLE'}")
        lineas += [seccion_columna.texto_transferencia(self.transferencia), "",
                   despiece.tabla_despiece(self.despiece, self.cantidades), "",
                   "CUMPLE" if self.cumple else "NO CUMPLE"]
        return "\n".join(lineas + [f"Aviso: {a}" for a in self.avisos])


def _una_direccion(planos, eje, B, L, x0, c, d, h, mat) -> tuple[dict, dict]:
    """Cortante a d de la cara y flexión en la cara, del lado más exigido."""
    lado, ancho = (B, L) if eje == "x" else (L, B)
    Vu = Mu = 0.0
    for plano in planos:
        for signo in (1, -1):
            cara, borde = x0 + signo * c / 2, signo * lado / 2

            def volado(desde):
                if signo * (borde - desde) <= 0:
                    return 0.0, 0.0
                a, b = sorted((desde, borde))
                if eje == "x":
                    N, M, _ = _bloque(plano, a, b, -L / 2, L / 2, xg=cara)
                else:
                    N, _, M = _bloque(plano, -B / 2, B / 2, a, b, yg=cara)
                return N, abs(M)
            Vu, Mu = max(Vu, volado(cara + signo * d)[0]), max(Mu, volado(cara)[1])
    phiVc = concreto.PHI_CORTANTE * concreto.resistencia_una_direccion(ancho, d, mat.fc, mat.lam)
    return ({"Vu": Vu, "phiVc": phiVc, "relacion": Vu / phiVc, "cumple": Vu <= phiVc},
            concreto.acero_flexion(Mu, ancho, d, h, mat.fc, mat.fy))


def _fila(marca, r, As_req, lado, c, en_borde, rec, mat) -> dict:
    """Fila del despiece. Con la columna en el borde hay un solo voladizo, y las
    barras llevan gancho en el extremo de la columna. El gancho se reduce por
    recubrimiento y por el acero que sobra (C.12.5.3 a y d)."""
    f = despiece.fila_despiece(marca, r["n"], r["barra"], lado, 2 * c - lado if en_borde else c, rec, mat.fc, mat.fy,
                               mat.lam)
    ldh = max(0.7 * min(1.0, As_req / r["As_prov"]) * f["anclaje"]["ldh"], 8 * r["db"], 0.15)
    if f["anclaje"]["tipo"] == "insuficiente" and ldh <= f["anclaje"]["disponible"] + 1e-9:
        f["anclaje"].update(ldh=ldh, tipo="gancho 90°", cumple=True)
        f["gancho"], f["forma"] = 12 * r["db"], "gancho 90°"
        f["longitud"] += 2 * f["gancho"]
        f["peso"] = f["cantidad"] * f["longitud"] * barras.PESO_LINEAL[r["barra"]]
    if en_borde:
        if f["anclaje"]["tipo"] == "recta":
            f["gancho"], f["forma"] = 12 * r["db"], "un gancho 90°"
            f["longitud"] += f["gancho"]
            f["peso"] = f["cantidad"] * f["longitud"] * barras.PESO_LINEAL[r["barra"]]
        if ldh > c - rec + 1e-9:
            f["anclaje"].update(tipo="insuficiente", cumple=False)
            f["forma"] = "insuficiente"
    return f


def disenar_medianera(cargas: Cargas, columna: Columna, q_adm: Optional[float] = None, posicion: str = "medianera",
                      separacion: Optional[tuple[float, float]] = (5.0, 5.0),
                      seccion_viga: tuple[float, float] = (0.40, 0.60),
                      materiales: Materiales = Materiales(), opciones: Opciones = Opciones(),
                      perfil: Optional[PerfilSuelo] = None, FS: float = 3.0) -> ResultadoMedianera:
    """Diseña una zapata con la columna en el borde o en la esquina del predio.

    q_adm o perfil: la presión admisible, o el perfil de suelo para calcularla con
        el factor de seguridad FS, y los asentamientos.
    separacion: distancia entre ejes a la columna interior en x y en y [m], para
        las vigas de contrapeso (la de y solo se usa en la esquinera). None: sin vigas.
    seccion_viga: (b, h) de las vigas [m].
    opciones: se usan Df, gamma_prom, recubrimiento, relacion_LB, h_inicial,
        barra_supuesta, asentamiento_max y contacto_min (por defecto 1 con viga y 0.5 sin viga).
    """
    if posicion not in POSICIONES:
        raise ValueError(f"Posición desconocida: {posicion}. Use {', '.join(POSICIONES)}.")
    op, mat, c1, c2 = opciones, materiales, columna.c1, columna.c2
    ejes = ("x", "y") if posicion == "esquinera" else ("x",)
    ejes_viga = ejes if separacion else ()
    capacidad = presion_efectiva(q_adm, perfil, FS, op)
    cargas.exigir_sin_sismo()
    P, Mx, My = cargas.servicio()
    if P <= 0:
        raise ValueError("La carga axial de servicio debe ser positiva")

    def base(P, Mx, My, B, L):
        """Reacción y momentos en el centro de la base, y descargas de las vigas."""
        M, descarga = {"x": Mx, "y": My}, {}
        for k, e, s in zip("xy", ((B - c1) / 2, (L - c2) / 2), separacion or (0.0, 0.0)):
            if k in ejes:
                M[k] -= P * e
                if separacion:
                    if s <= 2 * e + (c1, c2)["xy".index(k)]:
                        raise ValueError("La zapata llega hasta la columna interior: use una zapata combinada")
                    descarga[k], M[k] = -M[k] / (s - e), 0.0
        return P + sum(descarga.values()), M["x"], M["y"], descarga

    contacto_min = op.contacto_min or (1.0 if separacion else 0.5)
    sin_solucion = ("No se encontró una zapata con lados de hasta 10 m" if separacion else
                    "Sin viga de contrapeso solo queda en contacto la franja bajo la columna y la presión no cumple: use "
                    "una viga de contrapeso, una zapata más larga a lo largo del borde (L/B mayor) o una combinada")
    B = redondear_arriba(c1 + 0.30)
    while True:
        L = redondear_arriba(max(B * op.relacion_LB, c2 + 0.30))
        if max(B, L) > 10:
            raise ValueError(sin_solucion)
        R, mx, my, descarga = base(P, Mx, My, B, L)
        try:
            q_max, q_min, contacto = presiones_suelo(R, mx, my, B, L)
        except ValueError:  # la resultante cae fuera de la base
            q_max, q_min, contacto = math.inf, 0.0, 1.0
        q_ef, geo = (0.0, None) if q_max == math.inf else capacidad(B - 2 * abs(mx) / R, L - 2 * abs(my) / R)
        if contacto >= contacto_min - 1e-9:
            if q_max <= q_ef + 1e-9:
                break
        elif not separacion:  # al crecer B la excentricidad también crece
            raise ValueError(sin_solucion)
        B = round(B + 0.05, 3)
    planta = {"P": P, "R": R, "q_ef": q_ef, "q_max": q_max, "q_min": q_min, "contacto": contacto}

    ultimas = []
    for Pu, Mux, Muy in cargas.combinaciones_ultimas().values():
        Ru, mux, muy, dPu = base(Pu, Mux, Muy, B, L)
        ultimas.append((Ru, Mux, Muy, plano_presiones(Ru, mux, muy, B, L), dPu))
    planos = [u[3] for u in ultimas]
    Pu_max = max(c[0] for c in cargas.combinaciones_ultimas().values())
    e = {"x": (B - c1) / 2, "y": (L - c2) / 2}
    x0, y0 = -e["x"], -e["y"] if "y" in ejes else 0.0
    db, h, rec = barras.BARRAS[op.barra_supuesta][0], op.h_inicial, op.recubrimiento
    while True:
        if h > H_MAX + 1e-9:
            raise ValueError(f"No se encontró una altura h <= {H_MAX} m que cumpla")
        d = concreto.peralte_efectivo(h, rec, db)
        pz = max((punzonamiento_excentrico(Ru, Mux, Muy, x0, y0, columna, d, B, L, plano, mat.fc, mat.lam, ejes_viga)
                  for Ru, Mux, Muy, plano, _ in ultimas), key=lambda p: p["relacion"])
        vx, fx = _una_direccion(planos, "x", B, L, x0, c1, d, h, mat)
        vy, fy = _una_direccion(planos, "y", B, L, y0, c2, d, h, mat)
        # con la columna en el borde no hay ancho de apoyo alrededor: A2 = A1 (C.10.14.1)
        tb = seccion_columna.transferencia_base(Pu_max, c1, c2, c1, c2, h, h - rec - 2 * db, mat.fc, mat.fy, lam=mat.lam)
        if d >= 0.15 and all(c["cumple"] for c in (pz, vx, vy, fx, fy, tb)):  # d mínimo: C.15.7
            rx = barras.seleccionar_barras(fx["As"], L, h, rec)
            ry = barras.seleccionar_barras(fy["As"], B, h, rec)
            mayor = max(rx["db"], ry["db"])
            if mayor <= db + 1e-9:
                break
            db = mayor
        else:
            h = round(h + 0.05, 3)

    filas = [_fila("X", rx, fx["As_req"], B, c1, True, rec, mat), _fila("Y", ry, fy["As_req"], L, c2, "y" in ejes, rec, mat)]
    vigas = {}
    for k in ejes_viga:
        s = separacion["xy".index(k)]
        Vu = max(abs(u[4][k]) for u in ultimas)
        vigas[k] = {"e": e[k], "descarga": descarga[k], **viga_contrapeso(Vu * (s - e[k]), Vu, *seccion_viga, mat)}
    if separacion:
        avisos = ["Diseñe la zapata de la columna interior sin descontar lo que la viga la descarga."]
        if min(descarga.values()) < 0:
            avisos.append("El momento de la columna supera el de la excentricidad: la viga trabaja al revés, con el acero "
                          "principal abajo, y la columna interior se carga más.")
        if not all(v["cumple"] for v in vigas.values()):
            avisos.append("La viga de contrapeso no alcanza: aumente su sección.")
    else:
        avisos = ["Sin viga de contrapeso, la columna debe resistir el momento P e que le pasa la zapata."]
    asent = None
    if perfil is not None:
        asent, mas = _asentamientos(perfil, R, B * contacto, L, op)
        avisos += geo["avisos"] + mas
    return ResultadoMedianera(posicion, columna, B, L, h, d, planta, pz, vx, vy, fx, fy, rx, ry, filas,
                              despiece.cantidades(filas, B, L, h), tb, vigas, avisos, geo, asent)
