# Nexto API

API REST de **Nexto**, una app gratuita y de código abierto para hacer el seguimiento de tus postulaciones laborales: a qué ofertas aplicaste, en qué estado está cada una, tus entrevistas y qué CV mandaste.

El front (Next.js) está en [Carril-fol/nexto](https://github.com/Carril-fol/nexto).

## Funcionalidades

- **Cuenta:** registro con verificación por mail, login con email o con Google, recuperación de contraseña, cambio de email y de contraseña, y borrado de cuenta con todos sus datos.
- **Postulaciones:** alta, edición y borrado. Cada una guarda estado, prioridad, modalidad, salario, fuente, recruiter, link y CV. Incluye búsqueda, filtros, orden, paginación, conteo por estado, historial de cambios de estado y exportación a Excel.
- **Entrevistas:** agendadas por postulación.
- **CVs:** subida de PDFs (validando tipo, tamaño y contenido) a un bucket S3 y descarga con URL firmada.
- **Estadísticas:** totales por estado y postulaciones por semana.
- **Seguridad:**
  - sesión con JWT en cookie, invalidada al cambiar la contraseña;
  - rate limit en los endpoints sensibles;
  - límite de tamaño de request y headers de seguridad;
  - cada recurso se valida contra su dueño;
  - no se guardan tokens de Google.

## Stack

- Python 3.13, [FastAPI](https://fastapi.tiangolo.com) y [uv](https://docs.astral.sh/uv/)
- SQLAlchemy async + Alembic sobre PostgreSQL ([Neon](https://neon.tech))
- [fastapi-users](https://fastapi-users.github.io/fastapi-users/) (JWT + OAuth de Google)
- Bucket S3 compatible vía boto3
- pytest (SQLite en memoria y bucket falso)

## Cómo correrla

Requisitos: Python 3.13, uv, una base PostgreSQL y un bucket S3 compatible. El login con Google y el envío de mails son opcionales para desarrollo.

1. Instalá las dependencias:
   ```bash
   uv sync
   ```
2. Copiá `.env.example` a `.env` y completá las variables. Cada una está comentada ahí. Para los secretos (`JWT_SECRET`, `RESET_PASSWORD_SECRET`, `VERIFY_SECRET`, `OAUTH_STATE_SECRET`) generá valores aleatorios:
   ```bash
   uv run python -c "import secrets; print(secrets.token_hex(32))"
   ```
3. Creá las tablas:
   ```bash
   uv run alembic upgrade head
   ```
4. Levantá la API en `http://localhost:8000`:
   ```bash
   uv run main.py
   ```
   Con `ENV="development"`, la documentación interactiva queda en `/docs`.

### Docker

```bash
docker build -t nexto-api .
docker run --env-file .env -p 8000:8000 nexto-api
```

El contenedor aplica las migraciones (`alembic upgrade head`) antes de arrancar.

## Desarrollo

| Tarea | Comando |
|---|---|
| Tests | `uv run pytest` |
| Lint | `uv run ruff check .` |
| Formato | `uv run ruff format .` |
| Nueva migración | `uv run alembic revision -m "<descripcion>"` |
| Borrar PDFs huérfanos del bucket | `uv run python -m tracker.curriculums.cleanup` (simulación; `--delete` para borrar) |

Los tests usan SQLite en memoria y un bucket falso: no tocan tu base ni tu bucket.

Las migraciones se escriben a mano. No uses `--autogenerate`: `alembic/env.py` no importa los modelos, así que propondría borrar todas las tablas.

## Estructura

```
main.py                  # levanta uvicorn
app/app.py               # FastAPI, middlewares, handlers de errores y routers
app/tracker/<modulo>/    # auth, users, applications, curriculums, interviews, stats
app/tracker/shared/      # configuración, base de datos, repositorio base, mail y bucket
alembic/versions/        # migraciones
tests/
```

Cada módulo sigue el flujo `router → service → repository`. Solo el repository habla con la base, y el commit lo hace la dependencia de sesión al terminar el request.

## Licencia

[MIT](LICENSE)
