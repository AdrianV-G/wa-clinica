"""Colores, tipografías, estilos ttk y utilidades compartidas de la app de
escritorio. Usa el tema "clam" para que se vea igual en Mac y en Windows."""
import os
import subprocess
import sys
import tkinter as tk
from datetime import datetime
from tkinter import ttk

try:
    from tkcalendar import DateEntry
    HAS_TKCALENDAR = True
except ImportError:
    HAS_TKCALENDAR = False

FONDO = "#F4F6F5"
TARJETA = "#FFFFFF"
BORDE = "#DCE2E0"
TEXTO = "#1C2B26"
SUAVE = "#5F6F69"
ACENTO = "#0F7A55"
ACENTO_OSCURO = "#0B5C40"
LATERAL = "#12312A"
LATERAL_ACTIVO = "#1F4A40"
OK = "#1B7F3B"
AVISO = "#A15C00"
ERROR = "#B42318"

# Tk en Mac usa 72 dpi y en Windows 96: el mismo número de puntos se ve distinto.
FAMILIA = "Helvetica Neue" if sys.platform == "darwin" else "Segoe UI"
BASE = 13 if sys.platform == "darwin" else 10


def fuente(delta: int = 0, negrita: bool = False):
    return (FAMILIA, BASE + delta, "bold") if negrita else (FAMILIA, BASE + delta)


def aplicar(root: tk.Tk) -> None:
    root.configure(background=FONDO)
    root.option_add("*TCombobox*Listbox.font", fuente())
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=FONDO, foreground=TEXTO, font=fuente(), bordercolor=BORDE,
                lightcolor=BORDE, darkcolor=BORDE, troughcolor=BORDE, focuscolor=ACENTO)

    for nombre, fondo in (("", FONDO), ("Tarjeta.", TARJETA)):
        s.configure(f"{nombre}TFrame", background=fondo)
        s.configure(f"{nombre}TLabel", background=fondo, foreground=TEXTO)
        s.configure(f"{nombre}TCheckbutton", background=fondo)
        s.configure(f"{nombre}TRadiobutton", background=fondo)
        s.map(f"{nombre}TCheckbutton", background=[("active", fondo)])
        s.map(f"{nombre}TRadiobutton", background=[("active", fondo)])
    s.configure("Tarjeta.TFrame", relief="solid", borderwidth=1)
    s.configure("Plano.TFrame", background=TARJETA, relief="flat", borderwidth=0)
    s.configure("Titulo.TLabel", font=fuente(7, True))
    s.configure("Suave.TLabel", foreground=SUAVE, font=fuente(-1))
    s.configure("Tarjeta.Titulo.TLabel", background=TARJETA, font=fuente(1, True))
    s.configure("Tarjeta.Suave.TLabel", background=TARJETA, foreground=SUAVE, font=fuente(-1))

    s.configure("TButton", padding=(12, 6), background=TARJETA, relief="flat", borderwidth=1)
    s.map("TButton", background=[("disabled", FONDO), ("active", "#E8EFEC")],
          foreground=[("disabled", "#9AA7A2")])
    s.configure("Primario.TButton", background=ACENTO, foreground="#FFFFFF", font=fuente(0, True),
                padding=(16, 8), bordercolor=ACENTO, lightcolor=ACENTO, darkcolor=ACENTO)
    s.map("Primario.TButton",
          background=[("disabled", "#A9C4B9"), ("active", ACENTO_OSCURO)],
          foreground=[("disabled", "#FFFFFF")])
    s.configure("Peligro.TButton", foreground=ERROR)

    s.configure("Lateral.TFrame", background=LATERAL)
    s.configure("Lateral.TLabel", background=LATERAL, foreground="#FFFFFF", font=fuente(3, True))
    s.configure("Version.Lateral.TLabel", background=LATERAL, foreground="#A9C2BB", font=fuente(-2))
    for nombre, fondo in (("Lateral.TButton", LATERAL), ("Activo.Lateral.TButton", LATERAL_ACTIVO)):
        s.configure(nombre, background=fondo, foreground="#FFFFFF", anchor="w", padding=(16, 10),
                    borderwidth=0, bordercolor=fondo, lightcolor=fondo, darkcolor=fondo)
        s.map(nombre, background=[("disabled", fondo), ("active", LATERAL_ACTIVO)],
              foreground=[("disabled", "#7F9991")])

    for campo in ("TCombobox", "TEntry", "TSpinbox"):
        s.configure(campo, fieldbackground=TARJETA, padding=4, arrowsize=14)
    s.map("TCombobox", fieldbackground=[("readonly", TARJETA), ("disabled", FONDO)],
          selectbackground=[("readonly", TARJETA)], selectforeground=[("readonly", TEXTO)])

    s.configure("Treeview", background=TARJETA, fieldbackground=TARJETA, rowheight=26, font=fuente(-1))
    s.configure("Treeview.Heading", font=fuente(-1, True), background="#E8EFEC", relief="flat", padding=4)
    s.map("Treeview", background=[("selected", "#CDE7DC")], foreground=[("selected", TEXTO)])

    for nombre, color in (("TProgressbar", ACENTO), ("Aviso.Horizontal.TProgressbar", AVISO),
                          ("Error.Horizontal.TProgressbar", ERROR)):
        s.configure(nombre, background=color, bordercolor=BORDE, lightcolor=color, darkcolor=color)


def caja_texto(parent, **kw) -> tk.Text:
    opciones = dict(wrap="word", font=fuente(-1), background=TARJETA, foreground=TEXTO,
                    relief="flat", highlightthickness=1, highlightbackground=BORDE,
                    highlightcolor=ACENTO, insertbackground=TEXTO, padx=8, pady=6)
    opciones.update(kw)
    return tk.Text(parent, **opciones)


def entrada_fecha(parent, inicial):
    """DateEntry si hay tkcalendar; si no, un Entry con YYYY-MM-DD.
    Devuelve (widget, getter) — el getter lanza ValueError si es inválida."""
    if HAS_TKCALENDAR:
        w = DateEntry(parent, width=14, date_pattern="yyyy-mm-dd", font=fuente())
        w.set_date(inicial)
        return w, w.get_date
    w = ttk.Entry(parent, width=14, justify="center")
    w.insert(0, inicial.strftime("%Y-%m-%d"))
    return w, lambda: datetime.strptime(w.get(), "%Y-%m-%d").date()


def abrir_con_el_sistema(ruta) -> None:
    """Abre un archivo o carpeta con la app predeterminada del sistema."""
    ruta = str(ruta)
    if sys.platform == "darwin":
        subprocess.run(["open", ruta], check=False)
    elif sys.platform == "win32":
        os.startfile(ruta)  # noqa: S606 -- ruta propia del repo
    else:
        subprocess.run(["xdg-open", ruta], check=False)
