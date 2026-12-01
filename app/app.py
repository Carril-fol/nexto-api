from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from tracker.applications.router import router as applications_router
from tracker.auth.oauth.router import router as oauth_router
from tracker.auth.router import router as auth_router
from tracker.curriculums.router import router as curriculums_router

from tracker.shared.core.config import settings
from tracker.shared.errors import DomainError
from tracker.shared.core.logger import LoggingMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
    allow_headers=["*"],
)
app.add_middleware(LoggingMiddleware)


@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


app.include_router(applications_router)
app.include_router(auth_router)
app.include_router(oauth_router)
app.include_router(curriculums_router)
