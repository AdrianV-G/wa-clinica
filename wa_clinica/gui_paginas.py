"""Secciones de la app: Conexión, Recordatorios, Mensajes y promociones,
Resultados de estudios y Pendientes de la web. Cada una arma un `Lote` para
la vista de envío; ninguna manda nada por sí sola."""
from __future__ import annotations

import tkinter as tk
from datetime import date, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import config, plantillas, saas, telefonos
from .envio import Destinatario
from .gui_envio import Lote
from .gui_tema import SUAVE, abrir_con_el_sistema, caja_texto, entrada_fecha, fuente

EXTENSIONES = (("Documentos e imágenes", "*.pdf *.jpg *.jpeg *.png *.docx *.xlsx"), ("Todos", "*.*"))
MAX_MB = 16


class Pagina(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.armar()

    def tarjeta(self, titulo: str = "") -> ttk.Frame:
        t = ttk.Frame(self, style="Tarjeta.TFrame", padding=16)
        t.pack(fill="x", pady=(0, 12))
        if titulo:
            ttk.Label(t, text=titulo, style="Tarjeta.Titulo.TLabel").pack(anchor="w", pady=(0, 8))
        return t

    def armar(self): ...
    def al_mostrar(self): ...

    def cliente(self) -> "saas.Saas":
        return saas.Saas(self.app.cfg)

    def plantilla_editor(self, parent, clave: str, altura: int = 5) -> tk.Text:
        ttk.Label(parent, text="Mensaje base — las palabras entre [corchetes] se reemplazan por los datos de cada persona:",
                  style="Tarjeta.Suave.TLabel", wraplength=760).pack(anchor="w")
        caja = caja_texto(parent, height=altura)
        caja.insert("1.0", plantillas.texto_de(clave, self.app.cfg.plantillas))
        caja.pack(fill="x", pady=(4, 4))
        ttk.Label(parent, text="Variables: " + "  ".join(plantillas.VARIABLES), style="Tarjeta.Suave.TLabel",
                  wraplength=760, justify="left").pack(anchor="w")
        return caja

    def recordar_plantilla(self, clave: str, caja: tk.Text) -> str:
        texto = caja.get("1.0", "end").strip()
        self.app.cfg.plantillas[clave] = texto
        config.guardar(self.app.cfg)
        return texto


# ── Conexión ──────────────────────────────────────────────────────────────
class PaginaConexion(Pagina):
    def armar(self):
        cfg = self.app.cfg
        t = self.tarjeta("1. Vincular con tu clínica")
        self.estado = ttk.Label(t, style="Tarjeta.TLabel", wraplength=760, justify="left")
        self.estado.pack(anchor="w", pady=(0, 8))
        ttk.Label(t, text="Pega el código de vinculación que aparece en tu sistema (Configuración → Conectar WhatsApp):",
                  style="Tarjeta.Suave.TLabel").pack(anchor="w")
        fila = ttk.Frame(t, style="Tarjeta.TFrame")
        fila.pack(fill="x", pady=4)
        self.codigo = ttk.Entry(fila)
        self.codigo.pack(side="left", fill="x", expand=True)
        ttk.Button(fila, text="Vincular", style="Primario.TButton", command=self.vincular_codigo).pack(side="left", padx=(8, 0))
        ttk.Label(t, text="¿Prefieres hacerlo a mano? Dirección del sistema y API key:", style="Tarjeta.Suave.TLabel").pack(anchor="w", pady=(8, 0))
        fila2 = ttk.Frame(t, style="Tarjeta.TFrame")
        fila2.pack(fill="x", pady=4)
        self.url = ttk.Entry(fila2)
        self.url.insert(0, cfg.saas_url)
        self.url.pack(side="left", fill="x", expand=True)
        self.key = ttk.Entry(fila2, show="•")
        self.key.insert(0, cfg.api_key)
        self.key.pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(fila2, text="Probar y guardar", command=self.vincular_manual).pack(side="left")

        a = self.tarjeta("2. Ajustes de envío")
        self.vars = {}
        for clave, texto, valor in (
            ("mi_numero", "Mi número de WhatsApp (para «Probar con mi número»)", cfg.mi_numero),
            ("chrome_perfil", "Perfil de Chrome con WhatsApp Web (vacío = el de siempre; ej. «Profile 2»)", cfg.chrome_perfil),
            ("limite_diario", "Máximo de mensajes por día desde esta computadora", str(cfg.limite_diario)),
            ("pausa_min", "Pausa mínima entre mensajes (segundos)", str(cfg.pausa_min)),
            ("pausa_max", "Pausa máxima entre mensajes (segundos)", str(cfg.pausa_max)),
        ):
            f = ttk.Frame(a, style="Tarjeta.TFrame")
            f.pack(fill="x", pady=2)
            ttk.Label(f, text=texto, style="Tarjeta.TLabel", width=70).pack(side="left")
            v = tk.StringVar(value=valor)
            ttk.Entry(f, textvariable=v, width=18).pack(side="left")
            self.vars[clave] = v
        f = ttk.Frame(a, style="Tarjeta.TFrame")
        f.pack(fill="x", pady=(8, 0))
        ttk.Button(f, text="Guardar ajustes", command=self.guardar_ajustes).pack(side="left")
        ttk.Button(f, text="Abrir carpeta de datos", command=lambda: abrir_con_el_sistema(config.carpeta_datos())).pack(side="left", padx=8)
        self.pintar_estado()

    def pintar_estado(self):
        cfg = self.app.cfg
        self.estado.configure(text=f"✓ Vinculada con «{cfg.clinica or 'tu clínica'}»  ({cfg.saas_url})" if cfg.vinculada
                              else "Todavía no estás vinculada con ninguna clínica.")

    def _probar(self, url: str, key: str, clinica: str = ""):
        prueba = config.Config(saas_url=url, api_key=key)

        def trabajo():
            return saas.Saas(prueba).ping()

        def listo(nombre):
            cfg = self.app.cfg
            cfg.saas_url, cfg.api_key, cfg.clinica = url, key, nombre or clinica
            en_llavero = config.guardar(cfg)
            self.url.delete(0, "end"); self.url.insert(0, url)
            self.key.delete(0, "end"); self.key.insert(0, key)
            self.codigo.delete(0, "end")
            self.pintar_estado()
            messagebox.showinfo("Listo", f"Vinculada con «{cfg.clinica}».")
            if not en_llavero:
                messagebox.showwarning("Llave sin protección extra", "No se pudo usar el llavero de este equipo; "
                                       "la llave quedó en un archivo solo legible por tu usuario.")

        self.app.en_segundo_plano("Probando la conexión…", trabajo, listo)

    def vincular_codigo(self):
        try:
            url, key, clinica = config.decodificar_vinculacion(self.codigo.get())
        except config.ConfigError as exc:
            return messagebox.showerror("Código no válido", str(exc))
        self._probar(url, key, clinica)

    def vincular_manual(self):
        try:
            self._probar(config.normalizar_url(self.url.get()), self.key.get().strip())
        except config.ConfigError as exc:
            messagebox.showerror("Falta información", str(exc))

    def guardar_ajustes(self):
        cfg = self.app.cfg
        try:
            limite, pmin, pmax = (int(self.vars[k].get()) for k in ("limite_diario", "pausa_min", "pausa_max"))
            if not (1 <= limite <= 300) or pmin < 5 or pmax < pmin:
                raise ValueError
        except ValueError:
            return messagebox.showerror("Revisa los números", "El máximo diario debe estar entre 1 y 300, la pausa mínima "
                                        "no puede ser menor a 5 s y la máxima no puede ser menor que la mínima.")
        mi = self.vars["mi_numero"].get().strip()
        if mi:
            try:
                telefonos.normalizar(mi, cfg.pais)
            except telefonos.TelefonoInvalido:
                return messagebox.showerror("Tu número", "Tu número de WhatsApp no es válido (10 dígitos o con lada).")
        cfg.mi_numero, cfg.chrome_perfil = mi, self.vars["chrome_perfil"].get().strip()
        cfg.limite_diario, cfg.pausa_min, cfg.pausa_max = limite, pmin, pmax
        config.guardar(cfg)
        self.app.refrescar_conteo()
        messagebox.showinfo("Guardado", "Ajustes guardados.")


# ── Recordatorios de cita ─────────────────────────────────────────────────
class PaginaRecordatorios(Pagina):
    def armar(self):
        t = self.tarjeta("Recordatorio de citas")
        f = ttk.Frame(t, style="Tarjeta.TFrame")
        f.pack(fill="x", pady=(0, 8))
        ttk.Label(f, text="Citas del día:", style="Tarjeta.TLabel").pack(side="left")
        self.fecha, self.get_fecha = entrada_fecha(f, date.today() + timedelta(days=1))
        self.fecha.pack(side="left", padx=8)
        self.ubicacion = {}
        for clave, texto, ancho in (
            ("direccion", "Dirección del consultorio:", 70),
            ("link_ubicacion", "Link de ubicación (pégalo de Google Maps):", 70),
            ("duracion_cita", "Duración de la cita (minutos):", 8),
        ):
            fila = ttk.Frame(t, style="Tarjeta.TFrame")
            fila.pack(fill="x", pady=2)
            ttk.Label(fila, text=texto, style="Tarjeta.TLabel", width=40).pack(side="left")
            v = tk.StringVar(value=str(getattr(self.app.cfg, clave)))
            ttk.Entry(fila, textvariable=v, width=ancho).pack(side="left")
            self.ubicacion[clave] = v
        self.caja = self.plantilla_editor(t, "recordatorio", altura=9)
        ttk.Button(t, text="Cargar citas", style="Primario.TButton", command=self.cargar).pack(anchor="w", pady=(10, 0))
        ttk.Label(t, text="Se omiten las citas canceladas, completadas y las marcadas «no-show». "
                          "Verás cada mensaje antes de enviar.", style="Tarjeta.Suave.TLabel").pack(anchor="w", pady=(6, 0))

    def cargar(self):
        try:
            dia = self.get_fecha()
        except ValueError:
            return messagebox.showerror("Fecha", "La fecha no es válida (AAAA-MM-DD).")
        try:
            duracion = int(self.ubicacion["duracion_cita"].get())
            if not 5 <= duracion <= 480:
                raise ValueError
        except ValueError:
            return messagebox.showerror("Duración", "La duración debe ser un número de 5 a 480 minutos.")
        cfg = self.app.cfg
        cfg.direccion = self.ubicacion["direccion"].get().strip()
        cfg.link_ubicacion = self.ubicacion["link_ubicacion"].get().strip()
        cfg.duracion_cita = duracion
        base = self.recordar_plantilla("recordatorio", self.caja)   # también guarda la ubicación

        def construir():
            citas = self.cliente().citas(dia.isoformat())
            vigentes = [c for c in citas if c.estado == "confirmada"]
            ds, sin_tel = [], 0
            for c in vigentes:
                clinica = cfg.clinica or "nuestra clínica"
                calendario = plantillas.link_calendario(
                    dia, c.hora, f"Cita en {clinica}", cfg.direccion or cfg.link_ubicacion, cfg.duracion_cita)
                mensaje = plantillas.renderizar(
                    base, direccion=cfg.direccion, link_ubicacion=cfg.link_ubicacion, link_calendario=calendario, nombre=plantillas.primer_nombre(c.contacto) or c.contacto, paciente=c.paciente or c.contacto,
                    fecha=plantillas.fecha_legible(dia), hora=c.hora, clinica=clinica)
                ds.append(Destinatario(c.contacto or c.paciente, c.telefono, mensaje, f"{c.hora} · {c.paciente}", ref=c.id,
                                         meta={"citaId": c.id, "contactoId": c.contacto_id}))
            notas = [f"{len(citas) - len(vigentes)} cita(s) omitidas por estar canceladas, completadas o no-show."] \
                if len(citas) != len(vigentes) else []
            if not (cfg.direccion or cfg.link_ubicacion):
                notas.append("Sin dirección ni link: los mensajes salen sin ubicación.")
            return Lote(f"Recordatorios — {plantillas.fecha_legible(dia)}", "recordatorio", ds,
                        vacio="No hay citas confirmadas para esa fecha.", notas=notas)

        self.app.cargar_lista(construir)


# ── Mensajes y promociones ────────────────────────────────────────────────
class PaginaMensajes(Pagina):
    def armar(self):
        self.adjuntos: list[Path] = []
        t = self.tarjeta("Mensajes personalizados y promociones")
        f = ttk.Frame(t, style="Tarjeta.TFrame")
        f.pack(fill="x", pady=(0, 8))
        ttk.Label(f, text="Tipo:", style="Tarjeta.TLabel").pack(side="left")
        self.tipo = ttk.Combobox(f, state="readonly", width=22, values=[plantillas.NOMBRES["promocion"], plantillas.NOMBRES["libre"]])
        self.tipo.current(0)
        self.tipo.pack(side="left", padx=8)
        self.tipo.bind("<<ComboboxSelected>>", lambda e: self.cambiar_tipo())
        ttk.Label(f, text="Filtrar por nombre:", style="Tarjeta.TLabel").pack(side="left", padx=(16, 0))
        self.filtro = ttk.Entry(f, width=20)
        self.filtro.pack(side="left", padx=8)
        self.holder = ttk.Frame(t, style="Tarjeta.TFrame")
        self.holder.pack(fill="x")
        self.clave = "promocion"
        self.caja = self.plantilla_editor(self.holder, self.clave)
        fa = ttk.Frame(t, style="Tarjeta.TFrame")
        fa.pack(fill="x", pady=(8, 0))
        ttk.Button(fa, text="Adjuntar imagen o PDF…", command=self.elegir_archivos).pack(side="left")
        self.lbl_adj = ttk.Label(fa, text="Sin archivos", style="Tarjeta.Suave.TLabel")
        self.lbl_adj.pack(side="left", padx=8)
        self.sin_registro = tk.BooleanVar(value=False)
        ttk.Checkbutton(t, variable=self.sin_registro, style="Tarjeta.TCheckbutton",
                        text="Incluir contactos SIN registro de consentimiento (solo si ya tienes su autorización)").pack(anchor="w", pady=(8, 0))
        ttk.Button(t, text="Cargar contactos", style="Primario.TButton", command=self.cargar).pack(anchor="w", pady=(10, 0))
        ttk.Label(t, text="Por defecto solo se incluye a quienes aceptaron recibir promociones. "
                          "Quien dijo que NO nunca se incluye.", style="Tarjeta.Suave.TLabel").pack(anchor="w", pady=(6, 0))

    def cambiar_tipo(self):
        self.recordar_plantilla(self.clave, self.caja)
        self.clave = "promocion" if self.tipo.current() == 0 else "libre"
        for w in self.holder.winfo_children():
            w.destroy()
        self.caja = self.plantilla_editor(self.holder, self.clave)

    def elegir_archivos(self):
        rutas = filedialog.askopenfilenames(title="Archivos a adjuntar", filetypes=EXTENSIONES)
        if not rutas:
            return
        grandes = [Path(r).name for r in rutas if Path(r).stat().st_size > MAX_MB * 1024 * 1024]
        if grandes:
            return messagebox.showerror("Archivo muy pesado", f"Pesan más de {MAX_MB} MB: {', '.join(grandes)}")
        self.adjuntos = [Path(r) for r in rutas]
        self.lbl_adj.configure(text=", ".join(p.name for p in self.adjuntos))

    def cargar(self):
        base = self.recordar_plantilla(self.clave, self.caja)
        filtro, tipo, adj = self.filtro.get().strip().lower(), self.clave, list(self.adjuntos)
        con_sin_registro, cfg = self.sin_registro.get(), self.app.cfg

        def construir():
            todos = [c for c in self.cliente().contactos() if filtro in c.nombre_completo.lower()]
            if tipo == "promocion":
                aptos = [c for c in todos if c.acepta_promociones or (c.acepta_promociones is None and con_sin_registro)]
            else:
                aptos = todos
            ds = [Destinatario(c.nombre_completo, c.telefono, plantillas.renderizar(
                base, direccion=cfg.direccion, link_ubicacion=cfg.link_ubicacion,
                nombre=plantillas.primer_nombre(c.nombre), paciente=c.nombre, clinica=cfg.clinica or "nuestra clínica",
                fecha="[fecha]", hora="[hora]"), ref=c.id, adjuntos=list(adj),
                             meta={"contactoId": c.id, "consentimiento": "registrado" if c.acepta_promociones else "sin_registro"})
                  for c in aptos]
            notas = []
            if tipo == "promocion":
                rechazan = sum(1 for c in todos if c.acepta_promociones is False)
                sin = sum(1 for c in todos if c.acepta_promociones is None)
                notas.append(f"Excluidos: {rechazan} que no aceptan promociones"
                             + ("" if con_sin_registro else f" y {sin} sin registro de consentimiento") + ".")
            return Lote("Promociones" if tipo == "promocion" else "Mensaje personalizado", tipo if tipo == "promocion" else "libre",
                        ds, vacio="Ningún contacto cumple (revisa el filtro o el consentimiento).", notas=notas)

        self.app.cargar_lista(construir)


# ── Resultados de estudios ────────────────────────────────────────────────
class PaginaResultados(Pagina):
    def armar(self):
        self.contactos: list = []
        self.archivos: list[Path] = []
        t = self.tarjeta("Enviar resultados de estudios a un paciente")
        f = ttk.Frame(t, style="Tarjeta.TFrame")
        f.pack(fill="x")
        self.busca = ttk.Entry(f, width=26)
        self.busca.pack(side="left")
        self.busca.bind("<Return>", lambda e: self.buscar())
        ttk.Button(f, text="Buscar contacto", command=self.buscar).pack(side="left", padx=8)
        self.combo = ttk.Combobox(f, state="readonly", width=44)
        self.combo.pack(side="left")
        f2 = ttk.Frame(t, style="Tarjeta.TFrame")
        f2.pack(fill="x", pady=8)
        ttk.Label(f2, text="Nombre del paciente (si es distinto al contacto):", style="Tarjeta.TLabel").pack(side="left")
        self.paciente = ttk.Entry(f2, width=28)
        self.paciente.pack(side="left", padx=8)
        self.caja = self.plantilla_editor(t, "resultados", altura=4)
        fa = ttk.Frame(t, style="Tarjeta.TFrame")
        fa.pack(fill="x", pady=(8, 0))
        ttk.Button(fa, text="Elegir archivos de resultados…", command=self.elegir).pack(side="left")
        self.lbl = ttk.Label(fa, text="Sin archivos", style="Tarjeta.Suave.TLabel", wraplength=560)
        self.lbl.pack(side="left", padx=8)
        self.consiente = tk.BooleanVar(value=False)
        ttk.Checkbutton(t, variable=self.consiente, style="Tarjeta.TCheckbutton",
                        text="Confirmo que el paciente (o su tutor) autorizó recibir sus resultados por WhatsApp").pack(anchor="w", pady=(8, 0))
        ttk.Label(t, text="Solo hace falta si el sistema aún no tiene ese consentimiento registrado.",
                  style="Tarjeta.Suave.TLabel").pack(anchor="w")
        ttk.Button(t, text="Preparar envío", style="Primario.TButton", command=self.preparar).pack(anchor="w", pady=(10, 0))
        ttk.Label(t, text="Los resultados son datos de salud: confirma SIEMPRE que el teléfono es de la persona correcta. "
                          "Se manda el mensaje y luego cada archivo, uno por mensaje (cada archivo cuenta para el tope diario).",
                  style="Tarjeta.Suave.TLabel", wraplength=780).pack(anchor="w", pady=(6, 0))

    def buscar(self):
        q = self.busca.get().strip().lower()

        def listo(contactos):
            self.contactos = [c for c in contactos if q in c.nombre_completo.lower()][:50]
            self.combo.configure(values=[f"{c.nombre_completo} · {telefonos.enmascarar(c.telefono)}" for c in self.contactos])
            if self.contactos:
                self.combo.current(0)
            else:
                messagebox.showinfo("Sin resultados", "No hay contactos con ese nombre.")

        self.app.en_segundo_plano("Buscando…", lambda: self.cliente().contactos(q=q), listo)

    def elegir(self):
        rutas = filedialog.askopenfilenames(title="Resultados a enviar", filetypes=EXTENSIONES)
        if not rutas:
            return
        grandes = [Path(r).name for r in rutas if Path(r).stat().st_size > MAX_MB * 1024 * 1024]
        if grandes:
            return messagebox.showerror("Archivo muy pesado", f"Pesan más de {MAX_MB} MB: {', '.join(grandes)}")
        self.archivos = [Path(r) for r in rutas]
        self.lbl.configure(text=", ".join(p.name for p in self.archivos))

    def preparar(self):
        if not self.contactos or self.combo.current() < 0:
            return messagebox.showwarning("Falta el contacto", "Busca y elige a quién se le envía.")
        if not self.archivos:
            return messagebox.showwarning("Faltan archivos", "Elige al menos un archivo de resultados.")
        c = self.contactos[self.combo.current()]
        if c.acepta_resultados is False:
            return messagebox.showerror("Sin autorización", f"{c.nombre_completo} NO autorizó recibir resultados por WhatsApp. "
                                        "Entrégaselos por otro medio.")
        if c.acepta_resultados is None and not self.consiente.get():
            return messagebox.showwarning("Falta el consentimiento", "El sistema no tiene registrada la autorización de esta persona. "
                                          "Pídesela y marca la casilla de confirmación para continuar.")
        base = self.recordar_plantilla("resultados", self.caja)
        mensaje = plantillas.renderizar(base, direccion=self.app.cfg.direccion, link_ubicacion=self.app.cfg.link_ubicacion,
                                        nombre=plantillas.primer_nombre(c.nombre), clinica=self.app.cfg.clinica or "nuestra clínica",
                                        paciente=self.paciente.get().strip() or c.nombre)
        d = Destinatario(c.nombre_completo, c.telefono, mensaje, f"{len(self.archivos)} archivo(s)", adjuntos=list(self.archivos), ref=c.id,
                         meta={"contactoId": c.id, "consentimiento": "registrado" if c.acepta_resultados else "confirmado_en_app"})
        self.app.mostrar_lote(Lote("Entrega de resultados", "resultados", [d], sensible=True,
                                   notas=["Revisa que el nombre y el teléfono correspondan a la persona correcta."]))


# ── Pendientes de la web ──────────────────────────────────────────────────
class PaginaCola(Pagina):
    def armar(self):
        t = self.tarjeta("Pendientes que agendó tu equipo desde el sistema web")
        ttk.Label(t, text="Cuando alguien de tu equipo pulsa «Enviar WhatsApp» en el sistema, el mensaje queda en cola. "
                          "Aquí lo revisas y lo envías; el sistema se entera si salió o falló.",
                  style="Tarjeta.TLabel", wraplength=780, justify="left").pack(anchor="w")
        ttk.Button(t, text="Cargar pendientes", style="Primario.TButton", command=self.cargar).pack(anchor="w", pady=(10, 0))

    @staticmethod
    def _cerrar_trabajo(cli, dest):
        """Avisa al sistema y borra los archivos descargados (datos de salud) pase lo que pase."""
        import shutil
        try:
            cli.reportar(dest.ref, dest.status == "ok", dest.resultado)
        finally:
            shutil.rmtree(config.carpeta_datos() / "descargas" / dest.ref, ignore_errors=True)

    def cargar(self):
        carpeta = config.carpeta_datos() / "descargas"

        def construir():
            cli = self.cliente()
            ds = []
            for j in cli.trabajos_pendientes():
                rutas, nota = [], ""
                for a in j.adjuntos:
                    try:
                        rutas.append(cli.descargar_adjunto(a, carpeta / j.id))
                    except saas.SaasError as exc:
                        rutas.append(carpeta / j.id / a.nombre)   # no existe → el lote lo marca como problema
                        nota = str(exc)
                d = Destinatario(j.contacto or j.telefono, j.telefono, j.mensaje, nota or "Enviado desde el sistema web",
                                 adjuntos=rutas, ref=j.id)
                d.despues = lambda dest, c=cli: self._cerrar_trabajo(c, dest)
                ds.append(d)
            return Lote("Pendientes del sistema web", "cola", ds, vacio="No hay envíos pendientes en el sistema.",
                        sensible=any(d.adjuntos for d in ds))

        self.app.cargar_lista(construir)
