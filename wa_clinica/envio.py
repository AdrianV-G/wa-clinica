"""Envío por WhatsApp Web (pywhatkit + pyautogui). ÚNICA parte de la app que manda.

Cómo funciona de verdad: abre WhatsApp Web en Chrome con el chat ya escrito y
presiona Enter; para archivos, copia el archivo al portapapeles, lo pega en el
chat y presiona Enter. Por eso la computadora debe estar encendida, con Chrome
y WhatsApp Web ya vinculado, y nadie debe usar mouse/teclado mientras se envía.
WhatsApp Web NO confirma la entrega: «enviado» significa «se mandó la orden».
"""
from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from . import limite, plantillas, telefonos
from .config import Config, ConfigError, carpeta_datos

ADJUNTO_ESPERA_PREVIA = 5     # s para que cargue la vista previa del archivo
ADJUNTO_ESPERA_SUBIDA = 12    # s para que termine de subir antes de cerrar la pestaña
ESPERA_CARGA_CHAT = 35        # s para que cargue WhatsApp Web


class AdjuntoNoEnviado(RuntimeError):
    """El texto sí salió, pero un archivo no se pudo adjuntar."""


@dataclass
class Destinatario:
    """Un mensaje listo para revisar y enviar."""
    nombre: str                       # a quién se le escribe
    telefono: str                     # tal cual lo tiene el SaaS
    mensaje: str                      # ya renderizado y editable
    detalle: str = ""                 # texto corto para la tabla (ej. «Cita 10:30 · Ana»)
    adjuntos: list = field(default_factory=list)   # rutas locales (Path)
    ref: str = ""                     # id en el SaaS (cita, trabajo) para reportar resultado
    meta: dict = field(default_factory=dict)   # {contactoId, citaId, consentimiento} para el reporte
    despues: Optional[Callable[["Destinatario"], None]] = None   # gancho tras el intento
    status: Optional[str] = None      # None | "ok" | "error"
    resultado: str = ""

    def problemas(self, pais: str = "52") -> list[str]:
        """Todo lo que impide enviar este mensaje (vacío = listo)."""
        malos = []
        try:
            telefonos.normalizar(self.telefono, pais)
        except telefonos.TelefonoInvalido:
            malos.append("teléfono no válido")
        if not self.mensaje.strip():
            malos.append("mensaje vacío")
        pendientes = plantillas.variables_sin_resolver(self.mensaje)
        if pendientes:
            malos.append("falta completar " + ", ".join(pendientes))
        for a in self.adjuntos:
            if not Path(a).is_file():
                malos.append(f"no existe el archivo {Path(a).name}")
        return malos


# ── Chrome ────────────────────────────────────────────────────────────────
def ruta_chrome() -> str:
    candidatos = {
        "darwin": ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"],
        "win32": [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                  r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                  os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")],
    }.get(sys.platform, [])
    for c in candidatos:
        if Path(c).exists():
            return c
    raise ConfigError("No se encontró Google Chrome. Instálalo (es indispensable para WhatsApp Web).")


def usar_perfil_chrome(perfil: str) -> None:
    """pywhatkit abre WhatsApp Web con `webbrowser.open`; aquí se redirige a un perfil
    concreto de Chrome (carpeta, ej. «Profile 2», visible en chrome://version).
    Sirve cuando el consultorio tiene el WhatsApp de la clínica en un perfil aparte."""
    import webbrowser
    chrome = ruta_chrome()
    nombre = "wa-clinica-" + perfil
    webbrowser.register(nombre, None, webbrowser.BackgroundBrowser(
        [chrome, f"--profile-directory={perfil}", "%s"]))
    navegador = webbrowser.get(nombre)
    webbrowser.open = lambda url, new=0, autoraise=True: navegador.open(url, new, autoraise)


# ── Archivos ──────────────────────────────────────────────────────────────
def _copiar_archivo_al_portapapeles(ruta: Path) -> None:
    if sys.platform == "darwin":
        cmd = ["osascript", "-e", "on run argv", "-e", "set the clipboard to (POSIX file (item 1 of argv))",
               "-e", "end run", str(ruta)]
    elif sys.platform == "win32":
        literal = str(ruta).replace("'", "''")
        cmd = ["powershell", "-NoProfile", "-Command", f"Set-Clipboard -LiteralPath '{literal}'"]
    else:
        raise RuntimeError("Adjuntar archivos solo funciona en Mac y Windows")
    subprocess.run(cmd, check=True, capture_output=True, timeout=30)


def _pegar_y_enviar_archivo(ruta: Path) -> None:
    import pyautogui
    _copiar_archivo_al_portapapeles(ruta)
    pyautogui.hotkey("command" if sys.platform == "darwin" else "ctrl", "v")
    time.sleep(ADJUNTO_ESPERA_PREVIA)
    pyautogui.press("enter")
    time.sleep(ADJUNTO_ESPERA_SUBIDA)


def simulando() -> bool:
    return os.environ.get("WA_CLINICA_SIMULAR") == "1"


def silenciar_log_pywhatkit() -> None:
    """pywhatkit anota teléfono completo y texto de CADA mensaje en PyWhatKit_DB.txt, en
    claro. Con datos de salud eso no es aceptable: se desactiva ese registro."""
    from pywhatkit.core import log
    log.log_message = lambda *a, **k: None


def enviar_uno(telefono: str, texto: str, adjuntos: "tuple[Path, ...]" = (), pais: str = "52") -> None:
    """Manda un mensaje (y sus archivos) a un teléfono. Lanza excepción si falla."""
    numero = "+" + telefonos.normalizar(telefono, pais)
    if simulando():
        time.sleep(0.05)
        return
    import pywhatkit
    silenciar_log_pywhatkit()
    pywhatkit.sendwhatmsg_instantly(numero, texto, wait_time=ESPERA_CARGA_CHAT,
                                    tab_close=not adjuntos, close_time=10)
    if not adjuntos:
        return
    import pyautogui
    ultimo = None
    try:
        for ruta in adjuntos:
            ultimo = ruta
            time.sleep(3)
            _pegar_y_enviar_archivo(Path(ruta).resolve())
    except Exception as exc:
        raise AdjuntoNoEnviado(f"{Path(ultimo).name}: {exc}") from exc
    finally:
        pyautogui.hotkey("command" if sys.platform == "darwin" else "ctrl", "w")


# ── Lotes ─────────────────────────────────────────────────────────────────
def _bitacora(tipo: str, d: Destinatario) -> None:
    """Línea por intento SIN el texto del mensaje ni el teléfono completo (datos de salud)."""
    try:
        with (carpeta_datos() / "envios.log").open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}\t{tipo}\t{telefonos.enmascarar(d.telefono)}"
                    f"\t{d.status}\t{len(d.adjuntos)} archivo(s)\n")
    except OSError:
        pass


def enviar_lote(destinatarios: list[Destinatario], cfg: Config, tipo: str,
                on_progreso: Optional[Callable[[Destinatario, int, int], None]] = None,
                debe_parar: Optional[Callable[[], bool]] = None,
                al_intentar: Optional[Callable[[Destinatario, str], str]] = None) -> None:
    """Envía en orden, con pausas aleatorias entre mensajes. Marca cada Destinatario
    (`status`/`resultado`). Se detiene si `debe_parar()` o si se alcanza el tope diario
    (los que faltan quedan con status None, pendientes — no se marcan como error)."""
    if cfg.chrome_perfil and not simulando():
        usar_perfil_chrome(cfg.chrome_perfil)
    total = len(destinatarios)
    for i, d in enumerate(destinatarios, start=1):
        if debe_parar and debe_parar():
            return
        try:
            limite.verificar(cfg.limite_diario)
        except limite.LimiteAlcanzado as exc:
            d.status, d.resultado = None, str(exc)
            if on_progreso:
                on_progreso(d, i, total)
            return
        problemas = d.problemas(cfg.pais)
        if problemas:
            d.status, d.resultado = "error", "No enviado: " + "; ".join(problemas)
        else:
            try:
                aviso = ""
                try:
                    enviar_uno(d.telefono, d.mensaje, tuple(Path(a) for a in d.adjuntos), cfg.pais)
                except AdjuntoNoEnviado as exc:
                    aviso = f" (el texto salió, pero NO todos los archivos: {exc})"
                d.status, d.resultado = "ok", "Enviado" + aviso
                limite.sumar(1 + len(d.adjuntos))
            except Exception as exc:
                d.status, d.resultado = "error", str(exc) or exc.__class__.__name__
        _bitacora(tipo, d)
        if al_intentar and d.status in ("ok", "error"):
            try:
                aviso = al_intentar(d, tipo)    # reporte al SaaS; devuelve un aviso si no quedó registrado
            except Exception as exc:
                aviso = f"NO quedó registrado en el sistema ({exc.__class__.__name__})"
            if aviso:
                d.resultado += " · " + aviso
        if d.despues:
            try:
                d.despues(d)
            except Exception as exc:
                d.resultado += f" · no se pudo avisar al sistema: {exc}"
        if on_progreso:
            on_progreso(d, i, total)
        if i < total:
            fin = time.monotonic() + (0.1 if simulando() else random.uniform(cfg.pausa_min, cfg.pausa_max))
            while (resta := fin - time.monotonic()) > 0:
                if debe_parar and debe_parar():
                    return
                time.sleep(min(resta, 0.5))
