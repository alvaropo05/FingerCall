"""Pruebas del juego de hilos musicales con manos "de mentira" (sin webcam).

Ejecuta:  python -m pytest tests   (o simplemente: python tests/test_hilos.py)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402

from fingercall.hilos import (  # noqa: E402
    NOTAS, Cuerda, JuegoHilos, cruza, nota_por_longitud, sintetizar_cuerda,
)
from test_raton import ABIERTA, mano_falsa  # noqa: E402

DEDO_INDICE = (False, True, False, False, False)


def tender_hilo(juego, desde, hasta, t=0.0):
    """Pinza en `desde`, arrastra hasta `hasta` y suelta. Devuelve los eventos."""
    eventos = []
    for x in np.linspace(desde, hasta, 10):
        eventos += juego.actualizar([mano_falsa(ABIERTA, x=x, y=0.5, pinza_indice=True)], t)
    for _ in range(4):
        eventos += juego.actualizar([mano_falsa(ABIERTA, x=hasta, y=0.5)], t)
    return eventos


def test_cruzar_segmentos():
    assert cruza((0, 5), (10, 5), (5, 0), (5, 10))
    assert not cruza((0, 5), (4, 5), (5, 0), (5, 10))      # no llega
    assert not cruza((0, 20), (10, 20), (5, 0), (5, 10))   # pasa por fuera


def test_largo_grave_corto_agudo():
    assert nota_por_longitud(1000) == 0
    assert nota_por_longitud(10) == len(NOTAS) - 1
    assert nota_por_longitud(200) < nota_por_longitud(100)


def test_pinza_y_arrastre_crea_un_hilo():
    juego = JuegoHilos()
    eventos = tender_hilo(juego, 0.2, 0.7)
    assert [tipo for tipo, _ in eventos] == ["crear"]
    cuerda = juego.cuerdas[0]
    assert cuerda.longitud > 250  # ~0.5 de 640 px


def test_pinza_corta_no_crea_hilo():
    juego = JuegoHilos()
    tender_hilo(juego, 0.5, 0.52)
    assert juego.cuerdas == []


def test_cruzar_el_hilo_lo_toca():
    juego = JuegoHilos()
    # Hilo vertical en x = 300 px.
    juego.actualizar([], 0)
    juego.cuerdas.append(Cuerda((300, 50), (300, 450), 5))

    tocados = []
    t = 1.0
    for x in np.linspace(0.35, 0.65, 8):  # la yema del índice pasa de ~186 a ~378 px
        t += 0.03
        tocados += juego.actualizar([mano_falsa(DEDO_INDICE, x=x, y=0.5)], t)
    assert [tipo for tipo, _ in tocados] == ["tocar"]
    assert 0.25 <= tocados[0][1].fuerza <= 1.0


def test_con_pinza_no_se_toca():
    juego = JuegoHilos()
    juego.cuerdas.append(Cuerda((300, 50), (300, 450), 5))
    eventos = []
    for x in np.linspace(0.35, 0.65, 8):
        eventos += juego.actualizar([mano_falsa(ABIERTA, x=x, y=0.5, pinza_indice=True)], x)
    assert "tocar" not in [tipo for tipo, _ in eventos]


def test_borrar_con_pinza_del_corazon():
    juego = JuegoHilos()
    mano = mano_falsa(ABIERTA, x=0.5, y=0.5, pinza_corazon=True)
    px, py = mano.yema(12)
    juego.cuerdas.append(Cuerda((px, py - 100), (px, py + 100), 5))
    eventos = []
    for _ in range(5):
        eventos += juego.actualizar([mano], 0)
    assert [tipo for tipo, _ in eventos] == ["borrar"]
    assert juego.cuerdas == []


def test_sonido_de_cuerda():
    sonido = sintetizar_cuerda(440.0, duracion=1.0)
    assert sonido.dtype == np.float32
    assert len(sonido) == 44100
    assert np.abs(sonido).max() <= 1.0
    # Suena fuerte al principio y se apaga al final.
    assert np.abs(sonido[:4410]).mean() > 10 * np.abs(sonido[-4410:]).mean()


if __name__ == "__main__":
    for nombre, prueba in list(globals().items()):
        if nombre.startswith("test_"):
            prueba()
            print("OK", nombre)
