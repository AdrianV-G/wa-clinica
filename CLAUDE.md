# CLAUDE.md — wa-clinica

## Qué es
App de escritorio Tkinter (Mac/Windows) que conecta el SaaS `../saas-administrador-studio-pilates` con el
WhatsApp de cada clínica, vía pywhatkit. Derivada de `../wa-bot-remainder` (interno DESEMPCEO) pero **sin
Mongo, n8n ni nada de ese repo**: no copies cosas de allá sin pensarlo.

## Mapa
- `wa_clinica/config.py` — config local (`carpeta_datos()`), código de vinculación `wacl1.`.
- `wa_clinica/saas.py` — cliente HTTP del puente (`x-api-key`). Contrato en `docs/CONTRATO_API_SAAS.md`.
- `wa_clinica/envio.py` — **única** ruta de envío (`enviar_uno`/`enviar_lote`), tope diario, bitácora.
- `wa_clinica/limite.py`, `telefonos.py`, `plantillas.py` — tope local, normalización MX, variables `[x]`.
- `wa_clinica/actualizacion.py` — versión instalada y descarga de la Release nueva. Publicar: ver `HANDOFF.md`.
- `wa_clinica/gui*.py` — Tkinter. Toda sección arma un `Lote` y termina en `VistaEnvio` (revisar + confirmar).
- `tools/mock_saas.py` — SaaS falso con la forma del contrato. `WA_CLINICA_SIMULAR=1` evita abrir WhatsApp.

## Reglas
- **Nunca enviar sin confirmación humana por lote** y sin mostrar cada mensaje. No agregues envío automático.
- Todo envío pasa por `envio.enviar_uno` (cuenta contra el tope). No agregues otro camino ni la Cloud API.
- **Datos de salud:** no loguear teléfonos completos ni textos (la bitácora usa `••••1234`); pywhatkit escribe
  `PyWhatKit_DB.txt` en claro → `silenciar_log_pywhatkit()` lo desactiva, no lo quites. Los adjuntos descargados
  de la cola se borran al terminar (`PaginaCola._cerrar_trabajo`) y al arrancar.
- **Trazabilidad (NOM-024):** todo envío (salvo pruebas a mi número y la cola web, que reporta por wa-jobs) se reporta a
  `POST /api/bridge/envios` vía `reportes.py`: sin texto ni teléfono, con `envioId` idempotente y cola local de reintentos.
  No agregues un camino de envío que no pase por `enviar_lote(al_intentar=…)` ni mandes mensaje/teléfono en el reporte.
- Resultados de estudios: la copia en el expediente (SaaS) es la que cuenta; aquí solo se borra la copia temporal.
- Promociones: nunca a `aceptaPromociones is False`; a `None` solo con la casilla explícita.
- Un mensaje con `[corchetes]` sin resolver no se envía.
- No modifiques el SaaS desde aquí sin pedirlo: es otro repo con despliegue por vertical y varias ramas.
- Tests: `.venv/bin/python -m pytest -q`. La prueba de GUI de punta a punta requiere pantalla (ver README).
- La API key vive en el llavero del sistema (`config.py`, paquete `keyring`), nunca en `config.json` ni en logs. Las pruebas usan un llavero falso: no toques el real.
