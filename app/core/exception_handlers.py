from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse

from app.exceptions import (
    AdminAuthenticationRequired,
    ApiError,
    GateStateUnavailableError,
    RefreshTokenError,
    UnauthorizedError,
)


def _is_watch_request(request: Request) -> bool:
    path = request.scope.get("path", "")
    root = request.scope.get("root_path", "")
    if root and path.startswith(root + "/"):
        path = path[len(root):]
    return path.startswith("/api/v1/watch/")


def register_exception_handlers(app: FastAPI) -> None:

    @app.exception_handler(AdminAuthenticationRequired)
    async def admin_authentication_required_handler(
        request: Request,
        exc: AdminAuthenticationRequired,
    ):
        return RedirectResponse(
            url="/login",
            status_code=303,
        )

    @app.exception_handler(RefreshTokenError)
    async def refresh_token_handler(
        request: Request,
        exc: RefreshTokenError,
    ):
        if _is_watch_request(request):
            return JSONResponse(
                status_code=503,
                headers={"Cache-Control": "no-store"},
                content={
                    "error": "supla_oauth_expired",
                    "message": "SUPLA authorization unavailable.",
                },
            )
        return JSONResponse(
            status_code=401,
            content={
                "error": "oauth_expired",
                "message": (
                    "Authorization has expired. "
                    "Please authorize GarminSupla again."
                ),
            },
        )

    @app.exception_handler(UnauthorizedError)
    async def unauthorized_handler(
        request: Request,
        exc: UnauthorizedError,
    ):
        if _is_watch_request(request):
            return JSONResponse(
                status_code=502,
                headers={"Cache-Control": "no-store"},
                content={
                    "error": "supla_unauthorized",
                    "message": "SUPLA rejected the request.",
                },
            )
        return JSONResponse(
            status_code=401,
            content={
                "error": "unauthorized",
                "message": "Unauthorized.",
            },
        )

    @app.exception_handler(GateStateUnavailableError)
    async def gate_state_unavailable_handler(
        request: Request,
        exc: GateStateUnavailableError,
    ):
        return JSONResponse(
            status_code=409,
            content={
                "error": "gate_state_unavailable",
                "message": str(exc),
            },
        )

    @app.exception_handler(ApiError)
    async def api_error_handler(
        request: Request,
        exc: ApiError,
    ):
        return JSONResponse(
            status_code=502,
            content={
                "error": "supla_api_error",
                "message": str(exc),
            },
        )
