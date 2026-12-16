"""Vista previa y envío: tabla de mensajes, el texto de la fila elegida (editable),
confirmación, progreso y «Detener». Todas las secciones terminan aquí: nada se manda
sin que la persona vea cada mensaje y confirme el lote."""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from tkinter import messagebox, ttk

from . import envio, limite, reportes, telefonos
from .envio import Destinatario
from .gui_tema import ERROR, OK, SUAVE, caja_texto


@dataclass
class Lote:
    titulo: str
    tipo: str                       # para la bitácora: recordatorio | promocion | resultados | cola
    destinatarios: list
    vacio: str = "No hay nada que enviar."
    notas: list = field(default_factory=list)
    sensible: bool = False          # lleva datos de salud: confirmación reforzada


class VistaEnvio(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.lote: "Lote | None" = None
        self.enviando = False
        self.parar = threading.Event()
        self.fila_en_panel = None
        self._armar()

    def _armar(self):
        cab = ttk.Frame(self)
        cab.pack(side="top", fill="x")
        ttk.Button(cab, text="← Volver", command=self.app.volver).pack(side="right")
        self.titulo = ttk.Label(cab, style="Titulo.TLabel")
        self.titulo.pack(side="left")
        self.notas = ttk.Label(self, style="Suave.TLabel", wraplength=800, justify="left")
        self.notas.pack(side="top", fill="x", pady=(4, 6))

        # Controles inferiores primero: nunca quedan fuera de una ventana chica.
        abajo = ttk.Frame(self)
        abajo.pack(side="bottom", fill="x", pady=(8, 0))
        self.estado = ttk.Label(abajo, text="", wraplength=800, justify="left")
        self.estado.pack(side="bottom", fill="x", pady=(6, 0))
        self.barra = ttk.Progressbar(abajo, mode="determinate")
        self.barra.pack(side="bottom", fill="x", pady=(6, 0))
        self.quitar = ttk.Button(abajo, text="Quitar seleccionados", command=self.quitar_seleccionados)
        self.quitar.pack(side="left")
        self.enviar = ttk.Button(abajo, text="Enviar", style="Primario.TButton", command=self.confirmar)
        self.enviar.pack(side="right")
        self.detener = ttk.Button(abajo, text="Detener", style="Peligro.TButton", command=self.pedir_detener)
        self.prueba = ttk.Button(abajo, text="Probar con mi número", command=self.probar)
        self.prueba.pack(side="right", padx=8)

        cuerpo = ttk.Frame(self)
        cuerpo.pack(side="top", fill="both", expand=True)
        izq = ttk.Frame(cuerpo)
        izq.pack(side="left", fill="both", expand=True)
        cols = ("nombre", "telefono", "detalle", "estado")
        self.tabla = ttk.Treeview(izq, columns=cols, show="headings", selectmode="extended")
        for c, t, w in (("nombre", "Para", 170), ("telefono", "Teléfono", 90),
                        ("detalle", "Detalle", 190), ("estado", "Estado", 190)):
            self.tabla.heading(c, text=t)
            self.tabla.column(c, width=w, anchor="w")
        self.tabla.tag_configure("ok", foreground=OK)
        self.tabla.tag_configure("error", foreground=ERROR)
        sb = ttk.Scrollbar(izq, command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tabla.pack(side="left", fill="both", expand=True)
        self.tabla.bind("<<TreeviewSelect>>", lambda e: self.mostrar_mensaje())

        der = ttk.Frame(cuerpo, padding=(12, 0, 0, 0))
        der.pack(side="left", fill="y")
        ttk.Label(der, text="Mensaje (puedes editarlo)", style="Suave.TLabel").pack(anchor="w")
        self.texto = caja_texto(der, width=44, height=12)
        self.texto.pack(fill="x")
        self.adjuntos_lbl = ttk.Label(der, style="Suave.TLabel", wraplength=330, justify="left")
        self.adjuntos_lbl.pack(anchor="w", pady=(6, 0))
        ttk.Button(der, text="Guardar cambios de este mensaje", command=self.guardar_edicion).pack(anchor="w", pady=(8, 0))

    # ── Datos ─────────────────────────────────────────────────────────────
    def cargar(self, lote: Lote):
        self.lote = lote
        self.titulo.configure(text=lote.titulo)
        self.notas.configure(text="\n".join(lote.notas))
        self.estado.configure(text="" if lote.destinatarios else lote.vacio, foreground=SUAVE)
        self.barra.configure(value=0)
        self.detener.pack_forget()
        self.refrescar()

    def _estado_fila(self, d: Destinatario) -> str:
        if d.status == "ok":
            return "✓ " + d.resultado
        if d.status == "error":
            return "✗ " + d.resultado
        malos = d.problemas(self.app.cfg.pais)
        return "⚠ " + "; ".join(malos) if malos else "Listo para enviar"

    def refrescar(self):
        self.tabla.delete(*self.tabla.get_children())
        self.fila_en_panel = None
        for i, d in enumerate(self.lote.destinatarios):
            try:
                tel = telefonos.enmascarar(d.telefono)
            except Exception:
                tel = "?"
            self.tabla.insert("", "end", iid=str(i), tags=(d.status or "",),
                              values=(d.nombre, tel, d.detalle, self._estado_fila(d)))
        n = len(self._pendientes())
        self.enviar.configure(text=f"Enviar {n} mensaje(s)" if n else "Nada pendiente",
                              state="normal" if n and not self.enviando else "disabled")
        self.prueba.configure(state="normal" if self.app.cfg.mi_numero and not self.enviando else "disabled")
        self.mostrar_mensaje()

    def _pendientes(self) -> list:
        return [d for d in self.lote.destinatarios if d.status != "ok"] if self.lote else []

    def quitar_seleccionados(self):
        if self.enviando:
            return
        idx = {int(i) for i in self.tabla.selection()}
        self.lote.destinatarios = [d for i, d in enumerate(self.lote.destinatarios) if i not in idx]
        self.refrescar()

    # ── Panel del mensaje ─────────────────────────────────────────────────
    def _editable(self, d) -> bool:
        return d is not None and d.status != "ok" and not self.enviando

    def mostrar_mensaje(self):
        sel = self.tabla.selection()
        self.fila_en_panel = self.lote.destinatarios[int(sel[0])] if sel and self.lote else None
        d = self.fila_en_panel
        self.texto.configure(state="normal")
        self.texto.delete("1.0", "end")
        if d:
            self.texto.insert("1.0", d.mensaje)
            nombres = ", ".join(a.name if hasattr(a, "name") else str(a).rsplit("/", 1)[-1] for a in d.adjuntos)
            self.adjuntos_lbl.configure(text=f"Archivos: {nombres}" if nombres else "")
        else:
            self.adjuntos_lbl.configure(text="")
        if not self._editable(d):
            self.texto.configure(state="disabled")

    def guardar_edicion(self) -> bool:
        d = self.fila_en_panel
        if not self._editable(d):
            return False
        d.mensaje = self.texto.get("1.0", "end").strip()
        self.refrescar_fila(d)
        return True

    def refrescar_fila(self, d):
        i = self.lote.destinatarios.index(d)
        self.tabla.set(str(i), "estado", self._estado_fila(d))

    # ── Envío ─────────────────────────────────────────────────────────────
    def confirmar(self):
        self.guardar_edicion()
        cfg = self.app.cfg
        pend = self._pendientes()
        if not pend or self.enviando:
            return
        malos = [d for d in pend if d.problemas(cfg.pais)]
        if malos:
            messagebox.showwarning("Revisa los mensajes", f"{len(malos)} mensaje(s) tienen un problema (marcado con ⚠). "
                                   "Corrígelos o quítalos de la lista antes de enviar.")
            return
        caben = limite.disponibles(cfg.limite_diario)
        if caben <= 0:
            messagebox.showerror("Tope del día", f"Ya se enviaron los {cfg.limite_diario} mensajes de hoy.")
            return
        extra = ""
        if len(pend) > caben:
            extra = f"\n\nHoy solo caben {caben} más: el resto quedará pendiente para mañana."
        minutos = round(len(pend) * (cfg.pausa_min + cfg.pausa_max) / 2 / 60) + 1
        reglas = ("\n\nIMPORTANTE mientras se envía:\n• No uses el mouse ni el teclado.\n"
                  "• Deja Chrome con WhatsApp Web ya vinculado.\n• No cierres esta ventana.")
        if self.lote.sensible:
            ejemplo = pend[0]
            reglas = (f"\n\n⚠ Este envío lleva información de salud. Confirma que {ejemplo.nombre} "
                      f"({telefonos.enmascarar(ejemplo.telefono)}) es la persona correcta." + reglas)
        if messagebox.askyesno("Confirmar envío", f"Vas a enviar {len(pend)} mensaje(s) reales por WhatsApp "
                               f"(≈ {minutos} min).{extra}{reglas}\n\n¿Enviar ahora?"):
            self._arrancar(pend, self.lote.tipo)

    def probar(self):
        """Manda el mensaje de la fila elegida al número del propio doctor."""
        self.guardar_edicion()
        d = self.fila_en_panel or (self.lote.destinatarios[0] if self.lote and self.lote.destinatarios else None)
        if not d or self.enviando:
            return
        if not messagebox.askyesno("Probar con mi número", "Se enviará este mensaje (con sus archivos) a TU número "
                                   f"({telefonos.enmascarar(self.app.cfg.mi_numero)}), no al paciente.\n\n¿Enviar prueba?"):
            return
        copia = Destinatario("Mi número (prueba)", self.app.cfg.mi_numero, "[PRUEBA] " + d.mensaje,
                             adjuntos=list(d.adjuntos))
        self._arrancar([copia], "prueba", es_prueba=True)

    def _arrancar(self, pend: list, tipo: str, es_prueba: bool = False):
        self.enviando = True
        self.parar.clear()
        self.app.bloquear(True)
        self.quitar.configure(state="disabled")
        self.enviar.configure(state="disabled")
        self.prueba.configure(state="disabled")
        self.detener.pack(side="right", padx=8)
        self.barra.configure(maximum=len(pend), value=0)
        self.estado.configure(text="Enviando… no toques el mouse ni el teclado.", foreground=SUAVE)
        cfg = self.app.cfg

        def progreso(d, i, total):
            def pintar():
                self.barra.configure(value=i)
                if not es_prueba and d in self.lote.destinatarios:
                    self.refrescar_fila(d)
                    self.tabla.item(str(self.lote.destinatarios.index(d)), tags=(d.status or "",))
                self.app.refrescar_conteo()
            self.after(0, pintar)

        def trabajar():
            fallo = ""
            try:
                if not es_prueba:
                    reportes.reintentar(cfg)   # reportes que no pudieron subirse antes
                envio.enviar_lote(pend, cfg, tipo, on_progreso=progreso, debe_parar=self.parar.is_set,
                                  al_intentar=None if es_prueba else lambda d, t: reportes.reportar(cfg, d, t))
            except Exception as exc:  # Chrome no encontrado, etc.
                fallo = str(exc)
            self.after(0, lambda: self._terminar(pend, fallo, es_prueba))

        threading.Thread(target=trabajar, daemon=True).start()

    def pedir_detener(self):
        self.parar.set()
        self.detener.configure(state="disabled")
        self.estado.configure(text="Deteniendo… termina el mensaje en curso y para.", foreground=SUAVE)

    def _terminar(self, pend: list, fallo: str, es_prueba: bool):
        self.enviando = False
        self.app.bloquear(False)
        self.quitar.configure(state="normal")
        self.detener.pack_forget()
        self.detener.configure(state="normal")
        ok = sum(1 for d in pend if d.status == "ok")
        mal = sum(1 for d in pend if d.status == "error")
        resto = sum(1 for d in pend if d.status is None)
        texto = f"Terminó: {ok} enviado(s), {mal} con error, {resto} pendiente(s)."
        if fallo:
            texto = "No se pudo enviar: " + fallo
        elif resto and not self.parar.is_set():
            texto += " " + (pend[-1].resultado or "")
        if reportes.pendientes():
            texto += f" ⚠ {reportes.pendientes()} envío(s) aún NO están registrados en el sistema; se reintentarán al abrir la app o en el siguiente envío."
        if mal or fallo:
            texto += " Los de error se pueden reintentar con el botón de enviar."
        elif ok and not es_prueba:
            texto += " WhatsApp Web no confirma la entrega: revisa en tu celular si lo necesitas."
        self.estado.configure(text=texto, foreground=ERROR if (mal or fallo) else OK)
        self.refrescar()
