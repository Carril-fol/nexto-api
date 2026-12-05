# NEXTO API

API REST de Nexto: una aplicación para trackear las postulaciones de usuarios.
Stack: Python 3.13, FastAPI, SQLAlchemy async + Alembic, fastapi-users (JWT + OAuth Google), Neon (PostgreSQL y bucket S3 vía boto3), uv.

## Comandos
- Instalar: `uv sync`
- Desarrollo: `uv run main.py` (o `uv run fastapi dev`, entrypoint `main:app` en `pyproject.toml`)
- Tests: `uv run pytest` (SQLite en memoria + bucket falso; no tocan la base ni el bucket reales)
- Lint / formato: `uv run ruff check .` / `uv run ruff format .`
- Nueva migración: `uv run alembic revision -m "<descripcion>"` (ver Reglas)
- Aplicar migraciones: `uv run alembic upgrade head`
- Docker: `docker build -t nexto-api .` (el contenedor corre `alembic upgrade head` al arrancar)

El paquete `app/tracker` se instala como `tracker` (hatch), por eso los imports son `from tracker...`.

## Estructura
- `main.py`: levanta uvicorn con `app.app:app`
- `app/app.py`: instancia FastAPI, CORS, middleware de logging, handler de `DomainError` y registro de routers
- `app/tracker/<modulo>/`: `auth` (+ `oauth`), `users`, `applications`, `curriculums`, `interviews`, `stats`
- `app/tracker/shared/`: `core` (configuración `Settings`, base de datos, logger), `base` (`BaseRepository`, `Page`/`PageParams`), `infrastructure` (`mail.py` y `storage.py` para el bucket), `errors.py` (`DomainError`)
- `alembic/versions`: migraciones

## Composición de un módulo
Archivos por rol dentro de `app/tracker/<modulo>/`:
- `models.py`: modelos SQLAlchemy
- `schema.py`: esquemas Pydantic de entrada/salida
- `router.py`: endpoints (`APIRouter` con prefijo `/<modulo>/api/v1`)
- `service.py`: lógica de negocio y validaciones de permisos
- `repository.py`: acceso a datos, hereda de `BaseRepository`
- `dependencies.py`: inyección de repo y service (`<Modulo>ServiceDep`)
- `exceptions.py`: errores del módulo, heredan de `DomainError` (`status_code` + `detail`)
- `helper.py`: funciones de transformación de datos (solo si hacen falta)

Flujo: router → service → repository. Solo el repository habla con la base de datos.
El usuario autenticado se obtiene con `CurrentUser` (`tracker.auth.dependencies`).
El repository solo hace `flush`; el `commit`/`rollback` lo hace `get_async_db` al terminar el request.

## Bucket (curriculums)
- Los archivos se guardan en el bucket `S3_BUCKET` con key `{user_id}/{curriculum_id}.pdf`; la fila guarda esa key en `file_key`.
- Las descargas devuelven una URL firmada; el cliente S3 debe usar `signature_version="s3v4"` (Neon rechaza SigV2).
- boto3 es síncrono: las llamadas de red van con `asyncio.to_thread`.
- Al borrar un usuario, `AuthManager.on_after_delete` borra su prefijo `{user_id}/` del bucket.
- PDFs huérfanos (sin fila): `uv run python -m tracker.curriculums.cleanup` (dry run; `--delete` para borrar). Pensado para correr periódicamente.

## Swagger y Docs
- Para la documentación se usa Swagger (`/docs`); en producción se desactivará para que no se pueda acceder desde ahí.

## Reglas
- Variables de entorno: ver `.env.example`. Nunca leer ni modificar `.env`.
- No aplicar migraciones en producción sin confirmación.
- No usar `alembic revision --autogenerate`: `alembic/env.py` solo importa `Base`, no los modelos, y autogenerate propondría borrar todas las tablas. Escribir las migraciones a mano.
- Validar siempre lo que sube el cliente (tipo, tamaño y contenido de archivos) y que el recurso pertenezca al usuario antes de devolverlo o borrarlo.
