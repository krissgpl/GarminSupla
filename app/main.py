import mimetypes

from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from app.services.setup_service import MappingConflict
from app.core.exception_handlers import register_exception_handlers

from app.api.admin_auth import (
    require_admin,
    require_admin_web,
)

from app.config import settings

from app.routers.api import (
    pairing,
    setup,
    watch,
)

from app.routers.web import (
    admin_auth,
    dashboard,
    oauth,
    setup as web_setup,
)

mimetypes.add_type("font/woff", ".woff", strict=True)
mimetypes.add_type("font/woff2", ".woff2", strict=True)

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

register_exception_handlers(app)


@app.exception_handler(MappingConflict)
async def mapping_conflict(request, exc):
    return JSONResponse(
        status_code=409,
        content={"message": "SUPLA authorization changed. Reload and select items again."},
    )


app.mount(
    "/static",
    StaticFiles(directory="static"),
    name="static",
)

app.mount(
    "/watch-icons",
    StaticFiles(
        directory="connectiq/GarminSupla/resources/drawables"
    ),
    name="watch-icons",
)

API_PREFIX = "/api/v1"

app.include_router(
    admin_auth.router,
)

app.include_router(
    setup.router,
    prefix=API_PREFIX,
    dependencies=[Depends(require_admin)],
)

app.include_router(
    watch.router,
    prefix=API_PREFIX,
)

app.include_router(
    web_setup.router,
    dependencies=[Depends(require_admin_web)],
)

app.include_router(
    pairing.router,
    prefix=API_PREFIX,
)

app.include_router(
    oauth.router,
)

app.include_router(
    dashboard.router,
    dependencies=[Depends(require_admin_web)],
)
