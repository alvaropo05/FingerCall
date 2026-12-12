"""
hilos_musicales.py - Tiende hilos en el aire con la mano y tócalos.

Ejecuta:  python hilos_musicales.py

Cómo se juega:
  - CREAR un hilo: haz la pinza (pulgar + índice), arrastra y suelta.
    Hilo largo = nota grave, hilo corto = nota aguda.
  - TOCAR: pasa la punta del índice a través de un hilo. Más rápido = más fuerte.
  - BORRAR un hilo: pinza pulgar + corazón encima de él.

Teclas:  Z deshacer el último hilo · C borrar todos · Q o ESC salir
"""

import math
import threading
import time

import cv2
import numpy as np

from fingercall import HandTracker
from fingercall.camara import abrir_camara, escribir
from fingercall.hilos import NOTAS, JuegoHilos, Mezclador, color_de_nota, sintetizar_cuerda

PUNTOS_POR_HILO = 24


class Sonidos:
    """Fabrica los sonidos de las 16 notas en segundo plano para no retrasar la cámara."""

    def __init__(self):
        self._cache: dict[int, np.ndarray] = {}
        threading.Thread(target=self._preparar, daemon=True).start()

    def _preparar(self):
        for i in range(len(NOTAS)):
            self.sonido(i)

    def sonido(self, nota: int) -> np.ndarray:
        if nota not in self._cache:
            self._cache[nota] = sintetizar_cuerda(NOTAS[nota][1], semilla=nota)
        return self._cache[nota]


def dibujar_hilo(frame, cuerda, ahora):
    color = color_de_nota(cuerda.nota)
    (ax, ay), (bx, by) = cuerda.a, cuerda.b
    largo = max(math.dist(cuerda.a, cuerda.b), 1)
    nx, ny = -(by - ay) / largo, (bx - ax) / largo  # dirección perpendicular

    vibra = cuerda.vibracion(ahora)
    oscila = math.cos(2 * math.pi * (6 + cuerda.nota) * (ahora - cuerda.ultimo_toque))
    p = cuerda.punto_toque
    puntos = []
    for i in range(PUNTOS_POR_HILO + 1):
        t = i / PUNTOS_POR_HILO
        forma = t / p if t < p else (1 - t) / (1 - p)  # triángulo con el pico donde se tocó
        d = 16 * vibra * oscila * forma
        puntos.append((int(ax + (bx - ax) * t + nx * d), int(ay + (by - ay) * t + ny * d)))
    puntos = np.array(puntos, np.int32)

    oscuro = tuple(int(c * 0.45) for c in color)
    cv2.polylines(frame, [puntos], False, oscuro, 6 + int(6 * vibra), cv2.LINE_AA)  # brillo
    cv2.polylines(frame, [puntos], False, color, 2, cv2.LINE_AA)
    for extremo in (cuerda.a, cuerda.b):
        cv2.circle(frame, extremo, 6, color, -1, cv2.LINE_AA)
        cv2.circle(frame, extremo, 6, (255, 255, 255), 1, cv2.LINE_AA)
    medio = ((ax + bx) // 2 + int(nx * 18), (ay + by) // 2 + int(ny * 18))
    escribir(frame, cuerda.nombre, medio[1], color, x=medio[0] - 15, escala=0.5)


def main():
    camara = abrir_camara()
    juego = JuegoHilos()
    sonidos = Sonidos()
    mezclador = Mezclador()
    if not mezclador.activo:
        print(f"Sin sonido ({mezclador.error}). Prueba:  pip install sounddevice")

    with HandTracker(max_manos=2) as tracker:
        while True:
            ok, frame = camara.read()
            if not ok:
                print("No llegan imágenes de la webcam.")
                break

            frame = cv2.flip(frame, 1)  # efecto espejo
            manos = tracker.procesar(frame)
            ahora = time.monotonic()

            for tipo, cuerda in juego.actualizar(manos, ahora):
                if tipo == "tocar":
                    mezclador.tocar(sonidos.sonido(cuerda.nota), cuerda.fuerza, id(cuerda))
                elif tipo == "crear":  # al crearlo suena flojito para saber su nota
                    cuerda.ultimo_toque, cuerda.fuerza = ahora, 0.3
                    mezclador.tocar(sonidos.sonido(cuerda.nota), 0.3, id(cuerda))

            # Oscurecemos la cámara para que los hilos brillen más.
            frame = cv2.convertScaleAbs(frame, alpha=0.5)

            for cuerda in juego.cuerdas:
                dibujar_hilo(frame, cuerda, ahora)

            for inicio, actual, nota in juego.hilos_en_construccion():
                color = color_de_nota(nota)
                cv2.line(frame, inicio, actual, color, 2, cv2.LINE_AA)
                cv2.circle(frame, inicio, 6, color, -1, cv2.LINE_AA)
                escribir(frame, NOTAS[nota][0], actual[1] - 15, color, x=actual[0] + 10, escala=0.6)

            for mano in manos:
                tracker.dibujar(frame, mano, (90, 90, 90))
                color = (0, 0, 255) if mano.pinza() else (255, 255, 255)
                cv2.circle(frame, mano.yema(), 9, color, -1, cv2.LINE_AA)

            alto = frame.shape[0]
            escribir(frame, f"Hilos: {len(juego.cuerdas)}", 28, (0, 255, 255))
            if not mezclador.activo:
                escribir(frame, "SIN SONIDO: pip install sounddevice", 55, (0, 0, 255), escala=0.55)
            escribir(frame, "Pinza y arrastra: crear hilo | Cruza con el indice: tocar",
                     alto - 38, escala=0.45)
            escribir(frame, "Pinza pulgar+corazon encima: borrar | Z deshacer  C borrar todo  Q salir",
                     alto - 15, escala=0.45)

            cv2.imshow("FingerCall - Hilos musicales (Q para salir)", frame)
            tecla = cv2.waitKey(1) & 0xFF
            if tecla in (ord("q"), 27):
                break
            if tecla == ord("z"):
                juego.deshacer()
            elif tecla == ord("c"):
                juego.borrar_todo()

    mezclador.cerrar()
    camara.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
