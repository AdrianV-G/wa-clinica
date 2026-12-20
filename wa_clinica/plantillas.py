"""Plantillas de mensaje con variables entre corchetes: [nombre], [fecha]…

Las plantillas de fábrica se pueden editar; las ediciones se guardan en la
configuración local, nunca se pierden al actualizar la app.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from urllib.parse import urlencode

DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre")

VARIABLES = {
    "[nombre]": "Nombre de quien recibe el mensaje",
    "[paciente]": "Nombre del paciente (puede ser distinto: un hijo, por ejemplo)",
    "[fecha]": "Fecha de la cita, ej. «miércoles 16 de diciembre»",
    "[hora]": "Hora de la cita, ej. «10:30»",
    "[clinica]": "Nombre de tu clínica",
    "[direccion]": "Dirección del consultorio",
    "[link_ubicacion]": "Enlace del mapa del consultorio",
    "[link_calendario]": "Enlace para agregar la cita a Google Calendar (solo recordatorios)",
}

# Datos que un consultorio puede no tener: si faltan, se quita su párrafo del mensaje.
OPCIONALES = ("direccion", "link_ubicacion", "link_calendario")

DE_FABRICA = {
    "recordatorio": (
        "Hola [nombre],\n\n"
        "La cita de [paciente] en [clinica] quedó agendada el [fecha] a las [hora].\n\n"
        "Te envío la ubicación:\n[direccion]\n[link_ubicacion]\n\n"
        "📅 Presiona aquí para agregar la cita a tu calendario:\n[link_calendario]\n\n"
        "Para reagendar o cualquier duda, responde a este mensaje. ¡Te esperamos!"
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

# Textos de fábrica de versiones anteriores: la app los guardaba como «propios» al cargar la
# lista, así que se ignoran para que quien no los editó reciba el texto nuevo.
ANTERIORES = {
    "recordatorio": (
        "Hola [nombre], te recordamos la cita de [paciente] en [clinica] el [fecha] a las [hora]. "
        "Si no puedes asistir, avísanos por aquí para reagendar. ¡Te esperamos!",
    ),
}

ZONA_HORARIA = "America/Mexico_City"

_VAR = re.compile(r"\[[^\[\]\n]{1,30}\]")


def texto_de(clave: str, propias: dict) -> str:
    propia = propias.get(clave)
    if not propia or propia in ANTERIORES.get(clave, ()):
        return DE_FABRICA[clave]
    return propia


def fecha_legible(d: date) -> str:
    return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]}"


def renderizar(plantilla: str, **valores: str) -> str:
    """Reemplaza [clave] por su valor. Variables sin valor se dejan tal cual para que
    `variables_sin_resolver` las detecte antes de enviar."""
    salida = _quitar_vacios(plantilla, valores)
    for clave, valor in valores.items():
        if clave in OPCIONALES and not valor:
            continue   # queda el corchete: la app lo marca antes de enviar
        salida = salida.replace(f"[{clave}]", valor)
    return salida


def _quitar_vacios(plantilla: str, valores: dict) -> str:
    """Quita el párrafo de un dato opcional que no se tiene (con su frase de entrada).
    Si el párrafo lleva además datos de la cita, se deja: el corchete queda sin resolver
    y la app avisa antes de enviar, en vez de borrar parte del mensaje sin decir nada."""
    vacios = {f"[{k}]" for k in OPCIONALES if k in valores and not valores[k]}
    if not vacios:
        return plantilla
    parrafos = []
    for p in plantilla.split("\n\n"):
        usadas = set(_VAR.findall(p))
        opcionales = {v for v in usadas if v[1:-1] in OPCIONALES}
        if opcionales and opcionales == usadas and usadas <= vacios:
            continue
        parrafos.append("\n".join(l for l in p.split("\n") if l.strip() not in vacios))
    return "\n\n".join(parrafos)


def link_calendario(dia: date, hora: str, titulo: str, ubicacion: str = "", duracion_min: int = 45) -> str:
    """Enlace «Agregar a Google Calendar» (no requiere cuenta ni API). El título lleva solo
    el nombre de la clínica: nada del paciente ni del motivo. Vacío si la hora no se entiende."""
    try:
        inicio = datetime.combine(dia, datetime.strptime(hora.strip()[:5], "%H:%M").time())
    except ValueError:
        return ""
    fmt = "%Y%m%dT%H%M%S"
    fin = inicio + timedelta(minutes=duracion_min)
    return "https://calendar.google.com/calendar/render?" + urlencode({
        "action": "TEMPLATE", "text": titulo, "dates": f"{inicio:{fmt}}/{fin:{fmt}}",
        "location": ubicacion, "ctz": ZONA_HORARIA})


def variables_sin_resolver(texto: str) -> list[str]:
    """Corchetes que quedaron en el mensaje final (variable desconocida o sin dato,
    o un «[escribe aquí…]» que el doctor olvidó llenar). Si hay alguno, NO se envía."""
    return sorted(set(_VAR.findall(texto)))


def primer_nombre(nombre_completo: str) -> str:
    partes = nombre_completo.strip().split()
    return partes[0].capitalize() if partes else ""
