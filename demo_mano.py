"""
demo_mano.py - Prueba el detector de manos con la webcam.

Ejecuta:  python demo_mano.py
Salir:    tecla Q o ESC
"""

import platform
import time

import cv2

from fingercall import HandTracker
from fingercall.hand_tracker import NOMBRES_DEDOS


def abrir_camara(indice: int = 0) -> cv2.VideoCapture:
    # En Windows, CAP_DSHOW suele abrir la webcam mucho más rápido.
    if platform.system() == "Windows":
        camara = cv2.VideoCapture(indice, cv2.CAP_DSHOW)
    else:
        camara = cv2.VideoCapture(indice)
    camara.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camara.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    if not camara.isOpened():
        raise SystemExit("No se pudo abrir la webcam. ¿La está usando otra aplicación?")
    return camara


def escribir(frame, texto, y, color=(255, 255, 255)):
    """Texto con borde negro para que se lea sobre cualquier fondo."""
    cv2.putText(frame, texto, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
    cv2.putText(frame, texto, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)


def main():
    camara = abrir_camara()
    anterior = time.monotonic()
    fps = 0.0

    with HandTracker(max_manos=2) as tracker:
        while True:
            ok, frame = camara.read()
            if not ok:
                print("No llegan imágenes de la webcam.")
                break

            frame = cv2.flip(frame, 1)  # efecto espejo
            manos = tracker.procesar(frame)

            for n, mano in enumerate(manos):
                tracker.dibujar(frame, mano)
                arriba = mano.dedos_arriba()
                levantados = ", ".join(nombre for nombre, si in zip(NOMBRES_DEDOS, arriba) if si)
                y = 30 + n * 60
                escribir(frame, f"Mano {mano.lado}: {mano.gesto()}", y, (0, 255, 255))
                escribir(frame, f"Dedos: {levantados or 'ninguno'}", y + 25)

                # Círculo en la yema del índice: será el "cursor" del paso 2.
                color = (0, 0, 255) if mano.pinza() else (255, 0, 255)
                cv2.circle(frame, mano.yema(), 12, color, -1)

            ahora = time.monotonic()
            fps = 0.9 * fps + 0.1 * (1 / max(ahora - anterior, 1e-6))
            anterior = ahora
            escribir(frame, f"FPS: {fps:.0f}", frame.shape[0] - 15)

            cv2.imshow("FingerCall - demo de la mano (Q para salir)", frame)
            if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                break

    camara.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
