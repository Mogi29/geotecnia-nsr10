"""Flexocompresión de secciones circulares y cuadradas, y transferencia de
fuerzas en la base de la columna (NSR-10 Título C).

Flexocompresión: compatibilidad de deformaciones con ecu = 0.003 y el bloque de
Whitney (C.10.2), phi de 0.65 a 0.90 según la deformación del acero extremo
(C.9.3.2.2) y phi Pn <= 0.75 phi Po (C.10.3.6.2, estribos).

Base de la columna (C.15.8): aplastamiento con phi = 0.65 en la columna,
0.85 f'c A1, y en la zapata, 0.85 f'c A1 raíz(A2/A1) <= 2 veces (C.10.14.1);
refuerzo a través de la interfaz de al menos 0.005 Ag (C.15.8.2.1) y para lo que
el aplastamiento no alcance (C.15.8.1.2), con su longitud de desarrollo a
compresión ldc dentro de la zapata (C.12.3).

Unidades: m, kN, kN·m; f'c y fy en MPa; acero en mm2.
"""

from __future__ import annotations

import math

from .barras import BARRAS
from .concreto import beta1

ES = 200_000.0  # [MPa], C.8.5.2
PHI_COMPRESION = 0.65
PHI_APLASTAMIENTO = 0.65  # C.9.3.2.4


def posiciones_barras(seccion: str, lado: float, n: int) -> list[float]:
    """Coordenada en la dirección de la flexión de n barras repartidas en un
    círculo de diámetro `lado` o en el perímetro de un cuadrado de ese lado."""
    if seccion == "circular":
        return [lado / 2 * math.cos(2 * math.pi * i / n) for i in range(n)]
    ys = []
    for i in range(n):
        t = 4 * i / n
        k, u = int(t), t - int(t)
        ys.append([lado / 2, lado / 2 - u * lado, -lado / 2, -lado / 2 + u * lado][k])
    return ys


def curva_interaccion(D: float, seccion: str, ys: list[float], Ab: float, fc: float, fy: float,
                      puntos: int = 200) -> list[tuple[float, float]]:
    """Puntos (phi Pn [kN], phi Mn [kN·m]) de tracción pura a compresión máxima."""
    Ast, Ag = len(ys) * Ab, (math.pi * D ** 2 / 4 if seccion == "circular" else D ** 2)
    tope = 0.75 * PHI_COMPRESION * (0.85 * fc * (Ag * 1e6 - Ast) + fy * Ast) / 1000
    y_min, curva = min(ys), [(-0.9 * fy * Ast / 1000, 0.0)]
    for i in range(1, puntos + 1):
        c = 0.02 * D * 150 ** (i / puntos)  # de 0.02 D a 3 D
        a = min(beta1(fc) * c, D)
        if seccion == "circular":
            t = math.acos(1 - 2 * a / D)
            Ac, Qc = D ** 2 / 4 * (t - math.sin(t) * math.cos(t)), D ** 3 / 12 * math.sin(t) ** 3
        else:
            Ac, Qc = a * D, a * D * (D - a) / 2
        P, M = 850 * fc * Ac, 850 * fc * Qc
        for y in ys:
            eps = 0.003 * (c - (D / 2 - y)) / c
            fs = max(-fy, min(fy, ES * eps)) - (0.85 * fc if D / 2 - y < a else 0.0)
            P, M = P + fs * Ab / 1000, M + fs * Ab / 1000 * y
        et = 0.003 * (D / 2 - y_min - c) / c
        phi = min(max(PHI_COMPRESION + 0.25 * (et - 0.002) / 0.003, PHI_COMPRESION), 0.90)
        curva.append((min(phi * P, tope), phi * M))
    return curva


def momento_resistente(curva: list[tuple[float, float]], Pu: float) -> float:
    """phi Mn para una carga axial Pu (compresión positiva); 0 si Pu se sale."""
    M = 0.0
    for (P1, M1), (P2, M2) in zip(curva, curva[1:]):
        if min(P1, P2) - 1e-9 <= Pu <= max(P1, P2) + 1e-9:
            t = (Pu - P1) / (P2 - P1) if abs(P2 - P1) > 1e-9 else 0.0
            M = max(M, M1 + t * (M2 - M1))
    return M


def longitud_desarrollo_compresion(db: float, fc: float, fy: float, lam: float = 1.0) -> float:
    """ldc [m] (C.12.3.1 y C.12.3.2)."""
    return max(0.24 * fy / (lam * math.sqrt(fc)) * db, 0.043 * fy * db, 0.20)


def transferencia_base(Pu: float, c1: float, c2: float, B: float, L: float, h: float, disponible: float,
                       fc: float, fy: float, fc_columna: float | None = None, lam: float = 1.0) -> dict:
    """C.15.8 para una columna c1 x c2 centrada en una base de B x L x h.

    disponible: altura libre para anclar las espigas en la base [m].
    fc_columna: por defecto, el f'c de la base.
    """
    fcc = fc if fc_columna is None else fc_columna
    A1 = c1 * c2
    m = min((B - c1) / 2, (L - c2) / 2, 2 * h)  # pendiente 1 vertical por 2 horizontal (C.2.2, A2)
    A2 = (c1 + 2 * m) * (c2 + 2 * m)
    factor = min(math.sqrt(A2 / A1), 2.0)
    col = PHI_APLASTAMIENTO * 850 * fcc * A1
    base = PHI_APLASTAMIENTO * 850 * fc * A1 * factor
    falta = max(Pu - min(col, base), 0.0)
    As = max(0.005 * A1 * 1e6, falta * 1000 / (PHI_COMPRESION * fy))
    r = {"Pu": Pu, "phiPn_columna": col, "phiPn_base": base, "factor": factor, "As": As, "disponible": disponible}
    for barra, (db, Ab) in BARRAS.items():
        n = 4 * math.ceil(As / Ab / 4 - 1e-9)
        ldc = longitud_desarrollo_compresion(db, fc, fy, lam)
        libre = 2 * (c1 + c2 - 0.2) / n - db  # barras en el perímetro, a unos 5 cm de las caras
        opcion = dict(barra=barra, n=n, As_prov=n * Ab, ldc=ldc, cumple=ldc <= disponible + 1e-9)
        if "barra" not in r:
            r.update(opcion)
        if libre >= max(1.5 * db, 0.040):
            r.update(opcion)
            break
    else:
        r["cumple"] = False
    return r


def texto_transferencia(t: dict) -> str:
    return (f"Base de la columna (C.15.8): Pu = {t['Pu']:.1f} kN; aplastamiento phiPn = {t['phiPn_columna']:.1f} kN en "
            f"la columna y {t['phiPn_base']:.1f} kN en la base; espigas {t['n']} barras {t['barra']} "
            f"(As = {t['As_prov']:.0f} >= {t['As']:.0f} mm2), ldc = {t['ldc']:.2f} m, disponible "
            f"{t['disponible']:.2f} m -> {'cumple' if t['cumple'] else 'NO CUMPLE'}")
