r"""
hand_tracker.py - Detección de la mano con la webcam.

Este módulo es la base de todo FingerCall: el control del ratón y los
juegos lo usan para saber dónde está la mano y qué gesto hace.

Cómo funciona, en resumen:
  1. Recibimos una imagen de la webcam (un "frame" de OpenCV, en BGR).
  2. MediaPipe busca la mano y nos da 21 puntos ("landmarks"):
     la muñeca y 4 puntos por cada dedo.
  3. Con esos puntos calculamos qué dedos están levantados, si hay
     una "pinza" (dos yemas tocándose) y qué gesto se está haciendo.

Mapa de los 21 puntos de MediaPipe:

        8   12  16  20       <- yemas (puntas) de los dedos
        |   |   |   |
        7   11  15  19
        |   |   |   |
    4   6   10  14  18
    |   |   |   |   |
    3   5---9---13--17       <- nudillos
     \  |           /
      2 |          /
       \|         /
        1        /
         \      /
          --0---             <- muñeca
"""

from __future__ import annotations

import math
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python import vision

# --- Nombres de los puntos que más vamos a usar -------------------------
MUNECA = 0
PULGAR, INDICE, CORAZON, ANULAR, MENIQUE = 4, 8, 12, 16, 20
YEMAS = (PULGAR, INDICE, CORAZON, ANULAR, MENIQUE)
NOMBRES_DEDOS = ("pulgar", "índice", "corazón", "anular", "meñique")

# --- Modelo de MediaPipe -------------------------------------------------
# El modelo (~8 MB) se descarga solo la primera vez y se guarda en models/.
URL_MODELO = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/latest/hand_landmarker.task"
)
RUTA_MODELO = Path(__file__).resolve().parent.parent / "models" / "hand_landmarker.task"


def descargar_modelo(ruta: Path = RUTA_MODELO) -> Path:
    """Descarga el modelo de manos si todavía no está en disco."""
    if not ruta.exists():
        ruta.parent.mkdir(parents=True, exist_ok=True)
        print(f"Descargando el modelo de manos en {ruta} ...")
        temporal = ruta.with_suffix(".descargando")
        urllib.request.urlretrieve(URL_MODELO, temporal)
        temporal.replace(ruta)
        print("Modelo descargado.")
    return ruta


def _distancia(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


@dataclass
class Mano:
    """Una mano detectada en un frame.

    puntos       -> 21 puntos (x, y) en píxeles de la imagen.
    puntos_norm  -> los mismos puntos en coordenadas de 0 a 1
                    (útil para pasar a la pantalla en el control del ratón).
    lado         -> "Izquierda" o "Derecha" (la mano real de la persona,
                    suponiendo que la imagen se ha volteado como un espejo).
    """

    puntos: list[tuple[int, int]]
    puntos_norm: list[tuple[float, float]]
    lado: str

    # ---------------------------------------------------------------- medidas
    @property
    def tamano(self) -> float:
        """Tamaño de la mano: distancia de la muñeca al nudillo del corazón.

        Lo usamos para que los umbrales funcionen igual si la mano está
        cerca o lejos de la cámara.
        """
        return max(_distancia(self.puntos_norm[MUNECA], self.puntos_norm[9]), 1e-6)

    def distancia(self, a: int, b: int) -> float:
        """Distancia entre dos puntos, relativa al tamaño de la mano."""
        return _distancia(self.puntos_norm[a], self.puntos_norm[b]) / self.tamano

    # ------------------------------------------------------------------ dedos
    def dedos_arriba(self) -> list[bool]:
        """Devuelve [pulgar, índice, corazón, anular, meñique] (True = levantado).

        Para los 4 dedos largos: el dedo está estirado si la yema está más
        lejos de la muñeca que la articulación del medio. Así funciona
        aunque la mano esté girada o inclinada.

        Para el pulgar: está abierto si la yema se aleja de la base del
        meñique más que su articulación anterior.
        """
        p = self.puntos_norm
        pulgar = _distancia(p[4], p[17]) > _distancia(p[3], p[17]) * 1.1
        resto = [_distancia(p[yema], p[MUNECA]) > _distancia(p[yema - 2], p[MUNECA])
                 for yema in (INDICE, CORAZON, ANULAR, MENIQUE)]
        return [pulgar, *resto]

    def pinza(self, dedo: int = INDICE, umbral: float = 0.35) -> bool:
        """True si la yema del pulgar toca la yema de `dedo` (por defecto el índice).

        El dedo no puede estar recogido dentro del puño: si no, al señalar
        con el índice el pulgar apoyado sobre el corazón contaría como pinza.

        Además, el dedo tiene que ser el más cercano al pulgar: el índice y el
        corazón están muy juntos y si no, al tocar uno contarían los dos.
        """
        p = self.puntos_norm
        recogido = _distancia(p[dedo], p[MUNECA]) < _distancia(p[dedo - 3], p[MUNECA])
        distancia = self.distancia(PULGAR, dedo)
        mas_cercano = all(distancia <= self.distancia(PULGAR, otro) for otro in YEMAS[1:])
        return not recogido and mas_cercano and distancia < umbral

    def gesto(self) -> str:
        """Nombre sencillo del gesto que se está haciendo."""
        if self.pinza(INDICE):
            return "pinza"
        if self.pinza(CORAZON):
            return "pinza corazón"
        arriba = self.dedos_arriba()
        largos = arriba[1:]
        if not any(largos):
            return "pulgar arriba" if arriba[0] else "puño"
        if all(largos):
            return "mano abierta"
        if largos == [True, False, False, False]:
            return "índice"
        if largos == [True, True, False, False]:
            return "dos dedos"
        return f"{sum(arriba)} dedos"

    def yema(self, dedo: int = INDICE) -> tuple[int, int]:
        """Posición (x, y) en píxeles de la yema de un dedo."""
        return self.puntos[dedo]


class HandTracker:
    """Detecta manos en los frames de la webcam.

    Uso típico:

        with HandTracker() as tracker:
            manos = tracker.procesar(frame)
            for mano in manos:
                print(mano.gesto())
    """

    def __init__(self, max_manos: int = 1, confianza: float = 0.6):
        opciones = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(descargar_modelo())),
            # VIDEO: MediaPipe aprovecha el frame anterior para seguir la mano
            # (más rápido y estable que buscarla desde cero en cada imagen).
            running_mode=vision.RunningMode.VIDEO,
            num_hands=max_manos,
            min_hand_detection_confidence=confianza,
            min_hand_presence_confidence=confianza,
            min_tracking_confidence=confianza,
        )
        self._detector = vision.HandLandmarker.create_from_options(opciones)
        self._inicio = time.monotonic()
        self._ultimo_ms = -1

    def procesar(self, frame_bgr) -> list[Mano]:
        """Busca manos en un frame BGR de OpenCV y devuelve una lista de Mano.

        Consejo: voltea el frame antes (cv2.flip(frame, 1)) para que se vea
        como un espejo; así "derecha" e "izquierda" salen bien.
        """
        alto, ancho = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        # En modo VIDEO cada frame necesita un instante (ms) mayor que el anterior.
        ms = int((time.monotonic() - self._inicio) * 1000)
        ms = max(ms, self._ultimo_ms + 1)
        self._ultimo_ms = ms

        resultado = self._detector.detect_for_video(imagen, ms)

        manos = []
        for puntos, lateralidad in zip(resultado.hand_landmarks, resultado.handedness):
            norm = [(p.x, p.y) for p in puntos]
            pixeles = [(int(x * ancho), int(y * alto)) for x, y in norm]
            lado = "Izquierda" if lateralidad[0].category_name == "Left" else "Derecha"
            manos.append(Mano(pixeles, norm, lado))
        return manos

    @staticmethod
    def dibujar(frame_bgr, mano: Mano, color=(0, 255, 0)) -> None:
        """Dibuja el esqueleto de la mano encima del frame."""
        for conexion in vision.HandLandmarksConnections.HAND_CONNECTIONS:
            cv2.line(frame_bgr, mano.puntos[conexion.start], mano.puntos[conexion.end], color, 2)
        for i, punto in enumerate(mano.puntos):
            radio = 7 if i in YEMAS else 4
            cv2.circle(frame_bgr, punto, radio, (255, 255, 255), -1)
            cv2.circle(frame_bgr, punto, radio, color, 1)

    def cerrar(self) -> None:
        self._detector.close()

    # Permite usar "with HandTracker() as tracker:" y que se cierre solo.
    def __enter__(self) -> "HandTracker":
        return self

    def __exit__(self, *_exc) -> None:
        self.cerrar()
