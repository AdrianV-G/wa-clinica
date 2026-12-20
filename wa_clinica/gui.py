"""Ventana principal de WA Clinica (Mac y Windows)."""
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox, ttk

from . import __version__, actualizacion, config, limite, reportes
from .gui_envio import Lote, VistaEnvio
from .gui_paginas import (PaginaCola, PaginaConexion, PaginaMensajes,
                          PaginaRecordatorios, PaginaResultados)
from .gui_tema import ERROR, SUAVE, abrir_con_el_sistema, aplicar

SECCIONES = (
    ("Conexión", PaginaConexion),
    ("Recordatorios", PaginaRecordatorios),
    ("Mensajes y promociones", PaginaMensajes),
    ("Resultados de estudios", PaginaResultados),
    ("Pendientes de la web", PaginaCola),
)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.cfg = config.cargar()
        self.title(config.APP_NOMBRE)
        ancho = min(1100, self.winfo_screenwidth() - 40)
        alto = min(700, self.winfo_screenheight() - 90)
        self.geometry(f"{ancho}x{alto}")
        self.minsize(min(960, ancho), min(600, alto))
        aplicar(self)
        self.protocol("WM_DELETE_WINDOW", self.cerrar)
        self.ocupado = False
        self.seccion = SECCIONES[0][0] if not self.cfg.vinculada else SECCIONES[1][0]

        lateral = ttk.Frame(self, style="Lateral.TFrame", width=210)
        lateral.pack(side="left", fill="y")
        lateral.pack_propagate(False)
        ttk.Label(lateral, text=config.APP_NOMBRE, style="Lateral.TLabel", padding=(16, 18)).pack(fill="x")
        self.botones = {}
        for nombre, _ in SECCIONES:
            b = ttk.Button(lateral, text=nombre, style="Lateral.TButton", command=lambda n=nombre: self.ir_a(n))
            b.pack(fill="x")
            self.botones[nombre] = b
        instalada = actualizacion.marca_instalacion()
        ttk.Label(lateral, text=f"Versión {__version__}\nInstalada el {instalada:%d/%m/%Y %H:%M}",
                  style="Version.Lateral.TLabel", padding=(16, 10)).pack(side="bottom", fill="x")
        self.lateral = lateral

        der = ttk.Frame(self)
        der.pack(side="left", fill="both", expand=True)
        barra = ttk.Frame(der, padding=(20, 10, 20, 0))
        barra.pack(side="top", fill="x")
        self.conteo = ttk.Label(barra, text="", style="Suave.TLabel")
        self.conteo.pack(side="right")
        self.clinica = ttk.Label(barra, text="", style="Suave.TLabel")
        self.clinica.pack(side="left")
        self.estado_carga = ttk.Label(der, text="", style="Suave.TLabel", padding=(20, 0, 20, 8), wraplength=800)
        self.estado_carga.pack(side="bottom", fill="x")
        self.contenido = ttk.Frame(der, padding=(20, 14, 20, 6))
        self.contenido.pack(side="top", fill="both", expand=True)

        self.paginas = {n: c(self.contenido, self) for n, c in SECCIONES}
        self.vista = VistaEnvio(self.contenido, self)
        self.ir_a(self.seccion)
        self.refrescar_conteo()
        if self.cfg.vinculada and reportes.pendientes():
            threading.Thread(target=lambda: reportes.reintentar(self.cfg), daemon=True).start()
        self.after(1500, self.buscar_actualizacion)

    def buscar_actualizacion(self):
        """En segundo plano y en silencio: sin internet, la app sigue igual."""
        def hilo():
            try:
                nueva = actualizacion.buscar_nueva()
                if nueva:
                    ruta = actualizacion.descargar(nueva)
                    self.after(0, lambda: self.avisar_actualizacion(nueva.version, ruta))
            except Exception:  # noqa: BLE001 — se reintenta al volver a abrir
                pass

        threading.Thread(target=hilo, daemon=True).start()

    def avisar_actualizacion(self, version: str, ruta):
        texto = (f"Se descargó la versión {version} en:\n{ruta}\n\nPara instalarla: cierra WA Clinica, "
                 "descomprime el archivo y reemplaza la aplicación anterior. No tienes que vincular de nuevo.")

        def ver():
            messagebox.showinfo("Versión nueva", texto)
            abrir_con_el_sistema(ruta.parent)

        ttk.Button(self.lateral, text=f"Actualizar a {version}", style="Activo.Lateral.TButton",
                   command=ver).pack(side="bottom", fill="x")

    def refrescar_conteo(self):
        self.conteo.configure(text=f"Hoy: {limite.enviados_hoy()} de {self.cfg.limite_diario} mensajes")
        self.clinica.configure(text=self.cfg.clinica or "Sin vincular")

    def _mostrar(self, frame):
        for f in (*self.paginas.values(), self.vista):
            f.pack_forget()
        frame.pack(fill="both", expand=True)

    def ir_a(self, nombre: str):
        if self.vista.enviando:
            return
        if nombre != "Conexión" and not self.cfg.vinculada:
            messagebox.showinfo("Falta vincular", "Primero vincula la app con tu clínica en la sección Conexión.")
            nombre = "Conexión"
        self.seccion = nombre
        for n, b in self.botones.items():
            b.configure(style="Activo.Lateral.TButton" if n == nombre else "Lateral.TButton")
        self._mostrar(self.paginas[nombre])
        self.paginas[nombre].al_mostrar()

    def volver(self):
        if not self.vista.enviando:
            self.ir_a(self.seccion)

    def bloquear(self, si: bool):
        for b in self.botones.values():
            b.configure(state="disabled" if si else "normal")

    def en_segundo_plano(self, aviso: str, trabajo, listo, fallo=None):
        self.estado_carga.configure(text=aviso, foreground=SUAVE)
        self.configure(cursor="watch")

        def terminar(res, error):
            self.configure(cursor="")
            if error:
                self.estado_carga.configure(text=error, foreground=ERROR)
                if fallo:
                    fallo()
                messagebox.showerror("Error", error)
            else:
                self.estado_carga.configure(text="")
                listo(res)

        def hilo():
            try:
                res = trabajo()
            except Exception as exc:  # SaasError, ConfigError, red…
                msg = str(exc) or exc.__class__.__name__
                self.after(0, lambda: terminar(None, msg))
            else:
                self.after(0, lambda: terminar(res, None))

        threading.Thread(target=hilo, daemon=True).start()

    def cargar_lista(self, construir):
        if self.ocupado or self.vista.enviando:
            return
        self.ocupado = True
        desde = self.seccion

        def listo(lote: Lote):
            self.ocupado = False
            if self.seccion == desde:
                self.mostrar_lote(lote)

        self.en_segundo_plano("Cargando…", construir, listo, lambda: setattr(self, "ocupado", False))

    def mostrar_lote(self, lote: Lote):
        self._mostrar(self.vista)
        self.vista.cargar(lote)

    def cerrar(self):
        if self.vista.enviando and not messagebox.askyesno(
                "Hay un envío en curso", "Si cierras ahora se corta el envío.\n\n¿Cerrar de todos modos?"):
            return
        self.destroy()


def main():
    # pywhatkit escribe PyWhatKit_DB.txt (teléfonos y mensajes) en el directorio de trabajo:
    # se manda a la carpeta de datos del usuario, nunca a un lugar impredecible del equipo.
    import os
    os.chdir(config.carpeta_datos())
    # Archivos de pacientes que quedaron de una sesión cortada: no se conservan.
    import shutil
    shutil.rmtree(config.carpeta_datos() / "descargas", ignore_errors=True)
    App().mainloop()
