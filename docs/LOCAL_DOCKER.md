# Entorno local reproducible con Docker Compose

Esta configuración es exclusivamente local. Se combina con el Compose base y no modifica el despliegue, sus puertos, redes, volúmenes ni secretos.

## Preparación

Desde la raíz del repositorio:

```powershell
Copy-Item .env.local.example .env.local
```

Edite `.env.local` y complete valores nuevos y privados para `POSTGRES_PASSWORD`, `JWT_ACCESS_SECRET` (mínimo 32 caracteres), `PUBLIC_TRACKING_HMAC_SECRET` (mínimo 32 caracteres) y `LOCAL_ADMIN_PASSWORD` (mínimo 12 caracteres).

`.env.local` está ignorado por Git. No reutilice secretos ni credenciales de QA o producción.

## Inicio

```powershell
docker compose --env-file .env.local -f docker-compose.yml -f docker-compose.local.yml up -d --build
```

Compose crea su red por sí mismo: no ejecute `docker network create` ni `docker network connect`. PostgreSQL no publica ningún puerto al host. El backend queda sólo en `http://localhost:8000` (en loopback).

Al iniciar, Compose espera PostgreSQL, ejecuta `alembic upgrade head`, crea o actualiza la cuenta local indicada por `LOCAL_ADMIN_USERNAME` y finalmente levanta el backend. Los volúmenes quedan aislados bajo el proyecto Compose `correspondencia-local`.

## Verificación

```powershell
docker compose --env-file .env.local -f docker-compose.yml -f docker-compose.local.yml ps
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/health/database

$body = @{ username = '<LOCAL_ADMIN_USERNAME>'; password = '<LOCAL_ADMIN_PASSWORD>' } | ConvertTo-Json
Invoke-RestMethod http://localhost:8000/auth/login -Method Post -ContentType 'application/json' -Body $body
```

La respuesta de login contiene un access token y una cookie de refresh local. Para revisar migraciones:

```powershell
docker compose --env-file .env.local -f docker-compose.yml -f docker-compose.local.yml run --rm migrate alembic current
```

## Detener

```powershell
docker compose --env-file .env.local -f docker-compose.yml -f docker-compose.local.yml down
```

Este comando conserva datos locales. Para eliminar sólo los volúmenes de este entorno local, use `down -v` sobre el mismo comando Compose; no use comandos globales de poda Docker.
