import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .config import Settings, get_settings
from .db import make_engine, make_sessionmaker
from .errors import AppError
from .push import make_pusher
from .routers import auth, content, internal, legal, me, paid, pay, subscriptions, tracking
from .v2_client import FakeV2Client, V2Client, V2Error

log = logging.getLogger("app")


def make_v2(settings: Settings):
    return FakeV2Client() if settings.v2_fake else V2Client(settings.v2_urls, settings.v2_service_token)


def create_app(settings: Settings | None = None, *, engine=None, v2=None, pusher=None) -> FastAPI:
    settings = settings or get_settings()
    engine = engine or make_engine(settings.database_url)
    v2 = v2 or make_v2(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if settings.v2_fake or settings.otp_dev_echo:
            log.warning("DEVELOPMENT MODE: V2_FAKE=%s OTP_DEV_ECHO=%s", settings.v2_fake, settings.otp_dev_echo)
        yield
        await app.state.v2.close()
        await engine.dispose()

    app = FastAPI(title="Ginger app server", lifespan=lifespan)
    app.state.settings = settings
    app.state.sessionmaker = make_sessionmaker(engine)
    app.state.v2 = v2
    app.state.pusher = pusher or make_pusher(settings.send_push)
    app.state.lookup_cache = {}

    @app.exception_handler(AppError)
    async def app_error(request: Request, exc: AppError):
        return JSONResponse({"detail": exc.detail, **exc.extra}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError):
        fields = [".".join(str(p) for p in e["loc"][1:]) for e in exc.errors()]
        return JSONResponse({"detail": "البيانات المدخلة غير صحيحة.", "fields": fields}, status_code=422)

    @app.exception_handler(V2Error)
    async def upstream(request: Request, exc: V2Error):
        log.error("v2 call failed on %s: status=%s", request.url.path, exc.status_code)
        return JSONResponse({"detail": "الخدمة مش متاحة دلوقتي. حاول تاني بعد شوية."}, status_code=502)

    for module in (auth, me, tracking, content, paid, subscriptions, internal):
        app.include_router(module.router, prefix="/api/v1")
    app.include_router(legal.router)  # public web pages, outside the API prefix
    app.include_router(pay.router)
    return app
