"""Normalización de teléfonos al formato internacional que pide WhatsApp."""
from __future__ import annotations

import re


class TelefonoInvalido(ValueError):
    pass


def normalizar(telefono: str, pais: str = "52") -> str:
    """Devuelve solo dígitos con lada de país (ej. 5215512345678 → 525512345678).

    - 10 dígitos            → se le antepone `pais`.
    - México con «1» extra  → (521 + 10 dígitos) se quita el 1: WhatsApp ya no lo usa.
    - Ya con lada (11–15)   → se respeta.
    Lanza TelefonoInvalido si no se puede interpretar: es mejor no enviar que enviar a un
    número equivocado."""
    digitos = re.sub(r"\D", "", telefono or "")
    if digitos.startswith("00"):
        digitos = digitos[2:]
    if len(digitos) == 10:
        digitos = pais + digitos
    elif pais == "52" and len(digitos) == 13 and digitos.startswith("521"):
        digitos = "52" + digitos[3:]
    if not 11 <= len(digitos) <= 15:
        raise TelefonoInvalido(f"Teléfono no válido: «{telefono}»")
    return digitos


def enmascarar(telefono: str) -> str:
    """Para mostrar en pantalla/confirmaciones: ••••5678."""
    d = re.sub(r"\D", "", telefono or "")
    return "••••" + d[-4:] if len(d) >= 4 else d
