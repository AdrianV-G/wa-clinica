# Contrato del puente con el SaaS

La app de escritorio **solo habla HTTPS saliente** con el SaaS, con el header `x-api-key` de la
clínica (el `Tenant.apiKey` que ya genera `POST /api/configuracion/api-key`). El SaaS nunca se
conecta a la computadora del consultorio y la app nunca toca la base de datos.

`saas_url` incluye el `basePath` de la vertical si lo tiene
(`https://suite.healtmarketingmx.cloud/pediatra`), porque el SaaS monta cada vertical bajo
`NEXT_PUBLIC_BASE_PATH`.

> **Revisado contra `NOM-024-RULES.md` del SaaS (2026-12-15).** Este contrato se rehízo para no
> debilitar la trazabilidad (regla 1 y 6), la retención de 5 años (regla 2 / NOM-004) ni la regla de
> datos a terceros (regla 8). Es un análisis técnico, no una validación legal ni una certificación:
> lo debe revisar quien lleve lo legal de cada vertical. Ningún texto de la app ni del SaaS puede dar
> a entender que WA Clinica está certificada por COFEPRIS (regla 7).

## Principio: el SaaS es la fuente de verdad y de trazabilidad

La app es solo el **transporte**. Todo lo que importa legalmente debe quedar en el SaaS:

| Qué | Dónde queda |
|---|---|
| Que se envió algo a alguien, cuándo, de qué tipo y con qué resultado | `AuditLog` del SaaS (entidad `EnvioWhatsApp`), vía `POST /api/bridge/envios` |
| Los resultados de estudios entregados | **Expediente** del paciente (retención ≥ 5 años, soft-delete), no en la computadora |
| El consentimiento para recibir mensajes | Campos del `Client` con fecha y forma |
| Texto del mensaje y teléfono | **No** viajan en el reporte ni se guardan en la app |

La bitácora local de la app (`envios.log`) y la cola de reportes pendientes son auxiliares: pueden
borrarse y no sustituyen al `AuditLog`.

## Estado contra `saas-administrador-studio-pilates/web`

| Endpoint / cambio | Estado | Lo usa |
|---|---|---|
| `GET  /api/wa-jobs` | ✅ existe | Pendientes de la web |
| `POST /api/wa-jobs/:id/resultado` | ✅ existe y **ya escribe `AuditLog`** | Pendientes de la web |
| `GET/POST /api/configuracion/api-key` | ✅ GET = código de vinculación; POST rota la llave y la deja en `AuditLog` | Conexión |
| `GET  /api/bridge/ping` | ✅ implementado | Conexión |
| `GET  /api/bridge/citas?fecha=` | ✅ implementado | Recordatorios |
| `GET  /api/bridge/contactos` | ✅ implementado (paginado, `q`) | Promociones, Resultados |
| `POST /api/bridge/envios` | ✅ implementado (idempotente, `.strict()`, `AuditLog`) | Todos los envíos |
| `Client.aceptaPromociones/Resultados` + fecha y medio | ✅ modelo, API de alta/edición y casilla en el alta | Promociones, Resultados |
| Rate limit por llave (120/min) | ✅ en memoria (1 instancia; con réplicas → Redis) | Todos |
| Pantalla «Conectar WhatsApp» (código) | ✅ en Configuración | Conexión |
| Edición del consentimiento de un cliente ya creado (UI) | ❌ la API ya lo acepta; falta la pantalla | Promociones, Resultados |
| Adjuntos de resultados en el expediente + `wa-jobs.adjuntos` | ❌ por construir | Resultados |
| Botones de descarga Mac / Windows en «Conectar WhatsApp» | ✅ `web/lib/wa-clinica.ts` (`NEXT_PUBLIC_WA_CLINICA_URL` para cambiar el origen) | Conexión |
| Aviso de privacidad menciona a WhatsApp/Meta | ❌ por hacer (legal) | Legal |

Implementado en el repo del SaaS, rama `feature/bridge-whatsapp` (worktree `wt-bridge-whatsapp`), sin desplegar.
Tests: `web/app/api/bridge/bridge.test.ts`.

**La app no debe usarse con pacientes reales contra un sistema que no tenga `POST /api/bridge/envios`**: los
envíos quedarían sin rastro. La app los guarda en cola local y avisa en pantalla, pero es solo un respaldo.

Una función que el SaaS aún no tiene se muestra como «El sistema no tiene esta función todavía».

## Formas de respuesta

`Content-Type: application/json`. Errores: `401` API key inválida; cualquier otro código con
`{ "error": "texto" }`.

### `GET /api/bridge/ping`
```json
{ "ok": true, "clinica": "Pediatría Dra. Gil", "version": 1 }
```

### `GET /api/bridge/citas?fecha=2026-12-16`
`fecha` en `YYYY-MM-DD`, interpretada en `tenant.timezone`. Devuelve **todas** las citas del día
(la app descarta las que no estén `confirmada`).
```json
{ "citas": [{
  "id": "…", "fecha": "2026-12-16", "hora": "10:30", "estado": "confirmada",
  "paciente": "Mateo Ruiz",
  "contacto": { "id": "…", "nombre": "Laura", "apellido": "Ruiz", "telefono": "5512345678" }
}] }
```
`paciente` es quien se atiende (un hijo, en pediatría); `contacto` es a quien se le escribe
(`Booking.pacienteId → Paciente.clientId → Client`). En Pilates ambos son la misma persona.
No incluir `Booking.notas`, diagnósticos, alergias ni nada clínico (mismo criterio que la regla 8).

### `GET /api/bridge/contactos`
Parámetros opcionales `q` (nombre) y `pagina`/`limite` (máx. 200); la app no necesita traer a todos.
```json
{ "contactos": [{ "id": "…", "nombre": "Laura", "apellido": "Ruiz", "telefono": "5512345678",
                  "aceptaPromociones": true, "aceptaResultados": true }] }
```
Cada bandera: `true` aceptó, `false` pidió que no se le escriba, `null` sin registro.
**La app nunca manda promociones a `false`, ni a `null` salvo casilla explícita; nunca manda
resultados a `false`, y con `null` exige que la persona confirme que ya tiene la autorización.**
Cada llamada se registra en `AuditLog` como lectura de contactos (quién llamó, cuántos devolvió).

### `POST /api/bridge/envios` — registro de cada envío (obligatorio)
La app lo llama **una vez por mensaje intentado** (enviado o con error), justo después de intentarlo.
```json
{
  "envioId": "uuid-v4",              // idempotencia: reintentos con el mismo id NO duplican
  "tipo": "recordatorio | promocion | libre | resultados",
  "estado": "enviado | error",
  "fecha": "2026-12-15T18:04:11+00:00",
  "contactoId": "…",                 // Client
  "citaId": "…",                     // solo recordatorios
  "archivos": ["hemograma.pdf"],     // solo nombres, cuando hay adjuntos
  "consentimiento": "registrado | confirmado_en_app | sin_registro",
  "resultado": "texto corto (motivo del error), sin teléfonos"
}
```
Respuesta `201 { "ok": true }`. Reglas del servidor:
- Validar con zod; **rechazar con 400** si llega `mensaje`, `telefono` o cualquier campo no listado
  (la app nunca los manda; si llegan, algo está mal y no deben quedar en el log).
- Verificar que `contactoId` y `citaId` pertenezcan al tenant de la llave.
- Deduplicar por `envioId` (la app reintenta si no obtuvo respuesta).
- Escribir en `AuditLog` con `registrarAuditLog(...)`: entidad `EnvioWhatsApp`, tipo, contacto,
  consulta/cita referenciada, estado, consentimiento y el actor `puente-whatsapp` del tenant.
- **Nunca** `PATCH`/`DELETE` sobre estos registros (misma regla que `AuditLog`).

Si el SaaS no responde, la app conserva el reporte en `reportes_pendientes.json` (solo ids, tipo,
estado, fecha y nombres de archivo; **sin texto ni teléfono**) y lo reintenta al abrir y antes de
cada lote. Un `4xx` distinto de 401/404/408/429 (p. ej. 400, 422) se considera rechazo definitivo y se descarta.

### `GET /api/wa-jobs` (ya existe) — extensión opcional con archivos
Hoy devuelve `{ jobs: [{ _id, telefono, mensaje, clientId: { nombre, apellido } }] }`. Para enviar
archivos desde la web se añade:
```json
"adjuntos": [{ "nombre": "hemograma.pdf", "url": "/api/wa-jobs/<id>/adjuntos/0", "bytes": 182044 }]
```
La app baja cada `url` con el mismo `x-api-key` (solo si es del propio SaaS), rechaza más de 16 MB y
**borra su copia local** apenas termina el job.

> **Corrección respecto a la versión anterior de este documento:** antes decía que el SaaS debía
> borrar el archivo cuando el job pasara a `enviado`/`error`. Eso era incorrecto: los resultados de
> laboratorio y gabinete son parte del expediente (NOM-004, retención mínima de 5 años). El archivo
> debe vivir en el expediente del paciente, ligado a una `Consulta`, con soft-delete y
> `registrarAuditLog`; el job solo lo **referencia**. Lo único efímero es la copia temporal en la
> computadora del consultorio.

### `POST /api/wa-jobs/:id/resultado` (ya existe)
`{ "estado": "enviado" | "error", "resultadoTexto": "…" }`. **Debe agregar** `registrarAuditLog`
(entidad `EnvioWhatsApp`, `clientId` del job, estado, consulta referenciada si la hay): hoy actualiza
el estado sin dejar rastro, y es el equivalente exacto de `enviar-resumen` (regla 6).

## Resultados de estudios enviados desde la app

La pantalla «Resultados de estudios» envía un archivo que el doctor elige de su computadora. Para que
no se pierda el expediente, el flujo definitivo debe ser:
1. El archivo se carga primero en el **expediente** (SaaS), ligado a una `Consulta`.
2. La app lo descarga vía `wa-jobs` con `adjuntos` y lo envía.
3. `POST /api/bridge/envios` registra la entrega (`tipo: "resultados"`, `archivos`).

Mientras el paso 1 no exista, el envío directo desde disco sigue disponible pero queda registrado
solo como entrega (`archivos` con el nombre), **sin que el archivo esté en el expediente**; el doctor
es responsable de conservarlo ahí. Decisión pendiente: si se bloquea esta ruta hasta tener el paso 1.

## Consentimiento

- `Client.aceptaPromociones` y `Client.aceptaResultados` (`true | false | null`), cada uno con
  `…Fecha` y `…Medio` (casilla en el alta, firma, WhatsApp, etc.).
- La respuesta «BAJA» a una promoción debe poder registrarse en el SaaS (`false`).
- Datos de salud = datos personales sensibles (LFPDPPP): requieren consentimiento expreso. La
  confirmación manual en la app (`confirmado_en_app`) queda registrada en el `AuditLog`, pero no
  sustituye a un consentimiento documentado.

## Llave del puente (hoy: una sola `Tenant.apiKey`, sin identidad de persona)

Riesgos actuales: quien tenga la llave puede leer la cola y, con `contactos`, los teléfonos de todos
los pacientes; y las acciones no se atribuyen a una persona. Mínimo recomendado antes de producción:
1. Llave **exclusiva del puente**, distinta de cualquier otra credencial, solo con acceso a `/api/bridge/*`
   y `/api/wa-jobs*`.
2. **Rotación** y revocación desde Configuración, avisando que la app queda desvinculada al regenerar.
3. Registrar en `AuditLog` las lecturas de `contactos` y `citas`, y el último uso de la llave.
4. Rate limit por llave.
5. Idealmente, un token por usuario/equipo en lugar de uno por clínica, para atribuir acciones a una persona.

> **Dónde guarda la app la llave (desde v0.1.1):** en el llavero del sistema operativo, no en `config.json`.
> Las versiones 0.1.0 la dejaban en `config.json`; al abrir la v0.1.1 se migra sola. Si el llavero no
> responde, cae a `config.json` (permiso 0600) y avisa en pantalla.

## Código de vinculación

El SaaS muestra (Configuración → Conectar WhatsApp) un código `wacl1.` + base64url de
`{"u": "<saas_url>", "k": "<apiKey>", "n": "<clínica>"}`. Referencia: `wa_clinica/config.py::codificar_vinculacion`.
Contiene la llave: mostrarlo una sola vez y tratarlo como contraseña.

## Esbozo de las rutas nuevas (TypeScript, mismo patrón que `wa-jobs`)

```ts
// web/app/api/bridge/envios/route.ts
const schema = z.object({
  envioId: z.string().uuid(),
  tipo: z.enum(["recordatorio", "promocion", "libre", "resultados"]),
  estado: z.enum(["enviado", "error"]),
  fecha: z.string().datetime({ offset: true }),
  contactoId: z.string().min(1),
  citaId: z.string().optional(),
  archivos: z.array(z.string().max(200)).max(20).default([]),
  consentimiento: z.enum(["registrado", "confirmado_en_app", "sin_registro"]).optional(),
  resultado: z.string().max(300).default(""),
}).strict();   // .strict(): un campo extra (mensaje, telefono) → 400

export async function POST(req: NextRequest) {
  try {
    const tenant = await resolveTenantByApiKey(req);
    const d = schema.parse(await req.json());
    const client = await Client.findOne({ _id: d.contactoId, tenantId: tenant._id });
    if (!client) return NextResponse.json({ error: "Contacto no encontrado." }, { status: 422 });   // 422 = rechazo definitivo
    // dedupe por envioId (índice único en una colección EnvioWhatsApp, o en AuditLog.detalle.envioId)
    await registrarAuditLog({ tenantId: tenant._id, entidad: "EnvioWhatsApp", entidadId: client._id,
                              accion: "crear", actor: "puente-whatsapp", detalle: d });
    return NextResponse.json({ ok: true }, { status: 201 });
  } catch (err) { return handleApiError(err); }
}
```
> `404` se reserva para «esta ruta no existe todavía» (la app reintenta más tarde); un contacto que no es del
> tenant se responde `422`, que la app trata como rechazo definitivo y descarta.

`citas` y `contactos` siguen el patrón de `GET /api/bookings`: `Booking.find({ tenantId, fecha: rango })`
con `populate` de `pacienteId → clientId`, mapeando solo los campos del contrato.

## Pruebas que debe tener el SaaS

- `bridge/envios`: 400 con `mensaje`/`telefono`; 422 con contacto de otro tenant; idempotente por `envioId`;
  escribe `AuditLog`.
- `wa-jobs/:id/resultado` escribe `AuditLog`.
- `bridge/citas` y `bridge/contactos` no devuelven `notas`, alergias ni diagnósticos (como `google-calendar.test.ts`).
- No existe ningún `PATCH`/`DELETE` de `EnvioWhatsApp`.
