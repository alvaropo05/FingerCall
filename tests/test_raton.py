"""Pruebas del controlador del ratón con manos "de mentira" (sin webcam).

Ejecuta:  python -m pytest tests   (o simplemente: python tests/test_raton.py)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fingercall.hand_tracker import Mano  # noqa: E402
from fingercall.raton import ControladorRaton, RatonDePrueba  # noqa: E402


def mano_falsa(dedos=(True, True, True, True, True), x=0.5, y=0.5,
               pinza_indice=False, pinza_corazon=False) -> Mano:
    """Construye una mano vertical con la muñeca abajo. Tamaño ~0.2."""
    s = 0.1
    p = [(0.0, 0.0)] * 21
    p[0] = (x, y + 2 * s)                       # muñeca
    columnas = {1: -0.6, 2: -0.2, 3: 0.2, 4: 0.6}  # índice, corazón, anular, meñique
    for dedo, dx in columnas.items():
        base = 1 + 4 * dedo                    # 5, 9, 13, 17
        bx = x + dx * s
        p[base] = (bx, y)                      # nudillo
        if dedos[dedo]:
            p[base + 1] = (bx, y - 0.5 * s)
            p[base + 2] = (bx, y - 1.0 * s)
            p[base + 3] = (bx, y - 1.4 * s)    # yema lejos de la muñeca
        else:
            p[base + 1] = (bx, y - 0.4 * s)
            p[base + 2] = (bx, y + 0.1 * s)
            p[base + 3] = (bx, y + 0.5 * s)    # yema doblada hacia la palma
    # pulgar a la izquierda
    p[1] = (x - 0.8 * s, y + 1.5 * s)
    p[2] = (x - 1.2 * s, y + 1.0 * s)
    p[3] = (x - 1.5 * s, y + 0.6 * s)
    p[4] = (x - 1.9 * s, y + 0.3 * s) if dedos[0] else (x - 0.6 * s, y + 0.6 * s)
    if pinza_indice:
        p[4] = (p[8][0] + 0.02 * s, p[8][1] + 0.02 * s)
    if pinza_corazon:
        p[4] = (p[12][0] + 0.02 * s, p[12][1] + 0.02 * s)
    pix = [(int(a * 640), int(b * 480)) for a, b in p]
    return Mano(pix, p, "Derecha")


ABIERTA = (True, True, True, True, True)
PUNO = (False, False, False, False, False)
DOS = (False, True, True, False, False)


def nuevo():
    raton = RatonDePrueba()
    return ControladorRaton(1920, 1080, raton), raton


def repetir(ctrl, mano, veces=5):
    for _ in range(veces):
        estado = ctrl.actualizar(mano)
    return estado


def test_gestos_basicos():
    assert mano_falsa(ABIERTA).gesto() == "mano abierta"
    assert mano_falsa(PUNO).gesto() == "puño"
    assert mano_falsa(DOS).gesto() == "dos dedos"
    assert mano_falsa(ABIERTA, pinza_indice=True).gesto() == "pinza"
    assert mano_falsa(ABIERTA, pinza_corazon=True).gesto() == "pinza corazón"


def test_mover_sigue_la_mano():
    ctrl, raton = nuevo()
    repetir(ctrl, mano_falsa(ABIERTA, x=0.3, y=0.4), 40)
    x1, _ = raton.posicion
    repetir(ctrl, mano_falsa(ABIERTA, x=0.7, y=0.4), 40)
    x2, _ = raton.posicion
    assert x2 > x1 + 500
    assert raton.acciones == []  # moverse no hace clics


def test_clic_y_arrastre():
    ctrl, raton = nuevo()
    repetir(ctrl, mano_falsa(ABIERTA))
    assert repetir(ctrl, mano_falsa(ABIERTA, pinza_indice=True)) == "ARRASTRANDO / CLIC"
    assert raton.acciones == ["pulsar"]
    repetir(ctrl, mano_falsa(ABIERTA))
    assert raton.acciones == ["pulsar", "soltar"]


def test_clic_derecho_solo_una_vez():
    ctrl, raton = nuevo()
    repetir(ctrl, mano_falsa(ABIERTA))
    repetir(ctrl, mano_falsa(ABIERTA, pinza_corazon=True), 10)
    assert raton.acciones == ["clic_derecho"]


def test_scroll_arriba_y_abajo():
    ctrl, raton = nuevo()
    repetir(ctrl, mano_falsa(DOS, y=0.5))
    assert raton.acciones == []  # sin mover la mano no hace scroll
    repetir(ctrl, mano_falsa(DOS, y=0.35))
    assert raton.acciones and all(a.startswith("scroll +") for a in raton.acciones)
    raton.acciones.clear()
    repetir(ctrl, mano_falsa(DOS, y=0.65))
    assert raton.acciones and all(a.startswith("scroll -") for a in raton.acciones)


def test_puno_congela_el_cursor():
    ctrl, raton = nuevo()
    repetir(ctrl, mano_falsa(ABIERTA, x=0.5))
    antes = raton.posicion
    repetir(ctrl, mano_falsa(PUNO, x=0.5))
    repetir(ctrl, mano_falsa(PUNO, x=0.8), 20)
    assert raton.posicion == antes


def test_perder_la_mano_suelta_el_boton():
    ctrl, raton = nuevo()
    repetir(ctrl, mano_falsa(ABIERTA, pinza_indice=True))
    ctrl.actualizar(None)
    assert raton.acciones == ["pulsar", "soltar"]


def test_pausa():
    ctrl, raton = nuevo()
    ctrl.alternar_pausa()
    repetir(ctrl, mano_falsa(ABIERTA, pinza_indice=True))
    assert raton.acciones == []


if __name__ == "__main__":
    for nombre, prueba in list(globals().items()):
        if nombre.startswith("test_"):
            prueba()
            print("OK", nombre)
