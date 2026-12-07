"""Viga de amarre entre zapatas o dados (NSR-10 A.3.6.4.2 y C.15.13).

Resiste, en tracción y en compresión, 0.25 Aa veces la mayor carga vertical de
los elementos que une, más la fuerza axial que le transmita la superestructura.
No incluye la flexión por asentamientos diferenciales ni la de las columnas.

Unidades: m, kN; f'c y fy en MPa; acero en mm2.
"""

from __future__ import annotations

from ..estructural.barras import BARRAS
from ..estructural.columna import PHI_COMPRESION
from ..estructural.concreto import PHI_FLEXION
from ..estructural.despiece import longitud_desarrollo_gancho
from .diseno import Materiales

DIVISOR_LUZ = {"DMI": 40, "DMO": 30, "DES": 20}  # C.15.13.3.1
DB_ESTRIBO = 0.0095  # No. 3 (C.7.10.5.1)


def disenar_viga_amarre(P: float, Aa: float, luz: float, b: float, h: float, disipacion: str = "DMO",
                        materiales: Materiales = Materiales(), F_adicional: float = 0.0,
                        recubrimiento: float = 0.075) -> dict:
    """Revisa la sección b x h y escoge el refuerzo.

    P: la mayor carga vertical total de los elementos que une [kN].
    luz: entre ejes de columnas [m] (conservador frente al espacio libre de C.21.12.3.2).
    F_adicional: fuerza axial que transmite la superestructura [kN].
    """
    if disipacion not in DIVISOR_LUZ:
        raise ValueError(f"Disipación desconocida: {disipacion}. Use {list(DIVISOR_LUZ)}")
    if min(P, Aa, luz) <= 0 or F_adicional < 0:
        raise ValueError("La carga, Aa y la luz deben ser positivas, y la fuerza adicional no puede ser negativa")
    if min(b, h) <= 2 * (recubrimiento + DB_ESTRIBO) + 0.05:
        raise ValueError("La sección no alcanza para el recubrimiento, los estribos y las barras")
    fc, fy = materiales.fc, materiales.fy
    F = 0.25 * Aa * P + F_adicional
    Ag = b * h * 1e6
    menor, mayor = min(b, h), max(b, h)
    mayor_min = luz / DIVISOR_LUZ[disipacion]
    menor_min = min(luz / 20, 0.45) if disipacion == "DES" else 0.0  # C.21.12.3.2

    As_traccion = F * 1000 / (PHI_FLEXION * fy)
    # La sección sobra para la carga: el acero mínimo y la resistencia van con la mitad del área (C.10.8.4)
    As = max(As_traccion, 0.01 * Ag / 2)  # C.10.9.1
    opciones = []
    for nombre, (db, Ab) in BARRAS.items():
        for n in (4, 6, 8):
            libre = (b - 2 * (recubrimiento + DB_ESTRIBO) - n / 2 * db) / (n / 2 - 1)  # mitad arriba y mitad abajo
            if As <= n * Ab <= 0.04 * Ag and libre >= max(1.5 * db, 0.040):  # C.10.9.1 y C.7.6.3
                opciones.append((n * Ab, n, nombre))
    if not opciones:
        raise ValueError("Ninguna combinación de 4, 6 u 8 barras cumple: aumente la sección")
    As_prov, n, barra = min(opciones)
    phiPn = 0.75 * PHI_COMPRESION * (0.85 * fc * (Ag / 2 - As_prov) + fy * As_prov) / 1000  # C.10.3.6.2

    r = {"F": F, "b": b, "h": h, "luz": luz, "disipacion": disipacion, "mayor_min": mayor_min, "menor_min": menor_min,
         "As_traccion": As_traccion, "barra": barra, "n": n, "As": As, "As_prov": As_prov, "phiPn": phiPn,
         "phiTn": PHI_FLEXION * fy * As_prov / 1000, "s_estribos": min(menor / 2, 0.30),  # C.15.13.4
         "ldh": longitud_desarrollo_gancho(BARRAS[barra][0], fc, fy, materiales.lam)}
    r["cumple"] = mayor >= mayor_min - 1e-9 and menor >= menor_min - 1e-9 and phiPn >= F
    return r


def texto_amarre(r: dict) -> str:
    """Memoria de la viga de amarre."""
    lineas = [
        "VIGA DE AMARRE - NSR-10 A.3.6.4.2 y C.15.13",
        f"Sección: b = {r['b']:.2f} m, h = {r['h']:.2f} m; luz = {r['luz']:.2f} m ({r['disipacion']})",
        f"Fuerza axial: F = {r['F']:.1f} kN, en tracción y en compresión",
        f"Dimensión mayor: {max(r['b'], r['h']):.2f} m, mínimo {r['mayor_min']:.2f} m (C.15.13.3.1)",
    ]
    if r["menor_min"]:
        lineas.append(f"Dimensión menor: {min(r['b'], r['h']):.2f} m, mínimo {r['menor_min']:.2f} m (C.21.12.3.2)")
    return "\n".join(lineas + [
        f"Refuerzo longitudinal: {r['n']} barras {r['barra']} continuas, mitad arriba y mitad abajo (As = {r['As_prov']:.0f} >= "
        f"{r['As']:.0f} mm2)",
        f"Tracción: phiTn = {r['phiTn']:.1f} kN; compresión: phiPn = {r['phiPn']:.1f} kN",
        f"Anclaje en la columna exterior (C.15.13.2): gancho a 90° con ldh = {r['ldh']:.2f} m",
        f"Estribos cerrados #3 cada {r['s_estribos'] * 100:.0f} cm en toda la longitud (C.15.13.4)",
        "CUMPLE" if r["cumple"] else "NO CUMPLE",
    ])
