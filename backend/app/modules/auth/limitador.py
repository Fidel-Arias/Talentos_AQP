"""Rate limiting simple en memoria (ventana deslizante).

Suficiente para un solo proceso de la API. Si se escala a varios workers o
réplicas, cada uno lleva su propia cuenta: habría que moverlo a Redis o a la BD.
"""

import threading
import time
from collections import deque

from app.core.errors import DemasiadosIntentos


class LimitadorIntentos:
    def __init__(self, maximo: int, ventana_segundos: float) -> None:
        self.maximo = maximo
        self.ventana = ventana_segundos
        self._intentos: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def registrar(self, clave: str) -> None:
        """Cuenta un intento. Lanza ``DemasiadosIntentos`` si se superó el máximo."""
        ahora = time.monotonic()
        with self._lock:
            if len(self._intentos) > 10_000:
                self._purgar(ahora)
            intentos = self._intentos.setdefault(clave, deque())
            while intentos and ahora - intentos[0] >= self.ventana:
                intentos.popleft()
            if len(intentos) >= self.maximo:
                raise DemasiadosIntentos()
            intentos.append(ahora)

    def reiniciar(self) -> None:
        with self._lock:
            self._intentos.clear()

    def _purgar(self, ahora: float) -> None:
        vencidas = [c for c, d in self._intentos.items() if not d or ahora - d[-1] >= self.ventana]
        for clave in vencidas:
            del self._intentos[clave]


# Login: 5 intentos por minuto por IP + correo.
limitador_login = LimitadorIntentos(maximo=5, ventana_segundos=60)
