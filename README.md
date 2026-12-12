# FingerCall

Controla el ordenador y juega con las manos usando la webcam y Python.

## Estado

- [x] **Paso 1:** detección de la mano (`fingercall/hand_tracker.py`) y una demo.
- [x] **Paso 2:** controlar el ratón con gestos (`raton_gestos.py`).
- [x] **Minijuego:** hilos musicales (`hilos_musicales.py`).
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

## Controlar el ratón con la mano

```powershell
python raton_gestos.py
```

| Gesto | Qué hace |
|---|---|
| Mover la mano | Mueve el cursor |
| Pinza pulgar + índice | Clic izquierdo. Mantenla para arrastrar; dos pinzas rápidas = doble clic |
| Pinza pulgar + corazón | Clic derecho |
| Índice y corazón levantados | Scroll: sube o baja la mano desde donde empezaste, como un joystick |
| Puño | El cursor se queda quieto |

Con la ventanita de la cámara seleccionada: **P** pausa o reanuda el control y
**Q** o **ESC** cierra el programa.

Consejos:
- El rectángulo blanco de la ventana es "toda tu pantalla": no hace falta
  llevar la mano hasta el borde de la cámara.
- El cursor sigue el nudillo del índice, no la punta, para que no se mueva
  al hacer la pinza.
- Si va muy lento, muy rápido o tiembla, cambia los valores de la clase
  `Ajustes` en `fingercall/raton.py` (están todos explicados).

## Hilos musicales

```powershell
python hilos_musicales.py
```

Tiende hilos en el aire con la mano y tócalos como un arpa.

| Gesto | Qué hace |
|---|---|
| Pinza pulgar + índice, arrastrar y soltar | Crea un hilo entre los dos puntos |
| Pasar la punta del índice a través de un hilo | Lo toca (más rápido = más fuerte) |
| Pinza pulgar + corazón encima de un hilo | Lo borra |

Cuanto más largo es el hilo, más grave suena. Las notas son de la escala
pentatónica, así que cualquier combinación suena bien. Puedes usar las dos manos.
Teclas: **Z** deshace el último hilo, **C** los borra todos, **Q** o **ESC** sale.

Para tocar con todos los dedos (rasguear), cambia `dedos_que_tocan` en la clase
`Ajustes` de `fingercall/hilos.py` a `(8, 12, 16, 20)`.

## Pruebas

```powershell
pip install pytest
python -m pytest tests
```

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
