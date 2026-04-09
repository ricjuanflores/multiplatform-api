# Decisiones de diseño

---

## 1. Multi-tenant: base y esquema compartidos

**Decisión:** Una sola base PostgreSQL y un solo esquema; el aislamiento lógico es por `ForeignKey` a `Platform` y restricciones como `UniqueConstraint(platform, email)` en la cuenta de usuario.

**Alternativas que consideré:**

- **Base de datos por plataforma:** fuerte aislamiento operativo, pero migraciones N veces, backups y despliegue más complejos para este alcance.
- **Esquema por plataforma:** sigue multiplicando migraciones y complica operaciones globales.

**Por qué los descarté:** El requerimiento pide el mismo email en varias plataformas y reglas configurables. El modelo _shared DB + shared schema_ bien aplicado (filtrar siempre por usuario/plataforma) es suficiente para este caso.

---

## 2. Identidad: `PlatformUser` (cuenta por plataforma) en lugar de email único global

**Decisión:** Modelo de usuario personalizado (`AUTH_USER_MODEL`) con `platform_id` + `email` únicos, y `username` interno para cumplir requisitos de Django.

**Alternativas:**

- **Email único en todo el sistema:** impide el requisito “mismo email en distintas plataformas”.
- **Usuario global + tabla `Membership`:** obliga a otro lugar para credenciales por plataforma o a un flujo de login distinto al pedido (email + password + plataforma en un solo paso).

**Por qué elegí esta opción:** El login del enunciado es explícitamente por **email + contraseña + plataforma**; una fila de cuenta por `(platform, email)` con hash de contraseña en el mismo modelo alinea el dominio con Django (`set_password`, validadores, JWT por usuario, etc).

---

## 3. Reglas de negocio por plataforma: `JSONField` + validación en código

**Decisión:** Campo `Platform.rules` como JSON documentado (`max_devices`, `allow_inactive_login`) con constantes en `core/platform_rules.py`, valores por defecto al leer (`merge_with_defaults`) y validación al escribir (`coerce_and_validate_rules`)

**Alternativas:**

- **Columnas fijas por regla:** tipado fuerte y consultas SQL simples, pero cada regla nueva implica migración.
- **Tabla `PlatformRule`:** normalizado y auditable, pero más tablas y joins para un MVP de 2–3 días.

**Por qué JSON + validación:** El enunciado pide reglas configurables **sin modificar código** al añadir claves; JSON con validación centralizada equilibra flexibilidad y control de tipos. El coste es documentar claves y validar.

---

## 4. Autenticación JWT y alcance por plataforma

**Decisión:** SimpleJWT con serializer de login que recibe `email`, `password` y `platform` (slug); backend de autenticación que resuelve `(email, platform)`; claims `platform_id` y `platform_slug` en el token; permiso que comprueba coherencia claim–usuario en las peticiones

**Alternativas:**

- **Solo `user_id` en el token:** más simple, pero menos explícito para depurar.
- **Sesiones server-side:** válidas, pero el requisito es JWT.

**Por qué tome esta decisión:** El token debe ser interpretable como “sesión de esta plataforma”; los claims contribuyen a esto.

---

## 5. Sistema de notificaciones (extensible)

**Decisión:** Enum `NotificationEvent`, función única `notify(event, **payload)` y un handler inicial que registra en log. El registro de usuario llama a `notify` tras persistir la cuenta.

**Alternativas:**

- **Solo `print` en la vista:** cumple el MVP pero no escala ni nombra eventos.
- **Solo señales Django sin capa de eventos:** acopla a signals y dificulta listar tipos de evento.

**Extensión prevista:** Nuevos valores en `NotificationEvent`, nuevos handlers (Celery).

---

## 6. Si el sistema tuviera ~1 millón de usuarios

Cambios a realizar:

- **Base de datos:** Cuando los tenants son muy desiguales en tamaño o carga transaccional, shared DB + shared schema podria volverse insuficiente por el problema de noisy neighbors. Una solución consistente es migrar a database per tenant, ya que separate schema mejora el aislamiento lógico pero sigue compartiendo los mismos recursos físicos de la base de datos. Aunque esto implica mayor complejidad operativa, sin embargo ofrece mejor aislamiento, escalado independiente y control por tenant, esto igual habria que evaluarlo por el costo operativo que conlleva.
- **Lecturas:** Caché (Redis) para reglas de plataforma poco cambiantes.
- **Escrituras críticas:** la creación de dispositivos ya usa transacción y bloqueo del usuario; a escala habría que agregar límites o colas para altas masivas.
- **JWT:** tiempos de vida cortos, refresh rotativo, revocación/blacklist si se requiere.
- **Observabilidad:** métricas, trazas y alertas antes de optimizar a ciegas.

---

## 7. Qué movería primero a un microservicio **FastAPI**

**Candidato:** Un servicio pequeño de **consulta de dispositivos** (alta frecuencia, validación de IP, batch)

**Por qué:** FastAPI encaja bien en endpoints con validación Pydantic y async para evitar un posible cuello de botella; separar el microservicio de dispositivos reduce el riesgo de saturar el proceso web de Django.
