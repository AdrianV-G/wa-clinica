"""Reporte de CADA envío al SaaS, para que quede en su AuditLog (trazabilidad NOM-024).

La bitácora local no sustituye a la del sistema: vive en una computadora del consultorio y se
puede borrar. Si el SaaS no responde, el reporte se guarda en una cola local y se reintenta
(al abrir la app y antes de cada lote). Cada reporte lleva un `envioId` único para que un
reintento no duplique el registro. Lo que se reporta NUNCA incluye el texto del mensaje ni el
teléfono: solo quién (id), qué tipo, cuándo, resultado y nombres de archivo.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone

from . import saas
from .config import Config, carpeta_datos

TIPOS_QUE_SE_REPORTAN = {"recordatorio", "promocion", "libre", "resultados"}
# La cola de la web ya se reporta por /api/wa-jobs/:id/resultado (el SaaS la audita ahí).


def _ruta():
    return carpeta_datos() / "reportes_pendientes.json"


def _leer() -> list:
    try:
        datos = json.loads(_ruta().read_text(encoding="utf-8"))
        return datos if isinstance(datos, list) else []
    except (OSError, ValueError):
        return []


def _escribir(pendientes: list) -> None:
    _ruta().write_text(json.dumps(pendientes, ensure_ascii=False), encoding="utf-8")


def _sin_numeros(texto: str) -> str:
    """Quita secuencias de 4+ dígitos (teléfonos que a veces vienen en los errores)."""
    return re.sub(r"\d{4,}", "••••", texto or "")[:300]


def armar(d, tipo: str) -> dict:
    meta = d.meta or {}
    carga = {
        "envioId": str(uuid.uuid4()),
        "tipo": tipo,
        "estado": "enviado" if d.status == "ok" else "error",
        "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "contactoId": meta.get("contactoId", ""),
        "archivos": [getattr(a, "name", str(a)).rsplit("/", 1)[-1] for a in d.adjuntos],
        "resultado": _sin_numeros(d.resultado),
    }
    if meta.get("citaId"):
        carga["citaId"] = meta["citaId"]
    if meta.get("consentimiento"):
        carga["consentimiento"] = meta["consentimiento"]
    return carga


def pendientes() -> int:
    return len(_leer())


def reintentar(cfg: Config, cliente: "saas.Saas | None" = None) -> int:
    """Manda los reportes guardados. Devuelve cuántos quedan sin poder enviarse."""
    cola = _leer()
    if not cola:
        return 0
    try:
        cliente = cliente or saas.Saas(cfg)
    except Exception:
        return len(cola)
    quedan = []
    for carga in cola:
        try:
            cliente.reportar_envio(carga)
        except saas.SaasError as exc:
            if exc.definitivo:           # el SaaS lo rechazó por inválido: reintentar no sirve
                continue
            quedan.append(carga)
    _escribir(quedan)
    return len(quedan)


def reportar(cfg: Config, d, tipo: str, cliente: "saas.Saas | None" = None) -> str:
    """Reporta un envío. Devuelve "" si quedó registrado, o un aviso si quedó en cola local."""
    if tipo not in TIPOS_QUE_SE_REPORTAN or d.status not in ("ok", "error"):
        return ""
    carga = armar(d, tipo)
    try:
        cliente = cliente or saas.Saas(cfg)
        cliente.reportar_envio(carga)
        return ""
    except saas.SaasError as exc:
        if not exc.definitivo:
            _escribir(_leer() + [carga])
        return f"NO quedó registrado en el sistema ({exc}); " + ("se reintentará." if not exc.definitivo else "revisa con soporte.")
    except Exception as exc:
        _escribir(_leer() + [carga])
        return f"NO quedó registrado en el sistema ({exc.__class__.__name__}); se reintentará."
