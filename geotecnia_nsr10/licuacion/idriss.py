"""Factores de Idriss y Boulanger (2008) para la licuación con el SPT, segundo
método de evaluar_licuacion (metodo="idriss").

    rd  = exp[a(z) + b(z) Mw]                                  (z <= 34 m)
        a = -1.012 - 1.126 sen(z/11.73 + 5.133),  b = 0.106 + 0.118 sen(z/11.28 + 5.142)
    MSF = 6.9 exp(-Mw/4) - 0.058 <= 1.8
    CN  = (pa / sigma'v)^m <= 1.7,  m = 0.784 - 0.0768 raíz((N1)60cs)   (se itera)
    (N1)60cs = (N1)60 + exp[1.63 + 9.7/(FC + 0.01) - (15.7/(FC + 0.01))²]
    CRR7.5 = exp[N/14.1 + (N/126)² - (N/23.6)³ + (N/25.4)^4 - 2.8],  N = (N1)60cs
    Ksigma = 1 - C ln(sigma'v / pa) <= 1.1,  C = 1 / (18.9 - 2.55 raíz(N)) <= 0.3
Con (N1)60cs >= 37.5 la arena se considera demasiado densa para licuarse
(CRR7.5 pasa de 2).

Referencia: Idriss, I. M. y Boulanger, R. W. (2008), "Soil liquefaction during
earthquakes", EERI, MNO-12. Unidades: m, kPa, FC en %.
"""

from __future__ import annotations

import math

from ..ensayos.spt import PA

N_DENSO_IB = 37.5


def rd_ib(z: float, Mw: float) -> float:
    z = min(z, 34.0)
    a = -1.012 - 1.126 * math.sin(z / 11.73 + 5.133)
    b = 0.106 + 0.118 * math.sin(z / 11.28 + 5.142)
    return min(math.exp(a + b * Mw), 1.0)


def msf_ib(Mw: float) -> float:
    if not 5 <= Mw <= 9:
        raise ValueError("La magnitud Mw debe estar entre 5 y 9")
    return min(6.9 * math.exp(-Mw / 4) - 0.058, 1.8)


def delta_finos_ib(FC: float) -> float:
    if not 0 <= FC <= 100:
        raise ValueError("El contenido de finos FC debe estar entre 0 y 100 %")
    x = FC + 0.01
    return math.exp(1.63 + 9.7 / x - (15.7 / x) ** 2)


def n1_60cs_ib(N60: float, sigma_ef: float, FC: float) -> tuple[float, float]:
    """((N1)60, (N1)60cs), iterando el exponente de CN con (N1)60cs <= 46."""
    dN, N1cs = delta_finos_ib(FC), N60
    for _ in range(100):
        m = 0.784 - 0.0768 * math.sqrt(min(N1cs, 46.0))
        N1 = min((PA / sigma_ef) ** m, 1.7) * N60
        if abs(N1 + dN - N1cs) < 1e-6:
            break
        N1cs = N1 + dN
    return N1, N1 + dN


def crr_75_ib(N1_60cs: float) -> float | None:
    if N1_60cs >= N_DENSO_IB:
        return None
    N = N1_60cs
    return math.exp(N / 14.1 + (N / 126) ** 2 - (N / 23.6) ** 3 + (N / 25.4) ** 4 - 2.8)


def k_sigma_ib(sigma_ef: float, N1_60cs: float) -> float:
    C = min(1 / (18.9 - 2.55 * math.sqrt(min(N1_60cs, 37.0))), 0.3)
    return min(1 - C * math.log(sigma_ef / PA), 1.1)
