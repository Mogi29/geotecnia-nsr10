"""Probabilidad de falla de un talud con simulación de Monte Carlo.

c y phi de cada estrato son variables lognormales (nunca negativas),
independientes entre sí y entre estratos, con la media del perfil y un
coeficiente de variación (desviación / media) dado. Para cada simulación se
calcula el FS con Bishop en el círculo crítico de los valores medios. Resultados:
- probabilidad de falla pf = fracción de simulaciones con FS < 1;
- índice de confiabilidad beta = (media - 1) / desviación del FS.

Buscar el círculo crítico en cada simulación daría una pf algo mayor. Cada
estrato varía como un bloque, sin variabilidad espacial dentro de él.

Referencia: Phoon (ed.), "Reliability-Based Design in Geotechnical Engineering".
"""

from __future__ import annotations

import math
import random
from dataclasses import replace

from .circular import Circulo, Talud, buscar_circulo_critico, fs_bishop


def _lognormal(azar: random.Random, media: float, cov: float) -> float:
    if media == 0 or cov == 0:
        return media
    s2 = math.log(1 + cov ** 2)
    return azar.lognormvariate(math.log(media) - s2 / 2, math.sqrt(s2))


def probabilidad_falla(talud: Talud, cov_c: float = 0.30, cov_phi: float = 0.10, n: int = 2000,
                       circulo: Circulo | None = None, semilla: int = 1) -> dict:
    """{"pf", "error_pf", "beta", "media", "desviacion", "FS" (lista), "circulo"}.
    error_pf es la desviación estándar del estimador: raíz(pf (1 - pf) / n)."""
    if not (0 <= cov_c <= 1 and 0 <= cov_phi <= 1) or cov_c + cov_phi == 0:
        raise ValueError("Los coeficientes de variación deben estar entre 0 y 1, y al menos uno ser mayor que cero")
    if n < 100:
        raise ValueError("Use al menos 100 simulaciones")
    c = circulo or buscar_circulo_critico(talud)["circulo"]
    azar = random.Random(semilla)
    valores = []
    for _ in range(n):
        estratos = [replace(e, c=_lognormal(azar, e.c, cov_c), phi=min(_lognormal(azar, e.phi, cov_phi), 49.9))
                    for e in talud.perfil.estratos]
        perfil = replace(talud.perfil, estratos=estratos)
        valores.append(fs_bishop(replace(talud, perfil=perfil), c))
    media = sum(valores) / n
    desviacion = math.sqrt(sum((v - media) ** 2 for v in valores) / (n - 1))
    pf = sum(v < 1 for v in valores) / n
    return {"pf": pf, "error_pf": math.sqrt(pf * (1 - pf) / n),
            "beta": (media - 1) / desviacion if desviacion > 0 else math.inf,
            "media": media, "desviacion": desviacion, "FS": valores, "circulo": c}
