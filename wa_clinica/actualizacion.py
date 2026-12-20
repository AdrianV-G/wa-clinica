"""Marca de la versión instalada y descarga de la versión nueva.

La app consulta la última Release pública en GitHub (no envía ningún dato de la clínica) y,
si es más nueva, descarga el instalador a la carpeta Descargas. No se reemplaza sola: la
persona cierra la app y sustituye la anterior.
"""
from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import requests

from . import __version__
from .config import carpeta_datos

REPO = "AdrianV-G/wa-clinica"
URL_ULTIMA = f"https://api.github.com/repos/{REPO}/releases/latest"
ORIGEN_DESCARGAS = f"https://github.com/{REPO}/releases/download/"
ARCHIVOS = {"darwin": "WA-Clinica-Mac", "win32": "WA-Clinica-Windows"}


@dataclass
class Nueva:
    version: str
    url: str
    tamano: int
    sha256: str = ""


def marca_instalacion(version: str = __version__, ahora: "datetime | None" = None) -> datetime:
    """Cuándo se abrió por primera vez ESTA versión en este equipo (se guarda una sola vez)."""
    ruta = carpeta_datos() / "instalacion.json"
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        if datos["version"] == version:
            return datetime.fromisoformat(datos["instalada"])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    ahora = (ahora or datetime.now()).replace(microsecond=0)
    try:
        ruta.write_text(json.dumps({"version": version, "instalada": ahora.isoformat()}), encoding="utf-8")
    except OSError:
        pass
    return ahora


def _numeros(version: str) -> tuple:
    return tuple(int(p) for p in version.strip().lstrip("v").split("."))


def buscar_nueva(actual: str = __version__, sesion=requests) -> "Nueva | None":
    """La Release más reciente, solo si es más nueva y trae instalador para este sistema."""
    base = ARCHIVOS.get(sys.platform)
    if not base:
        return None
    r = sesion.get(URL_ULTIMA, timeout=15, headers={"Accept": "application/vnd.github+json"})
    r.raise_for_status()
    datos = r.json()
    version = str(datos.get("tag_name", "")).lstrip("v")
    if _numeros(version) <= _numeros(actual):
        return None
    for a in datos.get("assets", []):
        url = str(a.get("browser_download_url", ""))
        if a.get("name") == f"{base}.zip" and url.startswith(ORIGEN_DESCARGAS):
            digest = str(a.get("digest") or "")
            return Nueva(version, url, int(a.get("size", 0)),
                         digest[7:] if digest.startswith("sha256:") else "")
    return None


def carpeta_descargas() -> Path:
    d = Path.home() / "Downloads"
    return d if d.is_dir() else carpeta_datos()


def descargar(nueva: Nueva, destino: "Path | None" = None, sesion=requests) -> Path:
    """Baja el instalador (una sola vez) y comprueba que llegó completo."""
    destino = destino or carpeta_descargas()
    base = ARCHIVOS.get(sys.platform, "WA-Clinica")
    final = destino / f"{base}-{nueva.version}.zip"
    if final.is_file() and final.stat().st_size == nueva.tamano:
        return final
    parcial = final.with_suffix(".part")
    resumen, leidos = hashlib.sha256(), 0
    try:
        with sesion.get(nueva.url, stream=True, timeout=30) as r:
            r.raise_for_status()
            with parcial.open("wb") as f:
                for trozo in r.iter_content(1 << 16):
                    f.write(trozo)
                    resumen.update(trozo)
                    leidos += len(trozo)
        if leidos != nueva.tamano or (nueva.sha256 and resumen.hexdigest() != nueva.sha256):
            raise ValueError("La descarga llegó incompleta o dañada")
        parcial.replace(final)
    finally:
        parcial.unlink(missing_ok=True)
    return final
