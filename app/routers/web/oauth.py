import hashlib
import hmac
import secrets

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from fastapi.responses import RedirectResponse
from itsdangerous import (
    BadData,
    URLSafeTimedSerializer,
)

from app.api.admin_auth import (
    SESSION_COOKIE,
    require_admin_web,
)
from app.config import settings
from app.models.admin import AdminAccount
from app.services.oauth_service import (
    OAuthBindingError,
    OAuthService,
)


router = APIRouter(tags=["OAuth"])

oauth_service = OAuthService()

OAUTH_STATE_COOKIE = "garminsupla_oauth_state"
OAUTH_STATE_MAX_AGE = 10 * 60


def _serializer():
    return URLSafeTimedSerializer(
        settings.admin_session_secret,
        salt="garminsupla-oauth-state-v2",
        signer_kwargs={
            "digest_method": hashlib.sha256,
        },
    )


def _session_binding(session: str) -> str:
    return hmac.new(
        settings.admin_session_secret.encode("utf-8"),
        b"garminsupla-oauth-session-v1\\x00"
            + session.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _invalid_state():
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid OAuth state.",
    )


def _admin_session(request: Request) -> str:
    session = request.cookies.get(SESSION_COOKIE)

    if not session:
        raise _invalid_state()

    return session


@router.get("/oauth/login")
def login(
    request: Request,
    admin: AdminAccount = Depends(require_admin_web),
) -> RedirectResponse:
    """Start an authorization bound to this session."""

    session = _admin_session(request)

    state = secrets.token_urlsafe(32)

    try:
        url, binding = (
            oauth_service.begin_bound_authorization(
                state=state,
            )
        )
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="OAuth configuration incomplete.",
        ) from None

    signed = _serializer().dumps({
        "state": state,
        "session": _session_binding(session),
        "binding": binding,
    })

    response = RedirectResponse(url=url)

    response.set_cookie(
        key=OAUTH_STATE_COOKIE,
        value=signed,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=OAUTH_STATE_MAX_AGE,
        path="/oauth",
    )

    response.headers["Cache-Control"] = "no-store"

    return response


@router.get("/oauth/callback")
def callback(
    request: Request,
    code: str,
    state: str,
    admin: AdminAccount = Depends(require_admin_web),
) -> RedirectResponse:
    """Reject stale or unbound OAuth callbacks."""

    session = _admin_session(request)

    signed = request.cookies.get(OAUTH_STATE_COOKIE)

    if not signed:
        raise _invalid_state()

    try:
        payload = _serializer().loads(
            signed,
            max_age=OAUTH_STATE_MAX_AGE,
        )

    except BadData:
        raise _invalid_state() from None

    if (
        not isinstance(payload, dict)
        or set(payload) != {
            "state", "session", "binding"
        }
        or not all(
            isinstance(value, str)
            for value in payload.values()
        )
    ):
        raise _invalid_state()

    if not hmac.compare_digest(
        payload["state"].encode("utf-8"),
        state.encode("utf-8"),
    ):
        raise _invalid_state()

    if not hmac.compare_digest(
        payload["session"].encode("utf-8"),
        _session_binding(session).encode("ascii"),
    ):
        raise _invalid_state()

    try:
        oauth_service.complete_authorization(
            code=code,
            expected_binding=payload["binding"],
        )

    except OAuthBindingError:
        raise _invalid_state() from None

    response = RedirectResponse(
        url="/dashboard",
        status_code=303,
    )

    response.delete_cookie(
        key=OAUTH_STATE_COOKIE,
        path="/oauth",
        secure=True,
        httponly=True,
        samesite="lax",
    )

    response.headers["Cache-Control"] = "no-store"

    return response
