# WA Clinica — qué hace, qué no hace y cómo usarla

Programa para la computadora del consultorio (Mac o Windows) que manda por WhatsApp los mensajes
de tu clínica, tomando los datos de tu sistema web. **Tú ves cada mensaje y confirmas cada envío.**

## Qué puedes hacer

| Función | Qué hace exactamente |
|---|---|
| **Recordatorios** | Trae las citas de un día (por defecto mañana) y arma un mensaje por cita con nombre, paciente, fecha y hora. Salta las canceladas, completadas y no-show. |
| **Mensajes y promociones** | Mensaje igual para varios contactos, o libre. Las promociones solo van a quien aceptó recibirlas. Puede llevar una imagen o PDF (flyer). |
| **Resultados de estudios** | A **una** persona: un mensaje y uno o más archivos (PDF, JPG, PNG, Word, Excel; máx. 16 MB cada uno) que eliges de tu computadora. |
| **Pendientes de la web** | Los envíos que tu equipo dejó en cola desde el sistema («Enviar WhatsApp»). Los revisas, los envías y el sistema se entera si salieron. |
| **Probar con mi número** | Manda el mensaje que estás viendo a TU celular, antes de mandarlo a pacientes. Úsalo siempre la primera vez. |

Cada mensaje se puede **editar a mano** antes de enviar, y puedes **quitar** a quien no quieras de la lista.

## Qué NO hace (importante)

- **No envía solo ni en segundo plano.** Necesita que estés presente: durante el envío la app
  controla el mouse y el teclado.
- **No confirma entrega ni lectura.** «Enviado» significa que la app mandó la orden a WhatsApp Web.
  Si un número no tiene WhatsApp, igual aparece como enviado. Revisa en tu celular si es crítico.
- **No recibe ni contesta mensajes.** Las respuestas llegan a tu WhatsApp normal; las atiende tu equipo.
- **No manda desde la nube.** Si la computadora está apagada, dormida o sin internet, no sale nada.
- **No manda a grupos ni usa WhatsApp Business API.** Es WhatsApp Web normal.
- **No programa envíos futuros.** Cada lote se prepara y se envía en el momento.
- **No guarda datos de pacientes.** Los consulta de tu sistema, los usa en el momento y no los almacena.
  Lo único local: tu configuración, el conteo del día, una bitácora sin textos ni teléfonos completos y,
  si el sistema no respondió, una cola de avisos pendientes (solo identificadores, tipo y fecha).
- **La llave de tu clínica se guarda en el llavero de tu computadora** (Keychain en Mac, Administrador de credenciales en Windows), no en un archivo de texto. Si la mueves de equipo o la regeneras en el sistema, vincula de nuevo.
- **Cada envío queda registrado en tu sistema** (quién, tipo, fecha y resultado; nunca el texto ni el teléfono).
  Si el sistema no responde, la app te lo avisa en pantalla y lo reintenta sola; mientras tanto ese envío no
  aparece en el historial de tu sistema.
- **No guarda los resultados en el expediente.** Los resultados que mandas desde aquí son un archivo de tu
  computadora: consérvalos en el expediente del paciente (NOM-004 exige conservarlos al menos 5 años).

## Requisitos (una sola vez)

1. **Google Chrome** instalado (otro navegador no sirve).
2. **WhatsApp Web ya vinculado** en Chrome: abre web.whatsapp.com y escanea el QR desde tu celular.
   Si tu clínica usa un número distinto al de Chrome «normal», crea un perfil de Chrome para ese
   número y anota su carpeta (en Chrome escribe `chrome://version` → «Ruta del perfil» → el último
   nombre, p. ej. `Profile 2`) para ponerlo en Conexión → «Perfil de Chrome».
3. **Permisos del sistema** (la app mueve el mouse y teclea):
   - **Mac:** Ajustes del Sistema → Privacidad y seguridad → *Accesibilidad* y *Automatización* →
     activa «WA Clinica». Si al abrir dice que viene de un desarrollador no identificado:
     clic derecho sobre la app → Abrir → Abrir.
   - **Windows:** si aparece «Windows protegió tu PC» → *Más información* → *Ejecutar de todos modos*.
4. Pantalla **siempre encendida** durante el envío (desactiva el protector de pantalla/suspensión).

## Primer uso, paso a paso

1. En tu sistema web: **Configuración → Conectar WhatsApp** y copia el *código de vinculación*.
2. Abre WA Clinica → **Conexión** → pega el código → **Vincular**. Debe decir «Vinculada con tu clínica».
3. En Conexión escribe **tu número** (para las pruebas) y pulsa **Guardar ajustes**.
4. Ve a **Recordatorios** → **Cargar citas** → selecciona un mensaje → **Probar con mi número**.
   Comprueba en tu celular que llegó bien.
5. Cuando todo se vea correcto → **Enviar N mensaje(s)** → confirma.
6. **Mientras envía: no toques el mouse ni el teclado**, no cierres la ventana ni Chrome. Cada mensaje tarda
   ~40–60 s más la pausa entre mensajes. Para parar: **Detener** (termina el mensaje en curso).

## Reglas para que WhatsApp no bloquee tu número

WhatsApp puede restringir números que mandan muchos mensajes seguidos a gente que no los tiene guardados,
o que reciben reportes. Esta app automatiza WhatsApp Web, algo que WhatsApp **no autoriza oficialmente**;
úsala con prudencia:

- Respeta el **tope diario** (por defecto 100 desde esta computadora; ajustable). Empieza con pocos
  mensajes al día y sube poco a poco si es un número nuevo.
- No bajes las **pausas** de 45–120 s entre mensajes.
- Manda a **pacientes que ya te conocen**. Nunca a listas compradas.
- Las **promociones** solo a quien las aceptó. Incluye siempre cómo darse de baja («responde BAJA») y
  registra esa baja en tu sistema.
- No mandes lo mismo a decenas de personas idénticamente; usa `[nombre]` para personalizar.

## Datos de salud y privacidad

Resultados de estudios son **datos personales sensibles** (LFPDPPP y NOM-024). Antes de enviarlos:
- Ten el consentimiento del paciente para recibirlos por WhatsApp. Si tu sistema lo tiene registrado como «no»,
  la app no deja enviar; si no hay registro, te pide confirmar que ya lo tienes.
- Esta herramienta **no está certificada por COFEPRIS** ni sustituye tu cumplimiento de NOM-004/NOM-024: es un
  apoyo para comunicarte con tus pacientes. Tu aviso de privacidad debe mencionar que usas WhatsApp (Meta).
- Confirma nombre y teléfono en la pantalla de confirmación (se muestran los últimos 4 dígitos).
- Recuerda que WhatsApp Web conserva el archivo en el chat y en tus dispositivos vinculados.

## Versión y actualizaciones

Abajo a la izquierda se ve la versión y la fecha en que se instaló. Al abrir, la app busca si hay una
más nueva y, si la hay, la descarga a tu carpeta **Descargas** y muestra el botón **Actualizar a X**.
Cierra la app, descomprime el archivo y reemplaza la anterior. No tienes que vincular de nuevo.
(En Mac, si escribe el mensaje pero no lo manda, quita «WA Clinica» de *Accesibilidad* y agrégala otra vez.)

## Palabras entre [corchetes]

| Escribe | Se reemplaza por |
|---|---|
| `[nombre]` | Nombre de quien recibe el mensaje |
| `[paciente]` | Nombre del paciente (puede ser distinto: un hijo) |
| `[fecha]` | Fecha de la cita, ej. «miércoles 16 de diciembre» |
| `[hora]` | Hora de la cita |
| `[clinica]` | Nombre de tu clínica |
| `[direccion]` | Dirección del consultorio |
| `[link_ubicacion]` | Enlace del mapa (lo copias de Google Maps → Compartir) |
| `[link_calendario]` | Enlace para agregar la cita a Google Calendar (solo recordatorios) |

La dirección, el enlace del mapa y la duración de la cita se escriben una vez en **Recordatorios** y
quedan guardados. Si no pones dirección ni enlace, el mensaje sale sin la parte de ubicación.

Si dejas un corchete sin resolver (por ejemplo `[escribe aquí tu oferta]`), la app **no envía** ese
mensaje y te lo marca con ⚠ hasta que lo corrijas.

## Problemas frecuentes

| Síntoma | Causa y solución |
|---|---|
| «El sistema rechazó la API key» | Alguien generó una nueva en el sistema. Copia el código nuevo y vincula otra vez. |
| «El sistema no tiene esta función todavía» | Tu sistema web aún no está actualizado a la versión con el puente. |
| Abre Chrome pero no manda | WhatsApp Web no está vinculado, o está en otro perfil de Chrome. Revisa «Perfil de Chrome». |
| Se abre WhatsApp pero no presiona Enter / no pega el archivo | Falta el permiso de **Accesibilidad** (Mac) o hubo un clic tuyo en medio. Reintenta. |
| «Ya se enviaron los N mensajes de hoy» | Tope diario. Se reinicia a medianoche; puedes subirlo en Conexión, con prudencia. |
| Salió «enviado» pero el paciente dice que no llegó | El número no tiene WhatsApp o está mal escrito en el sistema. WhatsApp Web no avisa. |
| Mensajes en pantalla de otro idioma/con símbolos raros | No toques el teclado durante el envío. |
