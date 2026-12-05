# FingerCall

Controla el ordenador y juega con las manos usando la webcam y Python.

## Estado

- [x] **Paso 1:** detección de la mano (`fingercall/hand_tracker.py`) y una demo.
- [ ] **Paso 2:** controlar el ratón con gestos.
- [ ] **Paso 3:** juego de cortar fruta.
- [ ] **Paso 4:** menú para elegir modo y juegos.

## Instalación (Windows)

Necesitas Python 3.10 o más nuevo (de [python.org](https://www.python.org/downloads/)).
Abre una terminal en la carpeta del proyecto y ejecuta:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Probar la detección de la mano

```powershell
python demo_mano.py
```

La primera vez descarga el modelo de manos (unos 8 MB) en la carpeta `models/`.
Verás tu mano con su esqueleto dibujado, el gesto que haces y qué dedos tienes
levantados. El círculo morado en el índice se pone rojo cuando haces una pinza
con el pulgar. Sal con **Q** o **ESC**.

Gestos que reconoce: `puño`, `mano abierta`, `índice`, `dos dedos`,
`pulgar arriba`, `pinza` (pulgar + índice) y `pinza corazón` (pulgar + corazón).

## Usar el detector en tu propio código

```python
import cv2
from fingercall import HandTracker

camara = cv2.VideoCapture(0)
with HandTracker() as tracker:
    ok, frame = camara.read()
    frame = cv2.flip(frame, 1)          # efecto espejo
    for mano in tracker.procesar(frame):
        print(mano.gesto())             # "pinza", "puño", ...
        print(mano.dedos_arriba())      # [pulgar, índice, corazón, anular, meñique]
        print(mano.yema())              # (x, y) de la punta del índice
```
