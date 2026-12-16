"""Cliente del puente con el SaaS. Toda la comunicación es HTTPS saliente desde
la computadora del consultorio con el header `x-api-key` de la clínica: el SaaS
nunca se conecta a esta máquina y la app nunca toca la base de datos.

Los endpoints y sus formas están en docs/CONTRATO_API_SAAS.md (cuáles ya existen
en el SaaS y cuáles faltan por construir).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import requests

from .config import Config, ConfigError

TIMEOUT = 20
MAX_ADJUNTO_BYTES = 16 * 1024 * 1024  # tope práctico de WhatsApp para documentos pequeños/medianos


class SaasError(RuntimeError):
    """El SaaS respondió con error o no se pudo alcanzar. `definitivo` = el SaaS rechazó la
    petición por inválida (4xx salvo 401/404/408/429): reintentarla igual no serviría."""

    def __init__(self, mensaje: str, definitivo: bool = False):
        super().__init__(mensaje)
        self.definitivo = definitivo


@dataclass
class Cita:
    id: str
    fecha: str
    hora: str
    estado: str
    paciente: str            # a quién se atiende (puede ser un hijo)
    contacto: str            # a quién se le escribe (tutor/cliente)
    telefono: str
    contacto_id: str = ""


@dataclass
class Contacto:
    id: str
    nombre: str
    apellido: str
    telefono: str
    acepta_promociones: "bool | None"   # None = el SaaS no tiene registro de consentimiento
    acepta_resultados: "bool | None" = None   # recibir resultados de estudios por WhatsApp

    @property
    def nombre_completo(self) -> str:
        return f"{self.nombre} {self.apellido}".strip()


@dataclass
class AdjuntoRemoto:
    nombre: str
    url: str
    bytes: int = 0


@dataclass
class Trabajo:
    """Un envío encolado desde la web del SaaS (wa-jobs)."""
    id: str
    telefono: str
    mensaje: str
    contacto: str
    adjuntos: list = field(default_factory=list)


class Saas:
    def __init__(self, cfg: Config, sesion: "requests.Session | None" = None):
        if not cfg.vinculada:
            raise ConfigError("Primero vincula la app con tu clínica (sección Conexión).")
        self.base = cfg.saas_url.rstrip("/")
        self.headers = {"x-api-key": cfg.api_key, "Accept": "application/json"}
        self.http = sesion or requests.Session()

    # ── Base ──────────────────────────────────────────────────────────────
    def _pedir(self, metodo: str, ruta: str, **kw):
        url = f"{self.base}{ruta}"
        try:
            r = self.http.request(metodo, url, headers=self.headers, timeout=TIMEOUT, **kw)
        except requests.RequestException as exc:
            raise SaasError(f"No se pudo conectar con el sistema ({exc.__class__.__name__}). "
                            "Revisa tu internet y la dirección.") from exc
        if r.status_code == 401:
            raise SaasError("El sistema rechazó la API key. Genera una nueva en Configuración y vuelve a vincular.")
        if r.status_code == 404:
            raise SaasError(f"El sistema no tiene esta función todavía ({ruta}). Actualiza el sistema web.")
        if not r.ok:
            raise SaasError(f"El sistema respondió {r.status_code}: {r.text[:200]}",
                            definitivo=400 <= r.status_code < 500 and r.status_code not in (408, 429))
        try:
            return r.json()
        except ValueError as exc:
            raise SaasError("La respuesta del sistema no es válida (¿la dirección apunta a la app correcta?).") from exc

    # ── Puente ────────────────────────────────────────────────────────────
    def ping(self) -> str:
        """Nombre de la clínica si la vinculación funciona."""
        return str(self._pedir("GET", "/api/bridge/ping").get("clinica", ""))

    def citas(self, fecha: str) -> list[Cita]:
        datos = self._pedir("GET", "/api/bridge/citas", params={"fecha": fecha})
        salida = []
        for c in datos.get("citas", []):
            contacto = c.get("contacto") or {}
            nombre = f"{contacto.get('nombre', '')} {contacto.get('apellido', '')}".strip()
            salida.append(Cita(
                id=str(c.get("id", "")), fecha=c.get("fecha", fecha), hora=c.get("hora", ""),
                estado=c.get("estado", ""), paciente=c.get("paciente", ""),
                contacto=nombre, telefono=str(contacto.get("telefono", "")),
                contacto_id=str(contacto.get("id", "")),
            ))
        return salida

    def contactos(self, q: str = "", max_paginas: int = 50) -> list[Contacto]:
        """Todos los contactos (el SaaS pagina de 200 en 200). `q` filtra por nombre en el servidor."""
        salida: list[Contacto] = []
        for pagina in range(1, max_paginas + 1):
            params = {"pagina": pagina, **({"q": q} if q else {})}
            datos = self._pedir("GET", "/api/bridge/contactos", params=params)
            salida += [Contacto(
                id=str(c.get("id", "")), nombre=c.get("nombre", ""), apellido=c.get("apellido", ""),
                telefono=str(c.get("telefono", "")), acepta_promociones=c.get("aceptaPromociones"),
                acepta_resultados=c.get("aceptaResultados"),
            ) for c in datos.get("contactos", [])]
            if not datos.get("hayMas"):
                break
        return salida

    def reportar_envio(self, carga: dict) -> None:
        """Registra un envío en el AuditLog del SaaS (idempotente por `envioId`)."""
        self._pedir("POST", "/api/bridge/envios", json=carga)

    # ── Cola de la web (ya existe en el SaaS) ─────────────────────────────
    def trabajos_pendientes(self) -> list[Trabajo]:
        datos = self._pedir("GET", "/api/wa-jobs")
        salida = []
        for j in datos.get("jobs", []):
            cli = j.get("clientId") or {}
            nombre = f"{cli.get('nombre', '')} {cli.get('apellido', '')}".strip() if isinstance(cli, dict) else ""
            adjuntos = [AdjuntoRemoto(a.get("nombre", "archivo"), a.get("url", ""), int(a.get("bytes", 0) or 0))
                        for a in j.get("adjuntos", [])]
            salida.append(Trabajo(id=str(j["_id"]), telefono=str(j.get("telefono", "")),
                                  mensaje=j.get("mensaje", ""), contacto=nombre, adjuntos=adjuntos))
        return salida

    def reportar(self, trabajo_id: str, ok: bool, texto: str = "") -> None:
        self._pedir("POST", f"/api/wa-jobs/{trabajo_id}/resultado",
                    json={"estado": "enviado" if ok else "error", "resultadoTexto": texto[:500]})

    def descargar_adjunto(self, adj: AdjuntoRemoto, carpeta: Path) -> Path:
        """Baja un adjunto a `carpeta` (nombre saneado: nunca sale de la carpeta)."""
        if adj.bytes and adj.bytes > MAX_ADJUNTO_BYTES:
            raise SaasError(f"{adj.nombre} pesa más de 16 MB; WhatsApp Web puede rechazarlo.")
        url = adj.url if adj.url.startswith("http") else f"{self.base}{adj.url}"
        # La API key solo viaja al propio SaaS, nunca a un enlace externo.
        cabeceras = self.headers if url.startswith(self.base) else {}
        try:
            r = self.http.get(url, headers=cabeceras, timeout=60, stream=True)
        except requests.RequestException as exc:
            raise SaasError(f"No se pudo bajar {adj.nombre}: {exc.__class__.__name__}") from exc
        if not r.ok:
            raise SaasError(f"No se pudo bajar {adj.nombre} ({r.status_code}).")
        carpeta.mkdir(parents=True, exist_ok=True)
        destino = carpeta / (Path(adj.nombre).name or "archivo")
        total = 0
        with destino.open("wb") as f:
            for trozo in r.iter_content(65536):
                total += len(trozo)
                if total > MAX_ADJUNTO_BYTES:
                    destino.unlink(missing_ok=True)
                    raise SaasError(f"{adj.nombre} pesa más de 16 MB.")
                f.write(trozo)
        return destino
