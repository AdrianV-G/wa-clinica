"""SaaS de mentira con la forma de docs/CONTRATO_API_SAAS.md, para desarrollar y
probar la app sin tocar producción ni mandar nada real.

    python3 -m tools.mock_saas          # escucha en http://127.0.0.1:8765
    API key de prueba: clave-de-prueba

Úsalo con WA_CLINICA_SIMULAR=1 para que tampoco se abra WhatsApp.
"""
from __future__ import annotations

import json
import threading
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

API_KEY = "clave-de-prueba"


def datos_iniciales() -> dict:
    manana = (date.today() + timedelta(days=1)).isoformat()
    return {
        "clinica": "Consultorio de Prueba",
        "citas": [
            {"id": "c1", "fecha": manana, "hora": "09:00", "estado": "confirmada", "paciente": "Mateo Ruiz",
             "contacto": {"id": "k1", "nombre": "Laura", "apellido": "Ruiz", "telefono": "5512345678"}},
            {"id": "c2", "fecha": manana, "hora": "10:30", "estado": "confirmada", "paciente": "Sofía Pérez",
             "contacto": {"id": "k2", "nombre": "Marco", "apellido": "Pérez", "telefono": "5598765432"}},
            {"id": "c3", "fecha": manana, "hora": "12:00", "estado": "cancelada", "paciente": "Ana Gil",
             "contacto": {"id": "k3", "nombre": "Ana", "apellido": "Gil", "telefono": "5500000000"}},
        ],
        "contactos": [
            {"id": "k1", "nombre": "Laura", "apellido": "Ruiz", "telefono": "5512345678", "aceptaPromociones": True, "aceptaResultados": True},
            {"id": "k2", "nombre": "Marco", "apellido": "Pérez", "telefono": "5598765432", "aceptaPromociones": False, "aceptaResultados": None},
            {"id": "k3", "nombre": "Ana", "apellido": "Gil", "telefono": "5500000000", "aceptaPromociones": None, "aceptaResultados": False},
        ],
        "jobs": [
            {"_id": "j1", "telefono": "5512345678", "mensaje": "Hola Laura, tu consulta quedó agendada.",
             "clientId": {"nombre": "Laura", "apellido": "Ruiz"}, "estado": "pendiente", "adjuntos": []},
        ],
        "resultados": {},
        "envios": [],
    }


def crear_servidor(puerto: int = 8765, datos: "dict | None" = None) -> ThreadingHTTPServer:
    estado = datos if datos is not None else datos_iniciales()

    class Manejador(BaseHTTPRequestHandler):
        def log_message(self, *a):  # silencio
            pass

        def _json(self, codigo: int, cuerpo: dict):
            crudo = json.dumps(cuerpo).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(crudo)))
            self.end_headers()
            self.wfile.write(crudo)

        def _autorizado(self) -> bool:
            if self.headers.get("x-api-key") != API_KEY:
                self._json(401, {"error": "API key inválida."})
                return False
            return True

        def do_GET(self):
            if not self._autorizado():
                return
            url = urlparse(self.path)
            q = parse_qs(url.query)
            if url.path == "/api/bridge/ping":
                return self._json(200, {"ok": True, "clinica": estado["clinica"], "version": 1})
            if url.path == "/api/bridge/citas":
                fecha = q.get("fecha", [""])[0]
                return self._json(200, {"citas": [c for c in estado["citas"] if c["fecha"] == fecha]})
            if url.path == "/api/bridge/contactos":
                pag = int(q.get("pagina", ["1"])[0]); lim = estado.get("por_pagina", 200); busq = q.get("q", [""])[0].lower()
                todos = [c for c in estado["contactos"] if busq in f"{c['nombre']} {c['apellido']}".lower()]
                parte = todos[(pag - 1) * lim: pag * lim]
                return self._json(200, {"contactos": parte, "pagina": pag, "hayMas": len(parte) == lim})
            if url.path == "/api/wa-jobs":
                return self._json(200, {"jobs": [j for j in estado["jobs"] if j["estado"] == "pendiente"]})
            self._json(404, {"error": "no existe"})

        def do_POST(self):
            if not self._autorizado():
                return
            partes = urlparse(self.path).path.strip("/").split("/")
            if len(partes) == 4 and partes[:2] == ["api", "wa-jobs"] and partes[3] == "resultado":
                largo = int(self.headers.get("Content-Length", 0))
                cuerpo = json.loads(self.rfile.read(largo) or b"{}")
                for j in estado["jobs"]:
                    if j["_id"] == partes[2]:
                        j["estado"] = cuerpo["estado"]
                        estado["resultados"][partes[2]] = cuerpo
                        return self._json(200, {"job": j})
                return self._json(404, {"error": "Job no encontrado."})
            if urlparse(self.path).path == "/api/bridge/envios":
                largo = int(self.headers.get("Content-Length", 0))
                c = json.loads(self.rfile.read(largo) or b"{}")
                faltan = [k for k in ("envioId", "tipo", "estado", "fecha") if not c.get(k)]
                if faltan or c["estado"] not in ("enviado", "error") or "mensaje" in c or "telefono" in c:
                    return self._json(400, {"error": f"Reporte inválido: {faltan or 'campos no permitidos'}"})
                if not any(e["envioId"] == c["envioId"] for e in estado["envios"]):   # idempotente
                    estado["envios"].append(c)
                return self._json(201, {"ok": True})
            self._json(404, {"error": "no existe"})

    servidor = ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
    servidor.estado = estado  # type: ignore[attr-defined]
    return servidor


if __name__ == "__main__":
    srv = crear_servidor()
    print("Mock SaaS en http://127.0.0.1:8765  (API key: clave-de-prueba)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        threading.Thread(target=srv.shutdown).start()
