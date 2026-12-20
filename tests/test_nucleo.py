import threading
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest

from tools.mock_saas import API_KEY, crear_servidor
from wa_clinica import actualizacion, config, envio, limite, plantillas, saas, telefonos


class LlaveroFalso:
    """Llavero en memoria: las pruebas nunca tocan el llavero real del equipo."""
    def __init__(self):
        self.datos = {}

    def get_password(self, servicio, usuario):
        return self.datos.get((servicio, usuario))

    def set_password(self, servicio, usuario, valor):
        self.datos[(servicio, usuario)] = valor

    def delete_password(self, servicio, usuario):
        import keyring.errors
        if (servicio, usuario) not in self.datos:
            raise keyring.errors.PasswordDeleteError("no existe")
        del self.datos[(servicio, usuario)]


@pytest.fixture(autouse=True)
def datos_aislados(tmp_path, monkeypatch):
    import keyring
    monkeypatch.setenv("WA_CLINICA_HOME", str(tmp_path))
    monkeypatch.setenv("WA_CLINICA_SIMULAR", "1")
    falso = LlaveroFalso()
    monkeypatch.setattr(keyring, "get_password", falso.get_password)
    monkeypatch.setattr(keyring, "set_password", falso.set_password)
    monkeypatch.setattr(keyring, "delete_password", falso.delete_password)
    return falso


@pytest.fixture
def servidor():
    srv = crear_servidor(0)
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    yield srv
    srv.shutdown()


def cfg_para(srv, key=API_KEY):
    return config.Config(saas_url=f"http://127.0.0.1:{srv.server_address[1]}", api_key=key,
                         pausa_min=0, pausa_max=0)


# ── teléfonos ─────────────────────────────────────────────────────────────
@pytest.mark.parametrize("entrada,esperado", [
    ("55 1234 5678", "525512345678"),
    ("(55) 1234-5678", "525512345678"),
    ("+52 1 55 1234 5678", "525512345678"),
    ("5215512345678", "525512345678"),
    ("525512345678", "525512345678"),
    ("0015551234567", "15551234567"),
])
def test_normalizar(entrada, esperado):
    assert telefonos.normalizar(entrada) == esperado


@pytest.mark.parametrize("malo", ["", "123", "abc", "55123", "1" * 20])
def test_normalizar_invalido(malo):
    with pytest.raises(telefonos.TelefonoInvalido):
        telefonos.normalizar(malo)


# ── plantillas ────────────────────────────────────────────────────────────
def test_variables_sin_resolver_detecta_corchetes():
    t = plantillas.renderizar(plantillas.DE_FABRICA["promocion"], nombre="Ana", clinica="Clínica X")
    assert plantillas.variables_sin_resolver(t) == ["[escribe aquí tu oferta]"]


def test_recordatorio_se_completa():
    t = plantillas.renderizar(plantillas.DE_FABRICA["recordatorio"], nombre="Laura", paciente="Mateo",
                              clinica="C", fecha=plantillas.fecha_legible(date(2026, 12, 16)), hora="09:00",
                              direccion="Calle 1", link_ubicacion="https://maps.app.goo.gl/x",
                              link_calendario="https://calendar.google.com/x")
    assert plantillas.variables_sin_resolver(t) == []
    assert "Te envío la ubicación:\nCalle 1\nhttps://maps.app.goo.gl/x" in t
    assert "miércoles 16 de diciembre" in t


def _recordatorio(**opcionales):
    return plantillas.renderizar(plantillas.DE_FABRICA["recordatorio"], nombre="Laura", paciente="Mateo",
                                 clinica="C", fecha="lunes 1", hora="09:00", **opcionales)


def test_recordatorio_sin_ubicacion_quita_el_parrafo_completo():
    t = _recordatorio(direccion="", link_ubicacion="", link_calendario="")
    assert "ubicación" not in t and "calendario" not in t
    assert plantillas.variables_sin_resolver(t) == []


def test_recordatorio_con_solo_el_link_no_deja_linea_vacia():
    t = _recordatorio(direccion="", link_ubicacion="https://maps/x", link_calendario="")
    assert "Te envío la ubicación:\nhttps://maps/x\n\n" in t


def test_opcional_vacio_junto_a_datos_de_la_cita_no_borra_el_parrafo():
    t = plantillas.renderizar("Hola [nombre], estamos en [direccion].", nombre="Ana", direccion="")
    assert plantillas.variables_sin_resolver(t) == ["[direccion]"]


def test_link_de_calendario():
    url = plantillas.link_calendario(date(2026, 12, 31), "23:30", "Cita en Óptica & Co", "Calle 1", 45)
    q = parse_qs(urlparse(url).query)
    assert q["dates"] == ["20261231T233000/20270101T001500"]
    assert q["text"] == ["Cita en Óptica & Co"] and q["location"] == ["Calle 1"]
    assert q["ctz"] == ["America/Mexico_City"]
    assert plantillas.link_calendario(date(2026, 12, 31), "sin hora", "x") == ""


def test_el_texto_de_fabrica_anterior_guardado_se_actualiza():
    viejo = plantillas.ANTERIORES["recordatorio"][0]
    assert plantillas.texto_de("recordatorio", {"recordatorio": viejo}) == plantillas.DE_FABRICA["recordatorio"]
    assert plantillas.texto_de("recordatorio", {"recordatorio": "Mi texto"}) == "Mi texto"


# ── vinculación ───────────────────────────────────────────────────────────
def test_codigo_vinculacion_ida_y_vuelta():
    codigo = config.codificar_vinculacion("https://x.cloud/pediatra/", "abc123", "Clínica Ñ")
    assert config.decodificar_vinculacion(codigo) == ("https://x.cloud/pediatra", "abc123", "Clínica Ñ")


@pytest.mark.parametrize("malo", ["", "hola", "wacl1.%%%", "wacl1.e30"])
def test_codigo_invalido(malo):
    with pytest.raises(config.ConfigError):
        config.decodificar_vinculacion(malo)


def test_config_se_guarda_y_ignora_campos_desconocidos(tmp_path):
    config.guardar(config.Config(saas_url="https://a", api_key="k", limite_diario=50))
    (tmp_path / "config.json").write_text('{"saas_url": "https://b", "campo_viejo": 1}', encoding="utf-8")
    c = config.cargar()
    assert c.saas_url == "https://b" and c.api_key == "k"   # la llave viene del llavero


def test_api_key_va_al_llavero_y_no_al_archivo(tmp_path, datos_aislados):
    assert config.guardar(config.Config(saas_url="https://a", api_key="llave-secreta")) is True
    assert "llave-secreta" not in (tmp_path / "config.json").read_text(encoding="utf-8")
    assert datos_aislados.datos[(config.SERVICIO_LLAVERO, config.USUARIO_LLAVERO)] == "llave-secreta"
    assert config.cargar().api_key == "llave-secreta"


def test_migra_la_llave_de_versiones_anteriores(tmp_path, datos_aislados):
    (tmp_path / "config.json").write_text('{"saas_url": "https://a", "api_key": "vieja"}', encoding="utf-8")
    assert config.cargar().api_key == "vieja"
    assert "vieja" not in (tmp_path / "config.json").read_text(encoding="utf-8")
    assert datos_aislados.datos[(config.SERVICIO_LLAVERO, config.USUARIO_LLAVERO)] == "vieja"


def test_sin_llavero_cae_al_archivo_y_avisa(tmp_path, monkeypatch):
    import keyring

    def roto(*a, **k):
        raise RuntimeError("sin llavero")
    monkeypatch.setattr(keyring, "set_password", roto)
    monkeypatch.setattr(keyring, "get_password", roto)
    assert config.guardar(config.Config(saas_url="https://a", api_key="k")) is False
    assert config.cargar().api_key == "k"


def test_desvincular_borra_la_llave_del_llavero(datos_aislados):
    config.guardar(config.Config(saas_url="https://a", api_key="k"))
    config.guardar(config.Config(saas_url="https://a", api_key=""))
    assert (config.SERVICIO_LLAVERO, config.USUARIO_LLAVERO) not in datos_aislados.datos


# ── cliente del SaaS contra el mock ───────────────────────────────────────
def test_ping_y_citas(servidor):
    s = saas.Saas(cfg_para(servidor))
    assert s.ping() == "Consultorio de Prueba"
    manana = (date.today() + timedelta(days=1)).isoformat()
    citas = s.citas(manana)
    assert [c.hora for c in citas] == ["09:00", "10:30", "12:00"]
    assert citas[0].contacto == "Laura Ruiz" and citas[0].paciente == "Mateo Ruiz"


def test_api_key_mala(servidor):
    with pytest.raises(saas.SaasError, match="API key"):
        saas.Saas(cfg_para(servidor, key="mala")).ping()


def test_endpoint_inexistente_explica(servidor):
    with pytest.raises(saas.SaasError, match="todavía"):
        saas.Saas(cfg_para(servidor))._pedir("GET", "/api/bridge/nada")


def test_sin_conexion():
    cfg = config.Config(saas_url="http://127.0.0.1:1", api_key="k")
    with pytest.raises(saas.SaasError, match="conectar"):
        saas.Saas(cfg).ping()


def test_sin_vincular():
    with pytest.raises(config.ConfigError):
        saas.Saas(config.Config())


def test_contactos_consentimiento(servidor):
    c = saas.Saas(cfg_para(servidor)).contactos()
    assert [x.acepta_promociones for x in c] == [True, False, None]


def test_cola_y_reporte(servidor):
    s = saas.Saas(cfg_para(servidor))
    jobs = s.trabajos_pendientes()
    assert len(jobs) == 1 and jobs[0].contacto == "Laura Ruiz"
    s.reportar(jobs[0].id, True, "ok")
    assert s.trabajos_pendientes() == []
    assert servidor.estado["resultados"]["j1"]["estado"] == "enviado"


# ── envío (simulado) y tope ───────────────────────────────────────────────
def test_lote_envia_y_cuenta(tmp_path):
    cfg = config.Config(limite_diario=10, pausa_min=0, pausa_max=0)
    archivo = tmp_path / "estudio.pdf"
    archivo.write_bytes(b"%PDF")
    ds = [envio.Destinatario("A", "5512345678", "Hola"),
          envio.Destinatario("B", "5598765432", "Hola con archivo", adjuntos=[archivo])]
    envio.enviar_lote(ds, cfg, "prueba")
    assert [d.status for d in ds] == ["ok", "ok"]
    assert limite.enviados_hoy() == 3          # 1 texto + 1 texto + 1 archivo
    linea = (tmp_path / "envios.log").read_text(encoding="utf-8")
    assert "5512345678" not in linea and "••••5678" in linea and "Hola" not in linea


def test_lote_respeta_tope():
    cfg = config.Config(limite_diario=2, pausa_min=0, pausa_max=0)
    ds = [envio.Destinatario(str(i), "5512345678", "Hola") for i in range(4)]
    envio.enviar_lote(ds, cfg, "prueba")
    assert [d.status for d in ds] == ["ok", "ok", None, None]   # pendientes, no error


def test_lote_no_manda_con_problemas():
    cfg = config.Config(pausa_min=0, pausa_max=0)
    ds = [envio.Destinatario("A", "123", "Hola"),
          envio.Destinatario("B", "5512345678", "Oferta: [escribe aquí tu oferta]"),
          envio.Destinatario("C", "5512345678", "  "),
          envio.Destinatario("D", "5512345678", "Hola", adjuntos=["/no/existe.pdf"])]
    envio.enviar_lote(ds, cfg, "prueba")
    assert all(d.status == "error" for d in ds)
    assert limite.enviados_hoy() == 0


def test_lote_detener():
    cfg = config.Config(pausa_min=0, pausa_max=0)
    ds = [envio.Destinatario(str(i), "5512345678", "Hola") for i in range(3)]
    paradas = iter([False, True])
    envio.enviar_lote(ds, cfg, "prueba", debe_parar=lambda: next(paradas, True))
    assert [d.status for d in ds] == ["ok", None, None]


def test_gancho_despues_se_llama_y_su_fallo_no_tumba_el_lote():
    cfg = config.Config(pausa_min=0, pausa_max=0)
    visto = []
    def bueno(d): visto.append(d.nombre)
    def malo(d): raise RuntimeError("sin internet")
    ds = [envio.Destinatario("A", "5512345678", "Hola", despues=malo),
          envio.Destinatario("B", "5512345678", "Hola", despues=bueno)]
    envio.enviar_lote(ds, cfg, "prueba")
    assert visto == ["B"] and ds[0].status == "ok" and "no se pudo avisar" in ds[0].resultado


def test_conteo_se_reinicia_otro_dia():
    limite.sumar(5, hoy=date(2026, 1, 1))
    assert limite.enviados_hoy(date(2026, 1, 1)) == 5
    assert limite.enviados_hoy(date(2026, 1, 2)) == 0


def test_log_de_pywhatkit_queda_desactivado(tmp_path, monkeypatch):
    pytest.importorskip("pywhatkit")
    monkeypatch.chdir(tmp_path)
    envio.silenciar_log_pywhatkit()
    from pywhatkit.core import log
    log.log_message(None, "+525512345678", "resultado de laboratorio")
    assert not (tmp_path / "PyWhatKit_DB.txt").exists()


# ── reporte de envíos al SaaS (trazabilidad) ──────────────────────────────
def _dest(tipo_meta=None, **kw):
    d = envio.Destinatario("Laura Ruiz", "5512345678", "Hola, resultado de glucosa 95", **kw)
    d.meta = tipo_meta or {"contactoId": "k1", "citaId": "c1"}
    return d


def test_reporte_no_lleva_mensaje_ni_telefono():
    from wa_clinica import reportes
    d = _dest()
    d.status, d.resultado = "error", "Teléfono no válido: «5512345678»"
    carga = reportes.armar(d, "recordatorio")
    crudo = str(carga)
    assert "5512345678" not in crudo and "glucosa" not in crudo
    assert carga["contactoId"] == "k1" and carga["citaId"] == "c1" and carga["estado"] == "error"


def test_cada_envio_queda_en_el_saas_una_sola_vez(servidor):
    from wa_clinica import reportes
    cfg = cfg_para(servidor)
    ds = [_dest(), _dest({"contactoId": "k2"})]
    envio.enviar_lote(ds, cfg, "recordatorio", al_intentar=lambda d, t: reportes.reportar(cfg, d, t))
    envios = servidor.estado["envios"]
    assert [e["contactoId"] for e in envios] == ["k1", "k2"] and all(e["estado"] == "enviado" for e in envios)
    assert reportes.pendientes() == 0


def test_si_el_saas_cae_se_guarda_y_se_reintenta_sin_duplicar(servidor):
    from wa_clinica import reportes
    buena = cfg_para(servidor)
    caida = config.Config(saas_url="http://127.0.0.1:1", api_key=API_KEY, pausa_min=0, pausa_max=0)
    d = _dest(); d.status, d.resultado = "ok", "Enviado"
    aviso = reportes.reportar(caida, d, "resultados")
    assert "NO quedó registrado" in aviso and reportes.pendientes() == 1
    assert reportes.reintentar(caida) == 1                      # sigue caído: se conserva
    assert reportes.reintentar(buena) == 0 and len(servidor.estado["envios"]) == 1
    reportes.reintentar(buena)
    assert len(servidor.estado["envios"]) == 1                  # no se duplica


def test_reporte_rechazado_por_invalido_no_se_reintenta_para_siempre(servidor):
    from wa_clinica import reportes
    cfg = cfg_para(servidor)
    reportes._escribir([{"envioId": "x", "tipo": "libre", "estado": "raro", "fecha": "2026-01-01"}])
    assert reportes.reintentar(cfg) == 0 and reportes.pendientes() == 0


def test_cola_web_y_pruebas_no_se_reportan_por_este_camino(servidor):
    from wa_clinica import reportes
    d = _dest(); d.status = "ok"
    assert reportes.reportar(cfg_para(servidor), d, "cola") == "" and servidor.estado["envios"] == []
    d.status = None
    assert reportes.reportar(cfg_para(servidor), d, "libre") == "" and servidor.estado["envios"] == []


def test_contactos_recorre_todas_las_paginas_y_filtra_en_servidor(servidor):
    servidor.estado["por_pagina"] = 2
    servidor.estado["contactos"] += [{"id": f"x{i}", "nombre": f"Extra{i}", "apellido": "Z", "telefono": "5511111111",
                                      "aceptaPromociones": True, "aceptaResultados": None} for i in range(5)]
    s = saas.Saas(cfg_para(servidor))
    assert len(s.contactos()) == 8
    assert [c.nombre for c in s.contactos(q="extra3")] == ["Extra3"]


# ── versión y actualizaciones ─────────────────────────────────────────────
class Respuesta:
    def __init__(self, datos=None, cuerpo=b""):
        self.datos, self.cuerpo = datos, cuerpo

    def raise_for_status(self):
        pass

    def json(self):
        return self.datos

    def iter_content(self, n):
        yield self.cuerpo

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Sesion:
    def __init__(self, respuesta):
        self.respuesta = respuesta

    def get(self, url, **kw):
        return self.respuesta


def _release(tag, origen=actualizacion.ORIGEN_DESCARGAS):
    return Respuesta({"tag_name": tag, "assets": [
        {"name": "WA-Clinica-Mac.zip", "size": 4, "browser_download_url": origen + tag + "/WA-Clinica-Mac.zip"}]})


def test_la_marca_de_instalacion_se_conserva_hasta_cambiar_de_version():
    uno, dos = datetime(2026, 1, 1, 10, 0), datetime(2026, 2, 2, 11, 0)
    assert actualizacion.marca_instalacion("0.1.3", uno) == uno
    assert actualizacion.marca_instalacion("0.1.3", dos) == uno
    assert actualizacion.marca_instalacion("0.1.4", dos) == dos


def test_solo_avisa_de_versiones_mas_nuevas_y_de_nuestro_repo(monkeypatch):
    monkeypatch.setattr(actualizacion.sys, "platform", "darwin")
    assert actualizacion.buscar_nueva("0.1.9", Sesion(_release("v0.1.10"))).version == "0.1.10"
    assert actualizacion.buscar_nueva("0.1.3", Sesion(_release("v0.1.3"))) is None
    assert actualizacion.buscar_nueva("0.2.0", Sesion(_release("v0.1.9"))) is None
    assert actualizacion.buscar_nueva("0.1.0", Sesion(_release("v0.2.0", "https://otro.example/"))) is None


def test_descarga_completa_o_nada(tmp_path, monkeypatch):
    monkeypatch.setattr(actualizacion.sys, "platform", "darwin")
    nueva = actualizacion.Nueva("0.1.4", "https://x/a.zip", 4)
    with pytest.raises(ValueError):
        actualizacion.descargar(nueva, tmp_path, Sesion(Respuesta(cuerpo=b"ab")))
    assert list(tmp_path.glob("WA-*")) == []
    with pytest.raises(ValueError):
        actualizacion.descargar(actualizacion.Nueva("0.1.4", "u", 4, "0" * 64), tmp_path, Sesion(Respuesta(cuerpo=b"abcd")))
    ruta = actualizacion.descargar(nueva, tmp_path, Sesion(Respuesta(cuerpo=b"abcd")))
    assert ruta.name == "WA-Clinica-Mac-0.1.4.zip" and ruta.read_bytes() == b"abcd"
    assert list(tmp_path.glob("*.part")) == []
