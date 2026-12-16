"""Configuración local de la clínica: dónde se guarda, cómo se vincula con el SaaS.

Todo vive en la carpeta de datos del usuario (NO junto al programa), así una
actualización de la app nunca borra la vinculación ni el conteo del día.
"""
from __future__ import annotations

import base64
import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

APP_NOMBRE = "WA Clinica"
PREFIJO_CODIGO = "wacl1."


class ConfigError(RuntimeError):
    """Falta algo de configuración o es inválido."""


def carpeta_datos() -> Path:
    """Carpeta por usuario: Mac ~/Library/Application Support, Windows %APPDATA%.
    `WA_CLINICA_HOME` la sobreescribe (pruebas)."""
    if os.environ.get("WA_CLINICA_HOME"):
        base = Path(os.environ["WA_CLINICA_HOME"])
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / APP_NOMBRE
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home())) / APP_NOMBRE
    else:
        base = Path.home() / ".local" / "share" / "wa-clinica"
    base.mkdir(parents=True, exist_ok=True)
    return base


@dataclass
class Config:
    saas_url: str = ""            # incluye el basePath si lo hay, ej. https://suite.x.cloud/pediatra
    api_key: str = ""             # la de Configuración → API key del SaaS
    clinica: str = ""             # nombre de la clínica (lo devuelve el SaaS al vincular)
    mi_numero: str = ""           # número del doctor, para "probar con mi número"
    pais: str = "52"              # prefijo para teléfonos de 10 dígitos
    chrome_perfil: str = ""       # carpeta del perfil de Chrome con WhatsApp Web (vacío = el de siempre)
    limite_diario: int = 100      # mensajes por día desde este equipo (ver docs)
    pausa_min: int = 45           # segundos entre mensajes (aleatorio entre min y max)
    pausa_max: int = 120
    plantillas: dict = field(default_factory=dict)  # plantillas propias {clave: texto}

    @property
    def vinculada(self) -> bool:
        return bool(self.saas_url and self.api_key)


def _ruta() -> Path:
    return carpeta_datos() / "config.json"


def cargar() -> Config:
    ruta = _ruta()
    if not ruta.exists():
        return Config()
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Config()
    validos = {k: v for k, v in datos.items() if k in Config.__dataclass_fields__}
    return Config(**validos)


def guardar(cfg: Config) -> None:
    ruta = _ruta()
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(cfg), ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        tmp.chmod(0o600)  # contiene la API key
    except OSError:
        pass
    tmp.replace(ruta)


def normalizar_url(url: str) -> str:
    url = (url or "").strip().rstrip("/")
    if not url:
        raise ConfigError("Falta la dirección del sistema.")
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def codificar_vinculacion(url: str, api_key: str, clinica: str = "") -> str:
    """Código que el SaaS muestra para pegarlo en la app (un solo dato en vez de dos)."""
    crudo = json.dumps({"u": url, "k": api_key, "n": clinica}, separators=(",", ":")).encode()
    return PREFIJO_CODIGO + base64.urlsafe_b64encode(crudo).decode().rstrip("=")


def decodificar_vinculacion(codigo: str) -> tuple[str, str, str]:
    """(url, api_key, clinica) a partir del código. Lanza ConfigError si no es válido."""
    codigo = (codigo or "").strip()
    if not codigo.startswith(PREFIJO_CODIGO):
        raise ConfigError("El código de vinculación no es válido (debe empezar con 'wacl1.').")
    cuerpo = codigo[len(PREFIJO_CODIGO):]
    try:
        datos = json.loads(base64.urlsafe_b64decode(cuerpo + "=" * (-len(cuerpo) % 4)))
        return normalizar_url(datos["u"]), str(datos["k"]).strip(), str(datos.get("n", ""))
    except (ValueError, KeyError, TypeError) as exc:
        raise ConfigError("El código de vinculación está dañado; cópialo de nuevo.") from exc
