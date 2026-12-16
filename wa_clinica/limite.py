"""Tope diario de mensajes desde ESTE equipo (contador local, día calendario).

WhatsApp no publica un límite; enviar muchos mensajes seguidos a gente que no
te tiene guardado es lo que dispara bloqueos. El tope es una protección para el
número del consultorio, no una cuota técnica. El conteo se guarda en la carpeta
de datos y se reinicia solo a medianoche (hora de la computadora).
"""
from __future__ import annotations

import json
from datetime import date

from .config import carpeta_datos


class LimiteAlcanzado(RuntimeError):
    pass


def _ruta():
    return carpeta_datos() / "conteo.json"


def enviados_hoy(hoy: "date | None" = None) -> int:
    hoy = (hoy or date.today()).isoformat()
    try:
        datos = json.loads(_ruta().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    return int(datos.get(hoy, 0)) if isinstance(datos, dict) else 0


def sumar(n: int = 1, hoy: "date | None" = None) -> int:
    hoy_s = (hoy or date.today()).isoformat()
    total = enviados_hoy(hoy) + n
    _ruta().write_text(json.dumps({hoy_s: total}), encoding="utf-8")  # solo guarda hoy: no crece
    return total


def disponibles(tope: int, hoy: "date | None" = None) -> int:
    return max(0, tope - enviados_hoy(hoy))


def verificar(tope: int, hoy: "date | None" = None) -> None:
    if disponibles(tope, hoy) <= 0:
        raise LimiteAlcanzado(f"Ya se enviaron los {tope} mensajes de hoy. Mañana se reinicia el conteo.")
