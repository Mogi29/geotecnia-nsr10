"""Revisión del dado con un modelo puntal-tensor (NSR-10 C.15.5.3 y Apéndice C-A).

La carga baja de la columna a cada pilote por un puntal recto. El nodo de arriba
está a un cuarto del lado de la columna y el brazo es z = 0.9 d:
- Puntal de cada pilote: F = R / sen(theta), con theta >= 25° (C-A.2.5) y
  resistencia 0.85 (0.6 lambda) f'c en el extremo de abajo, como pide C.15.5.3
  (puntal en botella sin refuerzo, C-A.3.2.2 b). El nodo del pilote ancla
  tensores en dos direcciones, con beta_n = 0.60 (C-A.5.2.3).
- Tensores: en cada dirección, T = suma(R brazo) / z de los pilotes del lado
  más cargado, con As = T / (phi fy).
- Nodo de la columna, solo con compresión: 0.85 f'c c1 c2 (C-A.5.2.1).
phi = 0.75 (C.9.3.2.6).

Es la alternativa a C.11.11 y C.15.5.4, que usa disenar_dado. Unidades: m, kN.
"""

from __future__ import annotations

import math

from .dado import ResultadoDado, lado_equivalente

PHI_PUNTAL = 0.75


def revisar_puntal_tensor(r: ResultadoDado) -> dict:
    pil, mat, c1, c2 = r.grupo.pilote, r.materiales, r.columna.c1, r.columna.c2
    z, cp, fc, lam = 0.9 * r.d, lado_equivalente(pil), mat.fc, mat.lam
    wt = 2 * (r.h - r.d - r.empotramiento)  # el tensor va en el centro de su nodo
    f_puntal = PHI_PUNTAL * 850 * 0.6 * min(lam, 1.0) * fc
    puntales, T = [], {"x": 0.0, "y": 0.0}
    Pu = 0.0
    for nombre, R in r.reacciones.items():
        Pu = max(Pu, sum(R))
        lados = {("x", 1): 0.0, ("x", -1): 0.0, ("y", 1): 0.0, ("y", -1): 0.0}
        for i, (Ri, (x, y)) in enumerate(zip(R, r.grupo.posiciones)):
            if Ri <= 0:
                continue
            bx, by = max(abs(x) - c1 / 4, 0.0), max(abs(y) - c2 / 4, 0.0)
            theta = math.atan2(z, math.hypot(bx, by))
            lados["x", 1 if x > 0 else -1] += Ri * bx / z
            lados["y", 1 if y > 0 else -1] += Ri * by / z
            F = Ri / math.sin(theta)
            phiF = f_puntal * cp * (cp * math.sin(theta) + wt * math.cos(theta))
            puntales.append({"pilote": i + 1, "combinacion": nombre, "theta": math.degrees(theta), "F": F,
                             "phiFn": phiF, "relacion": F / phiF})
        for eje in T:
            T[eje] = max(T[eje], lados[eje, 1], lados[eje, -1])
    peor = max(puntales, key=lambda p: p["relacion"])
    theta_min = min(p["theta"] for p in puntales)
    nodo = PHI_PUNTAL * 850 * fc * c1 * c2
    As = {eje: t * 1000 / (PHI_PUNTAL * mat.fy) for eje, t in T.items()}
    prov = {"x": r.refuerzo_x["As_prov"], "y": r.refuerzo_y["As_prov"]}
    chequeos = [
        {"chequeo": "Ángulo menor de los puntales (C-A.2.5)", "valor": theta_min, "limite": 25.0, "unidad": "°",
         "cumple": theta_min >= 25},
        {"chequeo": f"Puntal del pilote {peor['pilote']} (C-A.3)", "valor": peor["F"], "limite": peor["phiFn"],
         "unidad": "kN", "cumple": peor["F"] <= peor["phiFn"]},
        {"chequeo": "Nodo de la columna (C-A.5)", "valor": Pu, "limite": nodo, "unidad": "kN", "cumple": Pu <= nodo},
    ] + [{"chequeo": f"Acero del tensor paralelo a {e} (C-A.4)", "valor": As[e], "limite": prov[e], "unidad": "mm2",
          "cumple": As[e] <= prov[e]} for e in ("x", "y")]
    return {"z": z, "T": T, "As": As, "chequeos": chequeos, "cumple": all(c["cumple"] for c in chequeos)}


def resumen_puntal_tensor(p: dict) -> str:
    return "\n".join([f"DADO CON PUNTAL-TENSOR (Apéndice C-A), z = 0.9 d = {p['z']:.3f} m, "
                      f"Tx = {p['T']['x']:.1f} kN, Ty = {p['T']['y']:.1f} kN"]
                     + [f"{c['chequeo']}: {c['valor']:.1f} {'>=' if c['unidad'] == '°' else '<='} {c['limite']:.1f} "
                        f"{c['unidad']} -> {'cumple' if c['cumple'] else 'NO CUMPLE'}" for c in p["chequeos"]])
