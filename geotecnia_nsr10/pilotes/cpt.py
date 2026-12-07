"""Capacidad de un pilote con el CPT, método LCPC (Bustamante y Gianeselli,
1982):

    Qp = kc qca Ap      Qs = suma(p dz min(qc/alfa, f_lim))
qca es el promedio de qc entre 1.5 D arriba y 1.5 D debajo de la punta; se
descartan los valores mayores que 1.3 veces ese promedio, y arriba de la punta
también los menores que 0.7 veces, y se promedia otra vez. kc, alfa y f_lim
dependen del suelo, de qc y de si el pilote es preexcavado, hincado de concreto
o hincado de acero. El suelo se toma de Ic (arcilla con Ic > 2.6).

Tablas de kc y alfa: Robertson y Cabal, "Guide to Cone Penetration Testing".
El método usa factores de seguridad de 3 en la punta y 2 en el fuste.
Unidades: m, kN, kPa.
"""

from __future__ import annotations

from ..ensayos.cpt import IC_FINOS, SondeoCPT
from .geometria import Pilote

FS_PUNTA_LCPC, FS_FUSTE_LCPC = 3.0, 2.0

# (qc máximo [kPa], kc preexcavado, kc hincado, alfa, alfa de acero hincado, f límite [kPa]); alfa es
# el de las categorías IA (preexcavado liso) e IIA (prefabricado hincado), y IIB (acero hincado)
_ARCILLA = [(1000, 0.40, 0.50, 30, 30, 15), (5000, 0.35, 0.45, 40, 80, 35),
            (float("inf"), 0.45, 0.55, 60, 120, 35)]
_ARENA = [(5000, 0.40, 0.50, 60, 120, 35), (12000, 0.40, 0.50, 100, 200, 80),
          (float("inf"), 0.30, 0.40, 150, 200, 120)]


def coeficientes_lcpc(qc: float, Ic: float, tipo: str, material: str = "concreto") -> tuple[float, float, float]:
    """(kc, alfa, f límite) para una lectura."""
    for tope, kc_pre, kc_hin, alfa, alfa_acero, lim in (_ARCILLA if Ic > IC_FINOS else _ARENA):
        if qc <= tope:
            if tipo == "preexcavado":
                return kc_pre, alfa, lim
            return kc_hin, (alfa_acero if material == "acero" else alfa), lim
    raise AssertionError  # pragma: no cover


def capacidad_lcpc(sondeo: SondeoCPT, pilote: Pilote) -> dict:
    """qp [kPa], Qp y Qs [kN], Q_adm con los factores del método y los tramos."""
    filas, zp, D = sondeo.tabla(), pilote.z_punta, pilote.D
    if filas[-1]["z"] < zp:
        raise ValueError(f"El CPT llega a {filas[-1]['z']:g} m y la punta está a {zp:g} m")
    cerca = [f for f in filas if abs(f["z"] - zp) <= 1.5 * D + 1e-9]
    if not cerca:
        raise ValueError("El CPT no tiene lecturas a menos de 1.5 D de la punta")
    m = sum(f["qc"] for f in cerca) / len(cerca)
    validas = [f["qc"] for f in cerca if f["qc"] <= 1.3 * m and (f["qc"] >= 0.7 * m or f["z"] > zp)] or [m]
    qca = sum(validas) / len(validas)
    Ic = sum(f["Ic"] for f in cerca) / len(cerca)
    kc = coeficientes_lcpc(qca, Ic, pilote.tipo)[0]
    tramos = []
    for i, f in enumerate(filas):
        a = (filas[i - 1]["z"] + f["z"]) / 2 if i else 0.0
        b = (f["z"] + filas[i + 1]["z"]) / 2 if i < len(filas) - 1 else zp
        a, b = max(a, pilote.z_cabeza), min(b, zp)
        if b > a:
            _, alfa, lim = coeficientes_lcpc(f["qc"], f["Ic"], pilote.tipo, pilote.material)
            fs = min(f["qc"] / alfa, lim)
            tramos.append({"z_sup": a, "z_inf": b, "qc": f["qc"], "alfa": alfa, "f": fs,
                           "Q": pilote.p * fs * (b - a)})
    Qp, Qs = kc * qca * pilote.Ap, sum(t["Q"] for t in tramos)
    return {"qca": qca, "kc": kc, "qp": kc * qca, "Qp": Qp, "Qs": Qs, "tramos": tramos,
            "Q_adm": Qp / FS_PUNTA_LCPC + Qs / FS_FUSTE_LCPC}
