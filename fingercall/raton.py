"""
raton.py - Convierte los gestos de la mano en acciones del ratón.

Gestos:
  - Mover la mano          -> mueve el cursor (sigue el nudillo del índice).
  - Pinza pulgar + índice  -> clic izquierdo. Si la mantienes, arrastras.
                              Dos pinzas rápidas = doble clic.
  - Pinza pulgar + corazón -> clic derecho.
  - Dos dedos (índice y corazón levantados) -> scroll: sube o baja la mano
                              respecto a donde empezaste, como un joystick.
  - Puño                   -> el cursor se queda quieto (por ejemplo, para
                              descansar la mano sin mover nada).

¿Por qué el cursor sigue el nudillo del índice y no la yema?
Al hacer la pinza, la yema del índice se mueve hacia el pulgar y el cursor
"saltaría" justo al hacer clic. El nudillo (punto 5) casi no se mueve al
hacer la pinza, así que el clic cae donde apuntabas.

La clase ControladorRaton no toca el ratón directamente: recibe un objeto
"raton" con los métodos mover, pulsar, soltar, clic_derecho y scroll.
Así se puede probar sin mover el ratón de verdad (ver RatonDePrueba).
"""

from __future__ import annotations

import platform
from dataclasses import dataclass

from .hand_tracker import CORAZON, INDICE, Mano

NUDILLO_INDICE = 5
CENTRO_PALMA = 9


# ---------------------------------------------------------------- pantalla
def tamano_pantalla() -> tuple[int, int]:
    """Ancho y alto de la pantalla principal en píxeles reales."""
    if platform.system() == "Windows":
        import ctypes

        try:
            # Sin esto, con el zoom de Windows al 125% o 150% el cursor
            # no llegaría a los bordes de la pantalla.
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except (AttributeError, OSError):
            ctypes.windll.user32.SetProcessDPIAware()
        user32 = ctypes.windll.user32
        return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)

    import tkinter

    raiz = tkinter.Tk()
    raiz.withdraw()
    tamano = raiz.winfo_screenwidth(), raiz.winfo_screenheight()
    raiz.destroy()
    return tamano


# ------------------------------------------------------------------ ratones
class RatonReal:
    """Mueve el ratón de verdad usando la librería pynput."""

    def __init__(self):
        from pynput.mouse import Button, Controller

        self._raton = Controller()
        self._boton = Button

    def mover(self, x: int, y: int) -> None:
        self._raton.position = (x, y)

    def pulsar(self) -> None:
        self._raton.press(self._boton.left)

    def soltar(self) -> None:
        self._raton.release(self._boton.left)

    def clic_derecho(self) -> None:
        self._raton.click(self._boton.right)

    def scroll(self, cantidad: float) -> None:
        # cantidad > 0 sube, < 0 baja. 1.0 = una "muesca" de la rueda.
        self._raton.scroll(0, cantidad)


class RatonDePrueba:
    """Ratón falso que solo apunta lo que haría. Útil para pruebas."""

    def __init__(self):
        self.posicion = (0, 0)
        self.acciones: list[str] = []

    def mover(self, x, y):
        self.posicion = (x, y)

    def pulsar(self):
        self.acciones.append("pulsar")

    def soltar(self):
        self.acciones.append("soltar")

    def clic_derecho(self):
        self.acciones.append("clic_derecho")

    def scroll(self, cantidad):
        self.acciones.append(f"scroll {cantidad:+.2f}")


# ------------------------------------------------------------- controlador
@dataclass
class Ajustes:
    margen: float = 0.18             # parte del borde de la cámara que no se usa (0 a 0.5)
    suavizado_min: float = 0.12      # cuánto se mueve el cursor en movimientos pequeños (0 a 1)
    suavizado_max: float = 0.85      # ... y en movimientos rápidos
    velocidad_rapida: float = 60.0   # píxeles por frame a partir de los que no se suaviza
    pinza_entrar: float = 0.30       # distancia (relativa a la mano) para empezar la pinza
    pinza_salir: float = 0.45        # distancia para soltarla (mayor = no parpadea)
    frames_estable: int = 3          # frames seguidos que debe durar un gesto
    zona_muerta_scroll: float = 0.04 # cuánto mover la mano antes de que haga scroll
    ganancia_scroll: float = 10.0    # cuánto acelera el scroll al alejar la mano
    velocidad_scroll: float = 1.5    # muescas de rueda por frame como máximo


class ControladorRaton:
    """Recibe una Mano en cada frame y la convierte en acciones del ratón."""

    def __init__(self, ancho_pantalla: int, alto_pantalla: int, raton=None,
                 ajustes: Ajustes | None = None):
        self.ancho = ancho_pantalla
        self.alto = alto_pantalla
        self.raton = raton if raton is not None else RatonReal()
        self.aj = ajustes or Ajustes()

        self.cursor: tuple[float, float] | None = None  # posición suavizada
        self.pulsado = False          # botón izquierdo apretado (pinza)
        self.pinza_corazon = False    # pinza de clic derecho activa
        self.origen_scroll: float | None = None
        self.pausado = False          # pausa total (tecla P)
        self.estado = "sin mano"      # texto para mostrar en pantalla

        self._candidato = ""
        self._frames_candidato = 0
        self._modo = "mover"

    # ------------------------------------------------------------ utilidades
    def a_pantalla(self, x_norm: float, y_norm: float) -> tuple[float, float]:
        """Pasa un punto de la cámara (0..1) a la pantalla, usando solo
        el rectángulo central para que no haga falta llegar al borde."""
        m = self.aj.margen
        x = (x_norm - m) / (1 - 2 * m)
        y = (y_norm - m) / (1 - 2 * m)
        x = min(max(x, 0.0), 1.0)
        y = min(max(y, 0.0), 1.0)
        return x * (self.ancho - 1), y * (self.alto - 1)

    def _suavizar(self, objetivo: tuple[float, float]) -> tuple[int, int]:
        """Filtro adaptativo: movimientos pequeños muy suavizados (sin
        temblor) y movimientos grandes casi directos (sin retraso)."""
        if self.cursor is None:
            self.cursor = objetivo
        else:
            dx = objetivo[0] - self.cursor[0]
            dy = objetivo[1] - self.cursor[1]
            rapidez = min((dx * dx + dy * dy) ** 0.5 / self.aj.velocidad_rapida, 1.0)
            alfa = self.aj.suavizado_min + (self.aj.suavizado_max - self.aj.suavizado_min) * rapidez
            self.cursor = (self.cursor[0] + dx * alfa, self.cursor[1] + dy * alfa)
        return round(self.cursor[0]), round(self.cursor[1])

    def _gesto_estable(self, gesto: str) -> str:
        """Solo cambia de modo si el gesto se repite varios frames seguidos
        (evita clics fantasma por un frame mal detectado)."""
        if gesto == self._candidato:
            self._frames_candidato += 1
        else:
            self._candidato = gesto
            self._frames_candidato = 1
        if self._frames_candidato >= self.aj.frames_estable:
            self._modo = gesto
        return self._modo

    def _soltar_todo(self) -> None:
        if self.pulsado:
            self.raton.soltar()
            self.pulsado = False
        self.pinza_corazon = False
        self.origen_scroll = None

    # ------------------------------------------------------------ principal
    def alternar_pausa(self) -> None:
        self.pausado = not self.pausado
        if self.pausado:
            self._soltar_todo()

    def actualizar(self, mano: Mano | None) -> str:
        """Llamar una vez por frame. Devuelve el estado actual como texto."""
        if self.pausado:
            self.estado = "PAUSA (pulsa P)"
            return self.estado
        if mano is None:
            self._soltar_todo()
            self.cursor = None
            self._candidato, self._frames_candidato, self._modo = "", 0, "mover"
            self.estado = "sin mano"
            return self.estado

        # 1) Pinza izquierda con histéresis: entra cerca, sale más lejos.
        umbral = self.aj.pinza_salir if self.pulsado else self.aj.pinza_entrar
        pinza_izq = mano.pinza(INDICE, umbral)

        # 2) Elegimos qué "modo" quiere la mano.
        if pinza_izq:
            gesto = "pinza"
        elif mano.pinza(CORAZON, self.aj.pinza_entrar):
            gesto = "clic derecho"
        else:
            arriba = mano.dedos_arriba()[1:]
            if not any(arriba):
                gesto = "puño"
            elif arriba == [True, True, False, False]:
                gesto = "scroll"
            else:
                gesto = "mover"

        # La pinza izquierda reacciona al instante (los clics deben ser rápidos);
        # el resto de gestos tiene que mantenerse unos frames.
        modo = "pinza" if pinza_izq else self._gesto_estable(gesto)
        if pinza_izq:
            self._candidato, self._frames_candidato, self._modo = "pinza", 0, "pinza"

        # 3) Botón izquierdo.
        if modo == "pinza" and not self.pulsado:
            self.raton.pulsar()
            self.pulsado = True
        elif modo != "pinza" and self.pulsado:
            self.raton.soltar()
            self.pulsado = False

        # 4) Clic derecho: solo una vez por pinza.
        if modo == "clic derecho":
            if not self.pinza_corazon:
                self.raton.clic_derecho()
                self.pinza_corazon = True
        else:
            self.pinza_corazon = False

        # 5) Scroll tipo joystick: cuanto más lejos del punto inicial, más rápido.
        if modo == "scroll":
            y = mano.puntos_norm[CENTRO_PALMA][1]
            if self.origen_scroll is None:
                self.origen_scroll = y
            desplazamiento = self.origen_scroll - y  # positivo = mano más arriba
            zona = self.aj.zona_muerta_scroll
            if abs(desplazamiento) > zona:
                exceso = abs(desplazamiento) - zona
                cantidad = min(exceso * self.aj.ganancia_scroll, self.aj.velocidad_scroll)
                self.raton.scroll(cantidad if desplazamiento > 0 else -cantidad)
        else:
            self.origen_scroll = None

        # 6) Mover el cursor (en mover y al arrastrar con la pinza).
        if modo in ("mover", "pinza"):
            objetivo = self.a_pantalla(*mano.puntos_norm[NUDILLO_INDICE])
            self.raton.mover(*self._suavizar(objetivo))

        nombres = {
            "pinza": "ARRASTRANDO / CLIC",
            "clic derecho": "CLIC DERECHO",
            "scroll": "SCROLL",
            "puño": "QUIETO (puño)",
            "mover": "MOVER",
        }
        self.estado = nombres[modo]
        return self.estado
