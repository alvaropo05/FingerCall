"""
raton_gestos.py - Controla el ratón del ordenador con la mano.

Ejecuta:  python raton_gestos.py

Gestos:
  mover la mano            -> mueve el cursor
  pinza pulgar + índice    -> clic izquierdo (mantenla para arrastrar)
  pinza pulgar + corazón   -> clic derecho
  dos dedos arriba         -> scroll (sube o baja la mano)
  puño                     -> el cursor se queda quieto

Teclas (con la ventana de la cámara seleccionada):
  P        -> pausar / reanudar el control
  Q o ESC  -> salir
"""

import cv2

from fingercall import HandTracker
from fingercall.camara import abrir_camara, escribir
from fingercall.raton import ControladorRaton, tamano_pantalla

VENTANA = "FingerCall - raton (P pausa, Q salir)"
COLORES = {
    "MOVER": (0, 255, 0),
    "ARRASTRANDO / CLIC": (0, 0, 255),
    "CLIC DERECHO": (255, 0, 255),
    "SCROLL": (255, 200, 0),
    "QUIETO (puño)": (0, 200, 255),
}


def main():
    ancho, alto = tamano_pantalla()
    print(f"Pantalla: {ancho}x{alto}. Pulsa P para pausar y Q para salir.")
    camara = abrir_camara()
    controlador = ControladorRaton(ancho, alto)

    cv2.namedWindow(VENTANA, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(VENTANA, 400, 300)
    cv2.setWindowProperty(VENTANA, cv2.WND_PROP_TOPMOST, 1)  # siempre visible

    with HandTracker(max_manos=1) as tracker:
        try:
            while True:
                ok, frame = camara.read()
                if not ok:
                    print("No llegan imágenes de la webcam.")
                    break
                frame = cv2.flip(frame, 1)  # efecto espejo
                manos = tracker.procesar(frame)
                mano = manos[0] if manos else None
                estado = controlador.actualizar(mano)

                # Rectángulo = zona de la cámara que corresponde a toda la pantalla.
                h, w = frame.shape[:2]
                m = controlador.aj.margen
                cv2.rectangle(frame, (int(w * m), int(h * m)),
                              (int(w * (1 - m)), int(h * (1 - m))), (255, 255, 255), 1)
                color = COLORES.get(estado, (128, 128, 128))
                if mano:
                    tracker.dibujar(frame, mano, color)
                escribir(frame, estado, 35, color, escala=1.0)

                cv2.imshow(VENTANA, frame)
                tecla = cv2.waitKey(1) & 0xFF
                if tecla in (ord("q"), 27):
                    break
                if tecla == ord("p"):
                    controlador.alternar_pausa()
        finally:
            # Pase lo que pase, no dejamos el botón del ratón apretado.
            controlador.actualizar(None)
            camara.release()
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
