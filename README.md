# WA Clinica

App de escritorio (Mac y Windows) para que cada clínica del SaaS mande por WhatsApp, desde su propia
computadora: **recordatorios de cita, promociones, mensajes personalizados y resultados de estudios con
archivos adjuntos**. Se vincula al SaaS con la API key de la clínica; no guarda datos de pacientes. La API key se guarda en el llavero del sistema
(Keychain en Mac, Administrador de credenciales en Windows), no en `config.json`.

Nació del motor de envío de `wa-bot-remainder` (recordatorios internos de DESEMPCEO), separado a
propósito: aquí no hay Mongo, n8n ni nada interno, solo el puente con el SaaS
(`../saas-administrador-studio-pilates`).

- **Para el doctor:** [`docs/GUIA_DEL_DOCTOR.md`](docs/GUIA_DEL_DOCTOR.md) — qué hace, qué NO hace, cómo usarla.
- **Para el equipo técnico:** [`docs/CONTRATO_API_SAAS.md`](docs/CONTRATO_API_SAAS.md) — endpoints del SaaS
  (cuáles ya existen y cuáles faltan) y esbozo de las rutas.

## Cómo funciona

```
SaaS (web)  ◄── HTTPS + x-api-key ──  WA Clinica (computadora del consultorio)
 citas, contactos,                      revisa → confirma → Chrome + WhatsApp Web
 cola wa-jobs  ── resultado ◄────────   (pywhatkit + pyautogui)
```

Los recordatorios pueden llevar la ubicación del consultorio y el enlace para agregar la cita a Google
Calendar. La app muestra su versión y descarga la nueva cuando la hay (ver [`HANDOFF.md`](HANDOFF.md)).

La app **pregunta** al SaaS (nunca al revés), arma los mensajes, los muestra uno por uno y solo envía tras
confirmación. Envía simulando clics en WhatsApp Web; por eso la computadora debe estar encendida, con Chrome
y WhatsApp Web vinculado, y sin usar mouse/teclado durante el envío.

## Desarrollo

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q                      # pruebas (51)
.venv/bin/python -m tools.mock_saas                # SaaS de mentira en :8765, API key «clave-de-prueba»
WA_CLINICA_SIMULAR=1 python3 run.py                # la app SIN mandar nada por WhatsApp
```
Para probar contra el mock: en Conexión, dirección `http://127.0.0.1:8765` y API key `clave-de-prueba`.
`WA_CLINICA_HOME=/ruta` cambia la carpeta de datos (config, conteo, bitácora).

## Instaladores

`.github/workflows/construir.yml` genera `WA-Clinica-Mac.zip` y `WA-Clinica-Windows.zip` con PyInstaller al
subir una etiqueta `v*`; los archivos quedan en la Release de GitHub, de donde el SaaS enlaza la descarga.
Los instaladores **no están firmados**: Mac mostrará «desarrollador no identificado» y Windows SmartScreen
avisará (la guía explica cómo abrirlos). Firmarlos requiere Apple Developer ($99/año) y un certificado de código.
