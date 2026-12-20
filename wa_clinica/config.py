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
    direccion: str = ""           # del consultorio, para los mensajes
    link_ubicacion: str = ""      # enlace del mapa (Google Maps)
    duracion_cita: int = 45       # minutos, para el evento de «Agregar a calendario»

    @property
    def vinculada(self) -> bool:
        return bool(self.saas_url and self.api_key)


def _ruta() -> Path:
    return carpeta_datos() / "config.json"


# La API key NO va en config.json: se guarda en el llavero del sistema (Keychain en Mac,
# Administrador de credenciales en Windows). Solo si el llavero no responde se cae a
# config.json (permiso 0600) y `guardar` lo avisa devolviendo False.
SERVICIO_LLAVERO = APP_NOMBRE
USUARIO_LLAVERO = "api_key"


def _llavero_leer() -> str | None:
    try:
        import keyring
        return keyring.get_password(SERVICIO_LLAVERO, USUARIO_LLAVERO)
    except Exception:  # sin backend, bloqueado, etc.
        return None


def _llavero_guardar(valor: str) -> bool:
    try:
        import keyring
        if valor:
            keyring.set_password(SERVICIO_LLAVERO, USUARIO_LLAVERO, valor)
        else:
            try:
                keyring.delete_password(SERVICIO_LLAVERO, USUARIO_LLAVERO)
            except keyring.errors.PasswordDeleteError:
                pass
        return True
    except Exception:
        return False


def _escribir(datos: dict) -> None:
    ruta = _ruta()
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        tmp.chmod(0o600)
    except OSError:
        pass
    tmp.replace(ruta)


def cargar() -> Config:
    ruta = _ruta()
    if not ruta.exists():
        return Config()
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Config()
    validos = {k: v for k, v in datos.items() if k in Config.__dataclass_fields__}
    cfg = Config(**validos)
    en_archivo = cfg.api_key  # versiones <= 0.1.0 la guardaban aquí
    cfg.api_key = _llavero_leer() or ""
    if en_archivo and not cfg.api_key:
        cfg.api_key = en_archivo
        if _llavero_guardar(en_archivo):  # migrar al llavero y sacarla del archivo
            guardar(cfg)
    elif en_archivo and cfg.api_key:
        guardar(cfg)  # ya está en el llavero: borrar la copia del archivo
    return cfg


def guardar(cfg: Config) -> bool:
    """Guarda la configuración. True si la API key quedó en el llavero del sistema."""
    datos = asdict(cfg)
    en_llavero = _llavero_guardar(cfg.api_key)
    if en_llavero or not cfg.api_key:
        datos["api_key"] = ""
        en_llavero = True
    _escribir(datos)
    return en_llavero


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
