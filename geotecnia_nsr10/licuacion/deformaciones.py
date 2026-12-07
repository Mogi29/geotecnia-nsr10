"""Asentamiento y corrimiento lateral después de la licuación, con las
deformaciones de Idriss y Boulanger (2008) en función de la densidad relativa:

    Dr = raíz((N1)60cs / 46)                    con el SPT
    Dr = 0.478 Qtn,cs^0.264 - 1.063             con el CPT
    gamma_lim = 1.859 (1.1 - Dr)^3, entre 0 y 0.5
    F_alfa = 0.032 + 4.7 Dr - 6.0 Dr²           (Dr >= 0.39)
    gamma_max = 0                                                          FS >= 2
              = min(gamma_lim, 0.035 (2 - FS)(1 - F_alfa)/(FS - F_alfa))   F_alfa < FS < 2
              = gamma_lim                                                  FS <= F_alfa
    eps_v = 1.5 exp(-2.5 Dr) min(0.08, gamma_max)

Asentamiento = suma(eps_v dz). Índice de desplazamiento lateral
LDI = suma(gamma_max dz). Desplazamiento lateral (Zhang et al., 2004):
    terreno con pendiente suave S [%], de 0.2 a 3.5:   LD = (S + 0.2) LDI
    cara libre de altura H a una distancia L:          LD = 6 (L/H)^-0.8 LDI,  4 <= L/H <= 40

Cada ensayo representa el suelo hasta la mitad de la distancia a sus vecinos,
solo bajo el nivel freático. Los ensayos que no se evalúan (cohesivos, densos)
no se deforman. Es una estimación en terreno libre, con una incertidumbre usual
de la mitad al doble; no incluye el asentamiento por corte bajo una zapata.
"""

from __future__ import annotations

import math

from .spt import ResultadoLicuacion


def deformacion(Dr: float, FS: float) -> tuple[float, float]:
    """(gamma_max, eps_v) como fracción, con Dr como fracción."""
    g_lim = min(max(1.859 * (1.1 - Dr) ** 3, 0.0), 0.5)
    D = max(Dr, 0.39)  # F_alfa se ajustó para (N1)60cs >= 7
    F = 0.032 + 4.7 * D - 6.0 * D ** 2
    if FS >= 2:
        g = 0.0
    elif FS <= F:
        g = g_lim
    else:
        g = min(g_lim, 0.035 * (2 - FS) * (1 - F) / (FS - F))
    return g, 1.5 * math.exp(-2.5 * Dr) * min(0.08, g)


def deformaciones_licuacion(r: ResultadoLicuacion, nivel_freatico: float, pendiente: float | None = None,
                            cara_libre: tuple[float, float] | None = None) -> dict:
    """Asentamiento [m], LDI [m] y desplazamiento lateral [m] (None si no se da la
    pendiente [%] ni la cara libre (L, H) [m]; con las dos, el mayor)."""
    if pendiente is not None and not 0.2 <= pendiente <= 3.5:
        raise ValueError("La pendiente del terreno debe estar entre 0.2 y 3.5 % (Zhang et al., 2004)")
    if cara_libre is not None and (cara_libre[1] <= 0 or not 4 <= cara_libre[0] / cara_libre[1] <= 40):
        raise ValueError("La cara libre necesita H > 0 y L/H entre 4 y 40 (Zhang et al., 2004)")
    zs = [f["z"] for f in r.filas]
    filas, S, LDI = [], 0.0, 0.0
    for i, f in enumerate(r.filas):
        if f["FS"] is None:
            continue
        arriba = (zs[i - 1] + zs[i]) / 2 if i > 0 else nivel_freatico
        if i < len(zs) - 1:
            abajo = (zs[i] + zs[i + 1]) / 2
        else:  # el último ensayo representa lo mismo hacia abajo que hacia arriba
            abajo = zs[i] + (zs[i] - max(arriba, nivel_freatico))
        dz = abajo - max(arriba, nivel_freatico)
        if "N1_60cs" in f:
            Dr = math.sqrt(max(f["N1_60cs"], 0.0) / 46)
        else:
            Dr = 0.478 * f["Qtn_cs"] ** 0.264 - 1.063
        Dr = min(max(Dr, 0.0), 1.0)
        g, ev = deformacion(Dr, f["FS"])
        S, LDI = S + ev * dz, LDI + g * dz
        filas.append({"z": f["z"], "dz": dz, "FS": f["FS"], "Dr": Dr, "gamma_max": g, "eps_v": ev,
                      "asentamiento": ev * dz})
    LD = []
    if pendiente is not None:
        LD.append((pendiente + 0.2) * LDI)
    if cara_libre is not None:
        LD.append(6 * (cara_libre[0] / cara_libre[1]) ** -0.8 * LDI)
    return {"filas": filas, "asentamiento": S, "LDI": LDI, "LD": max(LD) if LD else None}


def resumen_deformaciones(d: dict) -> str:
    lineas = ["DEFORMACIONES DESPUÉS DE LA LICUACIÓN (Idriss y Boulanger, 2008; Zhang et al., 2004)",
              f"{'z [m]':>6} {'dz [m]':>7} {'FS':>6} {'Dr':>5} {'gamma_max':>10} {'eps_v':>7} {'S [mm]':>7}"]
    for f in d["filas"]:
        lineas.append(f"{f['z']:6.2f} {f['dz']:7.2f} {f['FS']:6.2f} {f['Dr']:5.2f} {f['gamma_max']:10.4f} "
                      f"{f['eps_v']:7.4f} {f['asentamiento'] * 1000:7.1f}")
    lineas.append(f"Asentamiento en terreno libre = {d['asentamiento'] * 1000:.0f} mm; LDI = {d['LDI']:.3f} m")
    if d["LD"] is not None:
        lineas.append(f"Desplazamiento lateral = {d['LD'] * 1000:.0f} mm")
    return "\n".join(lineas)
