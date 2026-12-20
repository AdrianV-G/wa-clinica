# HANDOFF — WA Clinica (2026-12-19)

## Estado
- Versión publicada: **0.1.3** (`main`, etiqueta `v0.1.3`, Release con instaladores de Mac y Windows).
- 51 pruebas pasan; la compilación en CI incluye la autoprueba del llavero en ambos sistemas.
- Los SaaS con puente enlazan `releases/latest`, así que ofrecen la última versión sin desplegar la web.

## Cambios recientes
- **0.1.2:** dirección, link de ubicación y duración de la cita en *Recordatorios*; el mensaje incluye la
  ubicación y el enlace «Agregar a Google Calendar» (`plantillas.link_calendario`).
  El título del evento lleva solo el nombre de la clínica: nada del paciente.
- **0.1.3:** versión y fecha de instalación a la vista (`instalacion.json`); al abrir busca una Release más
  nueva, la descarga a Descargas y muestra «Actualizar a X» (`actualizacion.py`). No se reemplaza sola.

## Publicar una versión
1. Subir `__version__` en `wa_clinica/__init__.py`.
2. `.venv/bin/python -m pytest -q`, commit y push a `main`.
3. `git tag vX.Y.Z && git push origin vX.Y.Z`. CI falla si la etiqueta no coincide con `__version__`.
4. No marcar como última una Release sin los dos `.zip`: las apps instaladas y los SaaS la usan.

## Sin probar
- Envío real por WhatsApp Web con la versión instalada, y que los enlaces abran en el celular.
- Los instaladores publicados en una computadora de consultorio.
- El botón «Actualizar a X» de principio a fin (se podrá al publicar la siguiente versión).

## Pendiente
- La app **no detecta** si WhatsApp Web está sin sesión: puede marcar «Enviado» sin que salga nada.
- Instaladores sin firmar (avisos del sistema; en Mac puede pedir otra vez Accesibilidad al actualizar).
- Instalaciones 0.1.2 o anteriores no avisan de versiones nuevas: hay que actualizarlas a mano una vez.
