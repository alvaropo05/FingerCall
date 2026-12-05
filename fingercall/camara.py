"""camara.py - Utilidades para abrir la webcam y escribir texto en la imagen."""

import platform

import cv2


def abrir_camara(indice: int = 0, ancho: int = 640, alto: int = 480) -> cv2.VideoCapture:
    # En Windows, CAP_DSHOW suele abrir la webcam mucho más rápido.
    if platform.system() == "Windows":
        camara = cv2.VideoCapture(indice, cv2.CAP_DSHOW)
    else:
        camara = cv2.VideoCapture(indice)
    camara.set(cv2.CAP_PROP_FRAME_WIDTH, ancho)
    camara.set(cv2.CAP_PROP_FRAME_HEIGHT, alto)
    if not camara.isOpened():
        raise SystemExit("No se pudo abrir la webcam. ¿La está usando otra aplicación?")
    return camara


def escribir(frame, texto, y, color=(255, 255, 255), x=10, escala=0.7):
    """Texto con borde negro para que se lea sobre cualquier fondo."""
    cv2.putText(frame, texto, (x, y), cv2.FONT_HERSHEY_SIMPLEX, escala, (0, 0, 0), 4)
    cv2.putText(frame, texto, (x, y), cv2.FONT_HERSHEY_SIMPLEX, escala, color, 2)
