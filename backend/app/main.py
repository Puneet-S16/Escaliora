from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import Engine, create_engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.account import router as account_router
from app.analysis import router as analysis_router
from app.auth import router as auth_router
from app.cases import router as cases_router
from app.config import Settings, load_settings
from app.dependencies import Database
from app.drafts import router as drafts_router
from app.evidence import router as evidence_router
from app.handoff import router as handoff_router
from app.models import Complaint, User
from app.nch import router as nch_router
from app.packages import router as packages_router
from app.security import hash_password
from app.storage import collect_discarded_files
from app.workflow import router as workflow_router


def create_app(settings: Settings | None = None, *, engine: Engine | None = None) -> FastAPI:
    settings = settings or load_settings()
    engine = engine or create_engine(
        settings.database_url, pool_pre_ping=True, hide_parameters=True, connect_args={"connect_timeout": 4}
    )

    def clean_private_storage() -> None:
        with Session(engine) as database:
            collect_discarded_files(database, settings.private_storage_root)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await run_in_threadpool(clean_private_storage)
        yield
        app.state.engine.dispose()

    app = FastAPI(
        title="ESCALIORA",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.app_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-Evidence-Name", "X-Evidence-Size"],
        expose_headers=["X-Page-Count", "Content-Disposition"],
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.dummy_hash = hash_password("No user exists for this login")

    @app.middleware("http")
    async def api_headers_and_origin(request: Request, call_next):
        api_request = request.url.path.startswith("/api/v1/")
        if (
            api_request
            and request.method not in {"GET", "HEAD", "OPTIONS"}
            and request.headers.getlist("origin") != [settings.app_origin]
        ):
            response = JSONResponse({"detail": "Request origin is not allowed."}, status_code=403)
        else:
            response = await call_next(request)
        if api_request:
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, _error: RequestValidationError):
        return JSONResponse({"detail": "Check the form fields and try again."}, status_code=422)

    @app.exception_handler(SQLAlchemyError)
    async def database_error(_request: Request, _error: SQLAlchemyError):
        return JSONResponse({"detail": "Database temporarily unavailable. Try again."}, status_code=503)

    @app.get("/health/live")
    def live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    def ready(database: Database) -> dict[str, str]:
        try:
            database.execute(select(User.id).limit(1))
            database.execute(select(Complaint.id).limit(1))
        except SQLAlchemyError as error:
            raise HTTPException(503, "Database is not ready.") from error
        return {"status": "ready"}

    for router in (
        auth_router,
        account_router,
        cases_router,
        evidence_router,
        analysis_router,
        workflow_router,
        drafts_router,
        handoff_router,
        nch_router,
        packages_router,
    ):
        app.include_router(router, prefix="/api/v1")
    return app
