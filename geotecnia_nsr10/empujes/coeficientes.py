"""Coeficientes de presión lateral de tierras.

- Reposo (Jaky, 1944):  K0 = 1 - sen(phi), y para suelos sobreconsolidados
  K0 = (1 - sen phi) * OCR^sen(phi)  (Mayne y Kulhawy, 1982).
- Rankine, relleno horizontal:  Ka = tan²(45 - phi/2),  Kp = tan²(45 + phi/2).
- Rankine, relleno inclinado un ángulo alpha (paramento vertical):
      Ka = cos a * (cos a - sqrt(cos² a - cos² phi)) / (cos a + sqrt(cos² a - cos² phi))
- Coulomb (fricción del muro delta, paramento inclinado theta respecto a la
  vertical, relleno inclinado alpha):
      Ka = cos²(phi - theta) / { cos² theta cos(delta + theta)
           [1 + sqrt( sen(phi + delta) sen(phi - alpha) / (cos(delta + theta) cos(theta - alpha)) )]² }
- Mononobe-Okabe (sismo, coeficientes kh y kv, psi = atan(kh / (1 - kv))):
      KAE = cos²(phi - theta - psi) / { cos psi cos² theta cos(delta + theta + psi)
            [1 + sqrt( sen(phi + delta) sen(phi - alpha - psi) / (cos(delta + theta + psi) cos(theta - alpha)) )]² }
  con el empuje total PAE = 1/2 gamma H² (1 - kv) KAE.
- Caquot y Kérisel (pasivo con superficie de falla curva, paramento vertical y terreno
  horizontal): Kp = Kp(delta = phi) * psi(phi, delta/phi), de sus tablas.

Referencia: Das, "Principios de ingeniería de cimentaciones", capítulos
de presión lateral de tierras. Ángulos en grados.
"""

from __future__ import annotations

import math


def _r(grados: float) -> float:
    return math.radians(grados)


def k_reposo(phi: float, ocr: float = 1.0) -> float:
    s = math.sin(_r(phi))
    return (1 - s) * ocr ** s


def ka_rankine(phi: float, alpha: float = 0.0) -> float:
    """Coeficiente activo de Rankine; alpha es la inclinación del relleno."""
    if alpha == 0:
        return math.tan(_r(45 - phi / 2)) ** 2
    if alpha >= phi:
        raise ValueError("La inclinación del relleno debe ser menor que phi")
    ca, cf = math.cos(_r(alpha)), math.cos(_r(phi))
    raiz = math.sqrt(ca * ca - cf * cf)
    return ca * (ca - raiz) / (ca + raiz)


def kp_rankine(phi: float, alpha: float = 0.0) -> float:
    """Coeficiente pasivo de Rankine."""
    if alpha == 0:
        return math.tan(_r(45 + phi / 2)) ** 2
    if alpha >= phi:
        raise ValueError("La inclinación del relleno debe ser menor que phi")
    ca, cf = math.cos(_r(alpha)), math.cos(_r(phi))
    raiz = math.sqrt(ca * ca - cf * cf)
    return ca * (ca + raiz) / (ca - raiz)


def ka_coulomb(phi: float, delta: float = 0.0, theta: float = 0.0, alpha: float = 0.0) -> float:
    """Coeficiente activo de Coulomb."""
    return kae_mononobe_okabe(phi, 0.0, 0.0, delta, theta, alpha)


def kae_mononobe_okabe(phi: float, kh: float, kv: float = 0.0, delta: float = 0.0,
                       theta: float = 0.0, alpha: float = 0.0) -> float:
    """Coeficiente activo sísmico de Mononobe-Okabe (con kh = kv = 0 es Coulomb)."""
    psi = math.atan(kh / (1 - kv))
    f, d, t, a = _r(phi), _r(delta), _r(theta), _r(alpha)
    arg = f - a - psi
    if arg < 0:
        raise ValueError("phi - alpha - psi < 0: la cuña no es estable con este sismo")
    num = math.cos(f - t - psi) ** 2
    raiz = math.sqrt(math.sin(f + d) * math.sin(arg) / (math.cos(d + t + psi) * math.cos(t - a)))
    den = math.cos(psi) * math.cos(t) ** 2 * math.cos(d + t + psi) * (1 + raiz) ** 2
    return num / den


# Tablas de Caquot y Kérisel publicadas en la ayuda en línea de GEO5: phi: (Kp con delta = phi,
# psi con delta/phi = 0, 0.2, 0.4, 0.6, 0.8 y 1). La fila phi = 0 (Kp = 1) es exacta.
_CAQUOT_KERISEL = {
    0: (1.0, (1.0,) * 6),
    10: (1.64, (0.864, 0.898, 0.929, 0.962, 0.989, 1.0)),
    15: (2.19, (0.775, 0.830, 0.881, 0.934, 0.979, 1.0)),
    20: (3.01, (0.678, 0.752, 0.824, 0.901, 0.968, 1.0)),
    25: (4.29, (0.574, 0.666, 0.759, 0.860, 0.954, 1.0)),
    30: (6.42, (0.467, 0.574, 0.686, 0.811, 0.937, 1.0)),
    35: (10.2, (0.362, 0.475, 0.603, 0.752, 0.916, 1.0)),
    40: (17.5, (0.262, 0.375, 0.512, 0.682, 0.886, 1.0)),
    45: (33.5, (0.174, 0.276, 0.414, 0.600, 0.848, 1.0)),
}


def kp_caquot_kerisel(phi: float, delta: float = 0.0) -> float:
    """Coeficiente pasivo de Caquot y Kérisel, inclinado delta. Interpola psi lineal
    en delta/phi y Kp psi en escala logarítmica en phi."""
    if not 0 <= phi <= 45 or not 0 <= delta <= phi:
        raise ValueError("Las tablas de Caquot y Kérisel van de phi = 0 a 45 grados, con delta entre 0 y phi")
    r = delta / phi * 5 if phi else 0.0
    j = min(int(r), 4)

    def kp(f):
        k, psi = _CAQUOT_KERISEL[f]
        return k * (psi[j] + (psi[j + 1] - psi[j]) * (r - j))
    filas = list(_CAQUOT_KERISEL)
    f1, f2 = next((a, b) for a, b in zip(filas, filas[1:]) if phi <= b)
    return kp(f1) * (kp(f2) / kp(f1)) ** ((phi - f1) / (f2 - f1))


def empuje_mononobe_okabe(gamma: float, H: float, phi: float, kh: float, kv: float = 0.0,
                          delta: float = 0.0, theta: float = 0.0, alpha: float = 0.0) -> dict:
    """Empuje activo total con sismo PAE = 1/2 gamma H² (1 - kv) KAE [kN/m],
    su parte estática Pa (Coulomb) y el incremento sísmico dPAE."""
    KAE = kae_mononobe_okabe(phi, kh, kv, delta, theta, alpha)
    Ka = ka_coulomb(phi, delta, theta, alpha)
    PAE = 0.5 * gamma * H * H * (1 - kv) * KAE
    Pa = 0.5 * gamma * H * H * Ka
    return {"KAE": KAE, "Ka": Ka, "PAE": PAE, "Pa": Pa, "dPAE": PAE - Pa}
