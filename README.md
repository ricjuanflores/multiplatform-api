# multiplatform-api

API REST con Django y JWT: varias plataformas comparten la misma base de datos. Las decisiones de diseño están en [DECISIONS.md](./DECISIONS.md).

---

## Cómo levantar el proyecto

\*\*Con Docker

```bash
docker compose up -d --build
```

Al arrancar, la app ya aplica migraciones. Cuando `web` esté arriba, datos de demo opcionales:

```bash
docker compose exec web python manage.py seed
```

Abre la API en `http://127.0.0.1:8000/`.

---

## Seed (usuarios de prueba)

El comando se puede repetir; no duplica filas que ya existan.

```bash
docker compose exec web python manage.py seed
```

Tras el seed: plataformas `platform-a` y `platform-b`; usuario `alice@seed.local` en ambas con contraseña `secret` (solo desarrollo); dos dispositivos de ejemplo para Alice en `platform-a`.

---

## Probar la API en unos comandos

1. **Token** (tras el seed, usa `alice@seed.local` / `secret` / `platform-a`):

```bash
curl -s -X POST http://127.0.0.1:8000/api/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@seed.local","password":"secret","platform":"platform-a"}'
```

2. **Listar dispositivos**:

```bash
curl -s http://127.0.0.1:8000/api/devices/ \
  -H "Authorization: Bearer ACCESS_TOKEN"
```

3. **Renovar access token**:

```bash
curl -s -X POST http://127.0.0.1:8000/api/auth/token/refresh/ \
  -H "Content-Type: application/json" \
  -d '{"refresh":"REFRESH_TOKEN"}'
```

Otros endpoints: `POST /api/auth/register/` (registro), `GET`/`POST /api/devices/`

---

## Tests

```bash
docker compose exec web python manage.py test
```

---

## Producción

Imagen de referencia: [Dockerfile.prod](./Dockerfile.prod).
