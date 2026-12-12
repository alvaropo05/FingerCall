r"""
hilos.py - Lógica y sonido del juego "Hilos musicales".

La idea:
  1. CREAR una cuerda: haz la pinza (pulgar + índice) en un punto, arrastra
     y suelta. Entre los dos puntos queda tendido un hilo.
     Igual que en una guitarra, cuanto más corto es el hilo, más aguda es la nota.
  2. TOCAR: pasa la punta del índice a través del hilo. Cuanto más rápido
     lo cruzas, más fuerte suena.
  3. BORRAR: haz la pinza pulgar + corazón encima de un hilo.

El sonido de cuerda se fabrica con el algoritmo de Karplus-Strong:
se empieza con un trocito de ruido y se repite una y otra vez suavizándolo
(como una cuerda real, que pierde primero los agudos). La longitud del trocito
decide la nota. Así no hace falta ningún archivo de audio.
"""

from __future__ import annotations

import colorsys
import math
import threading
from dataclasses import dataclass, field

import numpy as np

from .hand_tracker import INDICE, CORAZON, PULGAR, Mano

FRECUENCIA_MUESTREO = 44100

# --- Notas -----------------------------------------------------------------
# Escala pentatónica (do, re, mi, sol, la): todas sus notas suenan bien juntas,
# así que da igual qué hilos toques a la vez.
_NOMBRES = {0: "Do", 2: "Re", 4: "Mi", 7: "Sol", 9: "La"}


def _crear_notas(octava_inicial: int = 3, octavas: int = 3) -> list[tuple[str, float]]:
    notas = []
    for octava in range(octava_inicial, octava_inicial + octavas):
        for semitono, nombre in _NOMBRES.items():
            midi = 12 * (octava + 1) + semitono
            notas.append((f"{nombre}{octava}", 440.0 * 2 ** ((midi - 69) / 12)))
    midi_final = 12 * (octava_inicial + octavas + 1)
    notas.append((f"Do{octava_inicial + octavas}", 440.0 * 2 ** ((midi_final - 69) / 12)))
    return notas


NOTAS = _crear_notas()  # 16 notas: de Do3 a Do6


@dataclass
class Ajustes:
    """Valores que puedes cambiar para ajustar el juego a tu gusto."""

    longitud_minima: int = 50       # px: hilos más cortos no se crean
    longitud_aguda: int = 80        # px: a esta longitud (o menos) suena la nota más aguda
    longitud_grave: int = 450       # px: a esta longitud (o más) suena la más grave
    max_cuerdas: int = 12
    frames_para_pinza: int = 2      # frames seguidos con pinza para empezar un hilo
    frames_para_soltar: int = 3     # frames seguidos sin pinza para terminarlo
    salto_maximo: int = 250         # px: movimientos más grandes son fallos del detector
    pausa_entre_toques: float = 0.12  # s: evita que un temblor toque dos veces
    distancia_borrar: int = 30      # px: lo cerca que hay que hacer la pinza para borrar
    dedos_que_tocan: tuple[int, ...] = (INDICE,)  # prueba (8, 12, 16, 20) para rasguear


# --- Geometría ---------------------------------------------------------------
Punto = tuple[float, float]


def _orientacion(a: Punto, b: Punto, c: Punto) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def cruza(p0: Punto, p1: Punto, a: Punto, b: Punto) -> bool:
    """True si el movimiento p0 -> p1 atraviesa el segmento a-b."""
    d1, d2 = _orientacion(a, b, p0), _orientacion(a, b, p1)
    d3, d4 = _orientacion(p0, p1, a), _orientacion(p0, p1, b)
    return d1 * d2 < 0 and d3 * d4 < 0


def distancia_a_segmento(p: Punto, a: Punto, b: Punto) -> float:
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    largo2 = dx * dx + dy * dy
    t = 0.0 if largo2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / largo2))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def nota_por_longitud(longitud: float, ajustes: Ajustes | None = None) -> int:
    """Índice en NOTAS: hilo largo = grave, hilo corto = agudo."""
    aj = ajustes or Ajustes()
    t = (longitud - aj.longitud_aguda) / (aj.longitud_grave - aj.longitud_aguda)
    t = max(0.0, min(1.0, t))
    return round((1 - t) * (len(NOTAS) - 1))


def color_de_nota(indice: int) -> tuple[int, int, int]:
    """Color BGR (para OpenCV): de rojo (grave) a violeta (agudo)."""
    r, g, b = colorsys.hsv_to_rgb(0.8 * indice / (len(NOTAS) - 1), 0.75, 1.0)
    return int(b * 255), int(g * 255), int(r * 255)


# --- Sonido ------------------------------------------------------------------
def sintetizar_cuerda(frecuencia: float, duracion: float = 3.0,
                      muestreo: int = FRECUENCIA_MUESTREO, semilla: int = 0) -> np.ndarray:
    """Sonido de cuerda pulsada (Karplus-Strong) como array float32 entre -1 y 1."""
    periodo = max(2, int(muestreo / frecuencia))
    # El filtro añade medio periodo de retraso: esta es la nota que sale de verdad.
    frecuencia_real = muestreo / (periodo + 0.5)
    total = int(muestreo * duracion * frecuencia / frecuencia_real) + periodo + 2

    rng = np.random.default_rng(semilla)
    y = np.zeros(total)
    y[: periodo + 1] = rng.uniform(-1, 1, periodo + 1)
    y[: periodo + 1] -= y[: periodo + 1].mean()

    # Pérdida por vuelta para que el sonido caiga 60 dB en `duracion` segundos.
    perdida = 10 ** (-3 / (duracion * frecuencia_real))
    # Cada muestra depende de las de hace un periodo, así que se puede
    # calcular un periodo entero de golpe con numpy.
    for inicio in range(periodo + 1, total, periodo):
        fin = min(inicio + periodo, total)
        y[inicio:fin] = perdida * 0.5 * (y[inicio - periodo:fin - periodo]
                                         + y[inicio - periodo - 1:fin - periodo - 1])

    # Reajustamos la velocidad para que suene la nota exacta.
    posiciones = np.arange(0, total - 1, frecuencia / frecuencia_real)
    sonido = np.interp(posiciones, np.arange(total), y)[: int(muestreo * duracion)]

    sonido /= max(np.abs(sonido).max(), 1e-9)
    ataque = min(len(sonido), int(0.003 * muestreo))
    sonido[:ataque] *= np.linspace(0, 1, ataque)
    sonido[-ataque:] *= np.linspace(1, 0, ataque)
    return (0.6 * sonido).astype(np.float32)


class Mezclador:
    """Reproduce varios sonidos a la vez por los altavoces.

    Si `sounddevice` no está instalado o no hay salida de audio,
    el juego sigue funcionando, solo que en silencio.
    """

    def __init__(self, muestreo: int = FRECUENCIA_MUESTREO):
        self._voces: dict[object, list] = {}  # clave -> [sonido, posición, volumen]
        self._lock = threading.Lock()
        self._stream = None
        self.error = ""
        try:
            import sounddevice as sd

            self._stream = sd.OutputStream(samplerate=muestreo, channels=1, dtype="float32",
                                           blocksize=256, latency="low", callback=self._rellenar)
            self._stream.start()
        except Exception as e:  # noqa: BLE001 - cualquier fallo de audio = modo silencio
            self.error = str(e) or type(e).__name__
            self._stream = None

    @property
    def activo(self) -> bool:
        return self._stream is not None

    def tocar(self, sonido: np.ndarray, volumen: float, clave: object) -> None:
        """Empieza un sonido. Si la misma clave ya sonaba, se corta (como una cuerda real)."""
        with self._lock:
            self._voces[clave] = [sonido, 0, volumen]

    def _rellenar(self, salida, frames, _tiempo, _estado) -> None:
        mezcla = np.zeros(frames, dtype=np.float32)
        with self._lock:
            for clave, voz in list(self._voces.items()):
                sonido, pos, volumen = voz
                trozo = sonido[pos:pos + frames]
                mezcla[: len(trozo)] += volumen * trozo
                voz[1] = pos + frames
                if voz[1] >= len(sonido):
                    del self._voces[clave]
        salida[:, 0] = np.tanh(mezcla)  # tanh: evita que sature si suenan muchas

    def cerrar(self) -> None:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()


# --- Juego -------------------------------------------------------------------
@dataclass(eq=False)
class Cuerda:
    a: tuple[int, int]
    b: tuple[int, int]
    nota: int
    ultimo_toque: float = -math.inf
    fuerza: float = 0.0
    punto_toque: float = 0.5  # 0..1: dónde se tocó (para dibujar la vibración)

    @property
    def longitud(self) -> float:
        return math.dist(self.a, self.b)

    @property
    def nombre(self) -> str:
        return NOTAS[self.nota][0]

    @property
    def frecuencia(self) -> float:
        return NOTAS[self.nota][1]

    def vibracion(self, ahora: float) -> float:
        """Cuánto vibra ahora (0 = quieta)."""
        return self.fuerza * math.exp(-4 * (ahora - self.ultimo_toque))


@dataclass
class _EstadoMano:
    yemas: dict[int, tuple[int, int]] = field(default_factory=dict)
    frames_pinza: int = 0
    frames_sin_pinza: int = 0
    creando_desde: tuple[int, int] | None = None
    punto_pinza: tuple[int, int] = (0, 0)
    frames_borrar: int = 0


def _punto_pinza(mano: Mano, dedo: int = INDICE) -> tuple[int, int]:
    (x1, y1), (x2, y2) = mano.yema(PULGAR), mano.yema(dedo)
    return (x1 + x2) // 2, (y1 + y2) // 2


class JuegoHilos:
    """Guarda los hilos y decide qué pasa en cada frame.

    `actualizar` devuelve una lista de eventos para que quien la llame
    haga sonar las notas y dibuje:
        ("crear", cuerda) | ("tocar", cuerda) | ("borrar", cuerda)
    """

    def __init__(self, ajustes: Ajustes | None = None):
        self.ajustes = ajustes or Ajustes()
        self.cuerdas: list[Cuerda] = []
        self._manos: dict[str, _EstadoMano] = {}

    # --------------------------------------------------------------- consultas
    def hilos_en_construccion(self) -> list[tuple[tuple[int, int], tuple[int, int], int]]:
        """(inicio, punto actual, nota) de los hilos que se están tendiendo ahora."""
        return [(e.creando_desde, e.punto_pinza,
                 nota_por_longitud(math.dist(e.creando_desde, e.punto_pinza), self.ajustes))
                for e in self._manos.values() if e.creando_desde is not None]

    # ---------------------------------------------------------------- acciones
    def deshacer(self) -> None:
        if self.cuerdas:
            self.cuerdas.pop()

    def borrar_todo(self) -> None:
        self.cuerdas.clear()

    def actualizar(self, manos: list[Mano], ahora: float) -> list[tuple[str, Cuerda]]:
        eventos: list[tuple[str, Cuerda]] = []
        vistas = set()
        for mano in manos:
            # Si salen dos manos con el mismo lado (pasa a veces), la segunda
            # recibe otra clave para no mezclar sus movimientos.
            clave = mano.lado if mano.lado not in vistas else mano.lado + "2"
            vistas.add(clave)
            estado = self._manos.setdefault(clave, _EstadoMano())
            eventos += self._actualizar_mano(mano, estado, ahora)

        # Manos que han desaparecido: si estaban tendiendo un hilo, se termina.
        for clave in list(self._manos):
            if clave not in vistas:
                estado = self._manos.pop(clave)
                if estado.creando_desde is not None:
                    eventos += self._terminar_hilo(estado)
        return eventos

    def _actualizar_mano(self, mano: Mano, e: _EstadoMano, ahora: float):
        aj = self.ajustes
        eventos = []
        pinza = mano.pinza(INDICE)

        # --- Crear hilos con la pinza --------------------------------------
        if pinza:
            e.frames_pinza += 1
            e.frames_sin_pinza = 0
            e.punto_pinza = _punto_pinza(mano)
            if e.creando_desde is None and e.frames_pinza >= aj.frames_para_pinza:
                e.creando_desde = e.punto_pinza
        else:
            e.frames_pinza = 0
            e.frames_sin_pinza += 1
            if e.creando_desde is not None and e.frames_sin_pinza >= aj.frames_para_soltar:
                eventos += self._terminar_hilo(e)

        # --- Borrar con la pinza del corazón -------------------------------
        if mano.pinza(CORAZON):
            e.frames_borrar += 1
            if e.frames_borrar == 3 and self.cuerdas:  # solo una vez por pinza
                punto = _punto_pinza(mano, CORAZON)
                cerca = min(self.cuerdas, key=lambda c: distancia_a_segmento(punto, c.a, c.b))
                if distancia_a_segmento(punto, cerca.a, cerca.b) <= aj.distancia_borrar:
                    self.cuerdas.remove(cerca)
                    eventos.append(("borrar", cerca))
        else:
            e.frames_borrar = 0

        # --- Tocar: la yema atraviesa un hilo -------------------------------
        tocando = e.creando_desde is None and not pinza and e.frames_borrar == 0
        for dedo in aj.dedos_que_tocan:
            ahora_pos = mano.yema(dedo)
            antes = e.yemas.get(dedo)
            e.yemas[dedo] = ahora_pos
            if not tocando or antes is None:
                continue
            salto = math.dist(antes, ahora_pos)
            if salto > aj.salto_maximo:
                continue
            for cuerda in self.cuerdas:
                if (ahora - cuerda.ultimo_toque >= aj.pausa_entre_toques
                        and cruza(antes, ahora_pos, cuerda.a, cuerda.b)):
                    cuerda.ultimo_toque = ahora
                    cuerda.fuerza = max(0.25, min(1.0, salto / 50))
                    cuerda.punto_toque = self._donde(ahora_pos, cuerda)
                    eventos.append(("tocar", cuerda))
        return eventos

    @staticmethod
    def _donde(p: tuple[int, int], cuerda: Cuerda) -> float:
        (ax, ay), (bx, by) = cuerda.a, cuerda.b
        largo2 = max((bx - ax) ** 2 + (by - ay) ** 2, 1)
        return max(0.05, min(0.95, ((p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay)) / largo2))

    def _terminar_hilo(self, e: _EstadoMano) -> list[tuple[str, Cuerda]]:
        inicio, fin = e.creando_desde, e.punto_pinza
        e.creando_desde = None
        e.yemas.clear()  # que soltar la pinza no toque el hilo recién creado
        longitud = math.dist(inicio, fin)
        if longitud < self.ajustes.longitud_minima:
            return []
        if len(self.cuerdas) >= self.ajustes.max_cuerdas:
            self.cuerdas.pop(0)  # se va el hilo más antiguo
        cuerda = Cuerda(inicio, fin, nota_por_longitud(longitud, self.ajustes))
        self.cuerdas.append(cuerda)
        return [("crear", cuerda)]
