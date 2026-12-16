"""Plantillas de mensaje con variables entre corchetes: [nombre], [fecha]…

Las plantillas de fábrica se pueden editar; las ediciones se guardan en la
configuración local, nunca se pierden al actualizar la app.
"""
from __future__ import annotations

import re
from datetime import date

DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre")

VARIABLES = {
    "[nombre]": "Nombre de quien recibe el mensaje",
    "[paciente]": "Nombre del paciente (puede ser distinto: un hijo, por ejemplo)",
    "[fecha]": "Fecha de la cita, ej. «miércoles 16 de diciembre»",
    "[hora]": "Hora de la cita, ej. «10:30»",
    "[clinica]": "Nombre de tu clínica",
}

DE_FABRICA = {
    "recordatorio": (
        "Hola [nombre], te recordamos la cita de [paciente] en [clinica] el [fecha] a las [hora]. "
        "Si no puedes asistir, avísanos por aquí para reagendar. ¡Te esperamos!"
    ),
    "promocion": (
        "Hola [nombre], desde [clinica] te compartimos una promoción: [escribe aquí tu oferta]. "
        "Si prefieres no recibir más mensajes de este tipo, responde BAJA."
    ),
    "resultados": (
        "Hola [nombre], te enviamos los resultados de los estudios de [paciente]. "
        "Quedamos a tu disposición para cualquier duda en [clinica]."
    ),
    "libre": "Hola [nombre], ",
}

NOMBRES = {
    "recordatorio": "Recordatorio de cita",
    "promocion": "Promoción",
    "resultados": "Entrega de resultados",
    "libre": "Mensaje libre",
}

_VAR = re.compile(r"\[[^\[\]\n]{1,30}\]")


def texto_de(clave: str, propias: dict) -> str:
    return propias.get(clave) or DE_FABRICA[clave]


def fecha_legible(d: date) -> str:
    return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]}"


def renderizar(plantilla: str, **valores: str) -> str:
    """Reemplaza [clave] por su valor. Variables sin valor se dejan tal cual para que
    `variables_sin_resolver` las detecte antes de enviar."""
    salida = plantilla
    for clave, valor in valores.items():
        salida = salida.replace(f"[{clave}]", valor)
    return salida


def variables_sin_resolver(texto: str) -> list[str]:
    """Corchetes que quedaron en el mensaje final (variable desconocida o sin dato,
    o un «[escribe aquí…]» que el doctor olvidó llenar). Si hay alguno, NO se envía."""
    return sorted(set(_VAR.findall(texto)))


def primer_nombre(nombre_completo: str) -> str:
    partes = nombre_completo.strip().split()
    return partes[0].capitalize() if partes else ""
