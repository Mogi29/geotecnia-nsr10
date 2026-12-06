"""Pruebas de muros de contención.

Los ejemplos de Das son los ejemplos resueltos 8.1 (muro en voladizo) y
8.2 (muro de gravedad) del capítulo de muros de contención de
"Principles of Foundation Engineering" (edición SI que está en ../libros).
Las pequeñas diferencias vienen de los redondeos del libro; en el ejemplo
8.1 el libro usa Ka = 0.3532 (la fórmula de Rankine da 0.3495), así que la
prueba lo impone. Los demás valores se calcularon a mano.
"""

import math

import pytest

from geotecnia_nsr10.estructural.barras import barra_por_metro
from geotecnia_nsr10.muros import (LIMITES_NSR10, MuroGravedad, MuroVoladizo, Relleno, SueloFundacion,
                                   analizar_muro, fuerzas_muro, verificar_muro)
from geotecnia_nsr10.muros.diseno import disenar_muro_voladizo
from geotecnia_nsr10.muros.estabilidad import presiones_contacto
from geotecnia_nsr10.muros.geometria import area_centroide
from geotecnia_nsr10.superficiales.capacidad import capacidad_franja_inclinada, factores_inclinacion


def test_area_centroide():
    A, x, y = area_centroide([(0, 0), (4, 0), (4, 2), (0, 2)])
    assert (A, x, y) == pytest.approx((8.0, 2.0, 1.0))
    # triángulo con vértices (0,0), (3,0), (0,6): centroide (1, 2); el sentido no importa
    A, x, y = area_centroide([(0, 0), (0, 6), (3, 0)])
    assert (A, x, y) == pytest.approx((9.0, 1.0, 2.0))


def das_8_1():
    muro = MuroVoladizo(altura_pantalla=6.0, espesor_base=0.7, corona=0.5, espesor_pantalla=0.7,
                        puntera=0.7, talon=2.6, gamma_concreto=23.58)
    return muro, Relleno(18, 30, alpha=10, Ka=0.3532), SueloFundacion(19, 20, 40, D=1.5)


def test_das_ejemplo_8_1_muro_en_voladizo():
    r = analizar_muro(*das_8_1())
    assert r.empuje["plano"].altura == pytest.approx(7.158, abs=1e-3)
    assert r.empuje["Pa"] == pytest.approx(162.9, rel=1e-3)
    assert r.empuje["Ph"] == pytest.approx(160.43, rel=1e-3)
    assert r.V == pytest.approx(470.71, rel=1e-3)
    assert r.MR == pytest.approx(1130.02, rel=1e-3)
    assert r.Mo == pytest.approx(382.79, rel=1e-3)
    assert r.FS_volcamiento == pytest.approx(2.95, abs=0.01)
    # el libro incluye el empuje pasivo (D = 1.5 m): Pp = 215 kN/m y FS = 2.70
    assert r.Pp == pytest.approx(215.0, rel=2e-3)
    assert r.FS_deslizamiento_pasivo == pytest.approx(2.70, abs=0.01)
    assert r.e == pytest.approx(0.411, abs=2e-3)
    assert r.q_puntera == pytest.approx(190.2, rel=3e-3)
    assert r.q_talon == pytest.approx(45.13, rel=1e-2)
    # qu = 567.41 kPa en el libro, que toma Fgi = 0 (exactamente vale 0.0035)
    assert r.capacidad["psi"] == pytest.approx(18.82, abs=0.01)
    assert r.capacidad["qu"] == pytest.approx(567.41, rel=3e-3)
    assert r.FS_portante == pytest.approx(2.98, abs=0.01)
    # con la NSR-10 el volcamiento pide 3.0 y el deslizamiento se evalúa sin pasivo
    chequeos = {c["verificacion"]: c["cumple"] for c in r.chequeos}
    assert not chequeos["Volcamiento: momento resistente / actuante"]
    assert not chequeos["Deslizamiento (sin empuje pasivo)"]
    assert chequeos["Volcamiento: excentricidad e/B"]


def test_das_ejemplo_8_2_muro_de_gravedad():
    muro = MuroGravedad(altura_cuerpo=5.7, corona=0.6, talud_frontal=0.27, talud_trasero=1.53,
                        espesor_base=0.8, puntera=0.8, talon=0.3, gamma_concreto=23.58)
    r = analizar_muro(muro, Relleno(18.5, 32), SueloFundacion(18, 24, 30, D=1.5))
    # Coulomb con theta = 15° (el libro redondea talud_trasero = 1.53 m) y delta = 2/3 phi
    assert r.empuje["Ka"] == pytest.approx(0.4023, abs=5e-4)
    assert r.empuje["Pv"] == pytest.approx(93.14, rel=3e-3)
    assert r.empuje["Ph"] == pytest.approx(126.65, rel=3e-3)
    empuje = next(f for f in r.fuerzas if f["nombre"] == "Empuje activo")
    assert (empuje["x"], empuje["y"]) == pytest.approx((2.83, 2.167), abs=5e-3)
    assert r.V == pytest.approx(360.77, rel=2e-3)
    assert r.MR == pytest.approx(731.54, rel=2e-3)
    assert r.Mo == pytest.approx(274.45, rel=2e-3)
    assert r.FS_volcamiento == pytest.approx(2.67, abs=0.01)
    assert r.FS_deslizamiento_pasivo == pytest.approx(2.84, abs=0.01)
    assert r.FS_deslizamiento == pytest.approx(1.37, abs=0.01)
    assert r.e == pytest.approx(0.483, abs=2e-3)
    assert r.q_puntera == pytest.approx(188.43, rel=3e-3)
    assert r.q_talon == pytest.approx(17.73, rel=1.5e-2)


def muro_simple():
    return MuroVoladizo(altura_pantalla=4.0, espesor_base=0.5, corona=0.25, espesor_pantalla=0.40,
                        puntera=0.8, talon=2.0, gamma_concreto=24.0)


def test_empuje_rankine_relleno_horizontal_y_sobrecarga():
    muro = muro_simple()
    fuerzas, emp = fuerzas_muro(muro, Relleno(18, 30), sobrecarga=10)
    H = 4.5
    assert emp["Ka"] == pytest.approx(1 / 3)
    assert emp["Pa"] == pytest.approx(0.5 * 18 * H ** 2 / 3)
    assert emp["Pv"] == pytest.approx(0.0, abs=1e-9)
    f = {x["nombre"]: x for x in fuerzas}
    assert f["Empuje activo"]["y"] == pytest.approx(H / 3)
    assert f["Empuje por sobrecarga"]["H"] == pytest.approx(10 * H / 3)
    assert f["Empuje por sobrecarga"]["y"] == pytest.approx(H / 2)
    # suelo sobre el talón: 2.0 x 4.0 m de relleno, centroide en el centro del talón
    assert f["Relleno sobre el talón"]["V"] == pytest.approx(18 * 8.0)
    assert f["Relleno sobre el talón"]["x"] == pytest.approx(0.8 + 0.4 + 1.0)
    assert f["Sobrecarga sobre el talón"]["solo_portante"]


def test_sobrecarga_vertical_solo_en_capacidad_portante():
    muro, fun = muro_simple(), SueloFundacion(18, 28, 10, D=1.2)
    sin_q = analizar_muro(muro, Relleno(18, 30), fun)
    con_q = analizar_muro(muro, Relleno(18, 30), fun, sobrecarga=10)
    assert con_q.V == pytest.approx(sin_q.V)  # no estabiliza
    assert con_q.Fh == pytest.approx(sin_q.Fh + 10 * 4.5 / 3)
    assert con_q.capacidad["V"] == pytest.approx(sin_q.V + 10 * 2.0)


def test_sismo_mononobe_okabe():
    muro, rel, fun = muro_simple(), Relleno(18, 30), SueloFundacion(18, 28, 10, D=1.2)
    r = verificar_muro(muro, rel, fun, kh=0.15)
    est, sis = r["estático"], r["sismo"]
    assert est.condicion == "estático" and sis.condicion == "sismo"
    H = 4.5
    KAE = sis.empuje["KAE"]
    assert KAE == pytest.approx(0.4329, abs=1e-4)
    f = {x["nombre"]: x for x in sis.fuerzas}
    assert f["Incremento sísmico del empuje"]["H"] == pytest.approx(0.5 * 18 * H ** 2 * (KAE - 1 / 3))
    assert f["Incremento sísmico del empuje"]["y"] == pytest.approx(0.6 * H)
    peso_muro = sum(x["V"] for x in est.fuerzas if x["tipo"] == "peso")
    inercia = sum(x["H"] for x in sis.fuerzas if x["nombre"].startswith("Inercia"))
    assert inercia == pytest.approx(0.15 * peso_muro)
    assert sis.FS_volcamiento < est.FS_volcamiento
    # límites de la condición sísmica (Tabla H.6.9-1 y H.4.7-1)
    limites = {c["verificacion"]: c["limite"] for c in sis.chequeos}
    assert limites["Deslizamiento (sin empuje pasivo)"] == 1.05
    assert limites["Volcamiento: momento resistente / actuante"] == 2.0
    assert limites["Volcamiento: excentricidad e/B"] == pytest.approx(0.25)
    assert limites["Capacidad portante"] == 1.5
    assert r == {"estático": est, "sismo": sis}
    assert verificar_muro(muro, rel, fun)["sismo"] is None


def test_limites_nsr10_estaticos_y_aviso_de_desplante():
    assert LIMITES_NSR10["estático"] == {"deslizamiento": 1.6, "volcamiento": 3.0,
                                         "excentricidad": pytest.approx(1 / 6), "portante": 3.0, "general": 1.5}
    r = analizar_muro(muro_simple(), Relleno(18, 30), SueloFundacion(18, 28, 10, D=0.8))
    assert any("H.6.7" in a for a in r.avisos)


def test_presiones_de_contacto():
    assert presiones_contacto(300, 0.0, 3.0) == pytest.approx((100, 100, 3.0))
    q1, q2, largo = presiones_contacto(300, 0.5, 3.0)  # e = B/6: triangular justo
    assert (q1, q2, largo) == pytest.approx((200, 0, 3.0))
    q1, q2, largo = presiones_contacto(300, 0.75, 3.0)  # fuera del tercio central
    assert largo == pytest.approx(3 * (1.5 - 0.75))
    assert q1 == pytest.approx(2 * 300 / largo) and q2 == 0
    q1, q2, _ = presiones_contacto(300, -0.75, 3.0)  # hacia el talón
    assert q1 == 0 and q2 > 0
    with pytest.raises(ValueError):
        presiones_contacto(300, 1.6, 3.0)


def test_capacidad_franja_inclinada():
    # Das 8.1: phi = 20, D = 1.5, B' = 3.178, psi = 18.82
    Fci, Fqi, Fgi = factores_inclinacion(20, 18.82)
    assert Fci == Fqi == pytest.approx(0.626, abs=1e-3)
    assert Fgi == pytest.approx((1 - 18.82 / 20) ** 2)
    assert factores_inclinacion(20, 25)[2] == 0.0
    r = capacidad_franja_inclinada(40, 20, 19, 28.5, 3.178, 1.5, 18.82)
    assert (r["Nc"], r["Nq"], r["Ngamma"]) == pytest.approx((14.83, 6.40, 5.39), abs=0.01)
    # el libro redondea Fqd = 1.148 antes de calcular Fcd = 1.175
    assert (r["Fqd"], r["Fcd"]) == pytest.approx((1.148, 1.175), abs=2e-3)
    # phi = 0, carga vertical: qu = 5.14 c (1 + 0.4 D/B)
    r = capacidad_franja_inclinada(50, 0, 18, 0.0, 2.0, 1.0, 0.0)
    assert r["qu"] == pytest.approx(5.14 * 50 * 1.2)


def test_diseno_pantalla_a_mano():
    muro, rel, fun = muro_simple(), Relleno(18, 30), SueloFundacion(18, 28, 10, D=1.2)
    d = disenar_muro_voladizo(muro, rel, fun)
    # Pa sobre la pantalla = 1/2 18 (1/3) 4² = 48 kN/m a 4/3 m: M = 64 kN·m/m
    assert d.pantalla["Mu"] == pytest.approx(1.6 * 64)
    assert d.pantalla["Vu"] == pytest.approx(1.6 * 48)
    assert d.pantalla["d"] == pytest.approx(0.40 - 0.05 - 0.0127 / 2)
    assert d.pantalla["As_prov"] >= d.pantalla["As"]
    assert d.pantalla["s"] <= min(3 * 0.40, 0.45)
    assert d.horizontal["rho"] == 0.0020 and d.horizontal["caras"] == "en cada cara"
    assert d.cumple


def test_diseno_puntera_y_talon_a_mano():
    muro, rel, fun = muro_simple(), Relleno(18, 30), SueloFundacion(18, 28, 10, D=1.2)
    d = disenar_muro_voladizo(muro, rel, fun)
    # 1.2D + 1.6H: V = 1.2 (31.2 + 38.4) + 1.6 (144) = 313.92 kN/m
    p = d.presiones["1.2D + 1.6H + 1.6L (B.2.4-2)"]
    assert p["V"] == pytest.approx(313.92)
    B, q1, q2 = 3.2, p["q_puntera"], p["q_talon"]

    def q(x):
        return q1 + (q2 - q1) * x / B

    # puntera de 0.8 m: trapecio de q(0) a q(0.8)
    a, b = q(0.0), q(0.8)
    M_puntera = (a + b) / 2 * 0.8 * (0.8 / 3) * (2 * a + b) / (a + b)
    assert d.puntera["Mu"] == pytest.approx(M_puntera, rel=1e-4)
    # talón de 2.0 m: abajo 1.2 (24 x 0.5 x 2) + 1.6 (144) = 259.2 kN a 1.0 m
    a, b = q(1.2), q(3.2)
    F = (a + b) / 2 * 2.0
    M_arriba = F * (2.0 / 3) * (a + 2 * b) / (a + b)
    assert d.talon["Mu"] == pytest.approx(259.2 * 1.0 - M_arriba, rel=1e-4)
    assert d.talon["Vu"] == pytest.approx(259.2 - F, rel=1e-4)
    assert d.talon["cara"] == "superior"


def test_barra_por_metro():
    r = barra_por_metro(811, 0.40)
    assert r["barra"] == "#4" and r["s"] == pytest.approx(0.15)
    r = barra_por_metro(100, 0.40)  # poca área: manda la separación máxima de 0.45 m
    assert r["s"] == pytest.approx(0.45)


def test_datos_invalidos():
    with pytest.raises(ValueError):
        MuroVoladizo(4.0, 0.5, 0.5, 0.4, 0.8, 2.0)  # corona más gruesa que el arranque
    with pytest.raises(ValueError):
        Relleno(18, 30, alpha=30)
    with pytest.raises(ValueError):
        MuroGravedad(altura_cuerpo=4, corona=0.5, talud_frontal=0, talud_trasero=1, puntera=0.5)


def test_sobrecarga_en_franja():
    # fuerza horizontal de Das (Ec. 7.34 y 7.37) sobre el trasdós virtual de 4.5 m; sin peso sobre el muro
    from geotecnia_nsr10.empujes import SobrecargaFranja
    muro, rel, fun = muro_simple(), Relleno(18, 30), SueloFundacion(18, 28, 10, D=1.2)
    franja = SobrecargaFranja(20, ancho=2, distancia=1)
    P, y = franja.empuje(4.5)
    sin, con = analizar_muro(muro, rel, fun), analizar_muro(muro, rel, fun, franja=franja)
    assert con.Fh == pytest.approx(sin.Fh + P)
    assert con.Mo == pytest.approx(sin.Mo + P * y)
    assert con.V == pytest.approx(sin.V)
    # pantalla de 4 m: la franja queda a 1 + 2 (talón) = 3 m de su cara trasera
    Pp, yp = SobrecargaFranja(20, 2, 3).empuje(4)
    d = disenar_muro_voladizo(muro, rel, fun, franja=franja)
    assert d.pantalla["Mu"] == pytest.approx(1.6 * (64 + Pp * yp))
    assert d.pantalla["Vu"] == pytest.approx(1.6 * (48 + Pp))


def test_agua_en_el_relleno():
    # Cálculo a mano: muro en voladizo, H = 4.5 m, B = 4.4 m, Ka = 1/3 (phi = 30°),
    # gamma = 18, gamma_sat = 20, agua a 2 m sobre la base.
    muro = MuroVoladizo(4, 0.5, 0.25, 0.40, 1.0, 3.0)
    relleno = Relleno(18, 30, hw=2.0, gamma_sat=20)
    r = analizar_muro(muro, relleno, SueloFundacion(19, 30, 20, 1.2, gamma_sat=20))
    f = {x["nombre"]: x for x in r.fuerzas}
    gw = 9.81
    P = (18 * 2.5 ** 2 / 2, 18 * 2.5 * 2, (20 - gw) * 2 ** 2 / 2)
    assert f["Empuje activo"]["H"] == pytest.approx(sum(P) / 3)
    assert f["Empuje activo"]["M_volcante"] == pytest.approx(
        (P[0] * (2 + 2.5 / 3) + P[1] * 1 + P[2] * 2 / 3) / 3)
    assert f["Empuje del agua"]["H"] == pytest.approx(gw * 2)
    assert f["Empuje del agua"]["M_volcante"] == pytest.approx(gw * 2 * 2 / 3)
    assert f["Subpresión en la base"]["V"] == pytest.approx(-gw * 2 * 4.4 / 2)
    assert f["Subpresión en la base"]["x"] == pytest.approx(2 / 3 * 4.4)
    assert f["Saturación del relleno sobre el talón"]["V"] == pytest.approx(2 * 3.0 * 1.5)
    seco = analizar_muro(muro, Relleno(18, 30), SueloFundacion(19, 30, 20, 1.2))
    assert r.FS_deslizamiento < seco.FS_deslizamiento and r.FS_volcamiento < seco.FS_volcamiento
    assert r.FS_portante < seco.FS_portante
    with pytest.raises(ValueError, match="corona"):
        analizar_muro(muro, Relleno(18, 30, hw=5, gamma_sat=20), SueloFundacion(19, 30))


def test_diseno_con_agua():
    # pantalla: M = empuje efectivo y del agua sobre el arranque (agua a 1.5 m), por 1.6
    muro = MuroVoladizo(4, 0.5, 0.25, 0.40, 1.0, 3.0)
    relleno, fund = Relleno(18, 30, hw=2.0, gamma_sat=20), SueloFundacion(19, 30, 20, 1.2, gamma_sat=20)
    d = disenar_muro_voladizo(muro, relleno, fund)
    M = (18 * 2.5 ** 2 / 2 * (1.5 + 2.5 / 3) + 18 * 2.5 * 1.5 * 0.75 + (20 - 9.81) * 1.5 ** 2 / 2 * 0.5) / 3
    M += 9.81 * 1.5 ** 2 / 2 * 0.5
    assert d.pantalla["Mu"] == pytest.approx(1.6 * M)


def test_agua_en_la_estabilidad_general():
    from geotecnia_nsr10.muros import ConjuntoMuro
    muro = MuroVoladizo(4, 0.5, 0.25, 0.40, 1.0, 3.0)
    t = ConjuntoMuro(muro, Relleno(18, 30, hw=2.0, gamma_sat=20), SueloFundacion(19, 30, 20, 1.2, gamma_sat=21))
    # detrás del talón y 1 m bajo la base: 2.5 m secos, 2 m saturados y 1 m de fundación saturada
    assert t.columna(6.0, -1.0)[0] == pytest.approx(18 * 2.5 + 20 * 2 + 21)
    assert t.suelo(6.0, -1.0)[2] == pytest.approx(9.81 * 3)
    assert t.suelo(2.2, -1.0)[2] == pytest.approx(9.81 * 2)  # mitad de la base: carga de 1 m
    assert t.suelo(-1.0, 0.5)[2] == 0


def test_dentellon():
    # a mano: phi = 30° (Kp = 3), gamma = 19, c = 10, D = 1.2, k = 0.5
    datos = (Relleno(18, 32), SueloFundacion(19, 30, 10, 1.2))
    sin = analizar_muro(MuroVoladizo(4, 0.5, 0.25, 0.40, 1.0, 3.0), *datos)
    muro = MuroVoladizo(4, 0.5, 0.25, 0.40, 1.0, 3.0, llave=0.5, ancho_llave=0.4)
    con = analizar_muro(muro, *datos)
    Pk = (3 * (19 * 1.2 + 19 * 0.25) + 2 * 10 * math.sqrt(3)) * 0.5
    assert con.Pk == pytest.approx(Pk) and sin.Pk == 0
    W = 24 * 0.4 * 0.5  # peso del dentellón
    esperado = (sin.FS_deslizamiento * sin.Fh + W * math.tan(math.radians(20)) + Pk) / sin.Fh
    assert con.FS_deslizamiento == pytest.approx(esperado)
    # con el pasivo del frente suma el de toda la altura D + k (Das)
    assert con.Pp + con.Pk == pytest.approx(0.5 * 3 * 19 * 1.7 ** 2 + 2 * 10 * math.sqrt(3) * 1.7)
    d = disenar_muro_voladizo(muro, *datos)
    p1 = 3 * 19 * 1.2 + 2 * 10 * math.sqrt(3)
    assert d.llave["Vu"] == pytest.approx(1.6 * Pk)
    assert d.llave["Mu"] == pytest.approx(1.6 * (p1 * 0.125 + 3 * 19 * 0.5 * 0.25 / 3))
    with pytest.raises(ValueError, match="dentellón"):
        MuroVoladizo(4, 0.5, 0.25, 0.40, 1.0, 3.0, llave=0.5, x_llave=4.3)


def test_despiece_del_muro():
    from geotecnia_nsr10.muros import despiece_muro
    muro = MuroVoladizo(4, 0.5, 0.25, 0.40, 1.0, 3.0)
    d = disenar_muro_voladizo(muro, Relleno(18, 32), SueloFundacion(18, 30, 20, 1.2), 10)
    r = despiece_muro(d, 10)
    f = {x["marca"]: x for x in r["filas"]}
    db, s = d.pantalla["db"], d.pantalla["s"]
    k = 2.1 if db < 0.0195 else 1.7
    ld = 420 / (k * math.sqrt(21)) * db
    assert r["traslapo"] == pytest.approx(1.3 * ld)
    assert f["P1"]["longitud"] == pytest.approx(12 * db + 0.425 + 1.3 * ld)
    assert f["P2"]["longitud"] == pytest.approx(3.95)
    assert f["P2"]["cantidad"] == math.ceil(round(9.9 / s, 9)) + 1
    assert f["P4"]["longitud"] == pytest.approx(9.9)
    a = {x["uso"]: x for x in r["anclajes"]}
    assert a["Arranque de la pantalla en la base"]["requerida"] == pytest.approx(
        max(0.7 * 0.24 * 420 / math.sqrt(21) * db, 0.15))
    # concreto: pantalla 4 x (0.25 + 0.40) / 2 y base 4.4 x 0.5, por 10 m
    assert r["cantidades"]["concreto_m3"] == pytest.approx((1.3 + 2.2) * 10)
    assert r["cantidades"]["acero_kg"] == pytest.approx(sum(x["peso"] for x in r["filas"]))
    assert despiece_muro(d, 20)["filas"][3]["forma"] == "con traslapos"
