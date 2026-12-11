
import hashlib
import hmac
import json
from collections.abc import Callable
from typing import TypeVar

from app.clients.supla_client import SuplaClient
from app.config import settings as app_settings
from app.exceptions.supla import UnauthorizedError, ApiError
from app.models.oauth import OAuthToken
from app.models.settings import Settings
from app.stores.settings_store import SettingsStore


T = TypeVar("T")


class OAuthBindingError(ApiError):
    """The OAuth context is no longer valid."""


class OAuthService:
    """Business logic for the SUPLA OAuth flow."""

    def __init__(
        self,
        store: SettingsStore | None = None,
    ) -> None:
        self._settings_store = (
            store if store is not None else SettingsStore()
        )

    @staticmethod
    def _client_credentials(
        settings: Settings,
    ) -> tuple[str, str]:
        """Resolve saved credentials or legacy environment settings."""

        client_id = settings.supla.client_id
        client_secret = settings.supla.client_secret

        if client_id and client_secret:
            return client_id, client_secret

        if client_id or client_secret:
            raise ValueError(
                "Incomplete SUPLA OAuth client credentials."
            )

        legacy_id = app_settings.supla_client_id
        legacy_secret = app_settings.supla_client_secret

        if legacy_id and legacy_secret:
            return legacy_id, legacy_secret

        if legacy_id or legacy_secret:
            raise ValueError(
                "Incomplete legacy SUPLA OAuth "
                "client credentials."
            )

        raise ValueError(
            "SUPLA OAuth client credentials "
            "are not configured."
        )

    @staticmethod
    def _redirect_uri(
        settings: Settings,
    ) -> str:
        """Resolve saved or legacy OAuth callback."""

        if settings.supla.redirect_uri is not None:
            return str(settings.supla.redirect_uri)

        legacy_redirect_uri = (
            app_settings.supla_redirect_uri
        )

        if legacy_redirect_uri:
            return legacy_redirect_uri

        raise ValueError(
            "SUPLA OAuth redirect URI "
            "is not configured."
        )


    def _authorization_binding(
        self,
        config: Settings,
    ) -> str:
        """Fingerprint the effective OAuth authorization."""

        client_id, client_secret = (
            self._client_credentials(config)
        )

        payload = json.dumps(
            [
                config.supla.authorization_revision,
                config.supla.server,
                client_id,
                client_secret,
                self._redirect_uri(config),
                app_settings.supla_scope,
            ],
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")

        return hmac.new(
            app_settings.admin_session_secret.encode(
                "utf-8"
            ),
            b"garminsupla-oauth-binding-v1\\x00"
                + payload,
            hashlib.sha256,
        ).hexdigest()

    def begin_bound_authorization(
        self,
        state: str,
    ) -> tuple[str, str]:
        """Build URL and binding from one snapshot."""

        config = self._settings_store.load()

        binding = self._authorization_binding(
            config
        )

        client_id, _ = self._client_credentials(
            config
        )

        client = SuplaClient(
            server=config.supla.server,
        )

        url = client.build_authorize_url(
            state=state,
            client_id=client_id,
            redirect_uri=self._redirect_uri(config),
        )

        return url, binding

    def begin_authorization(
        self,
        state: str,
    ) -> str:
        """Compatibility entry point."""

        url, _ = self.begin_bound_authorization(
            state
        )

        return url


    def complete_authorization(
        self,
        code: str,
        *,
        expected_binding: str | None = None,
    ) -> None:
        """Complete authorization without stale config writes."""

        with self._settings_store.oauth_lock():
            settings = self._settings_store.load()

            if expected_binding is not None:
                try:
                    actual = self._authorization_binding(
                        settings
                    )
                except ValueError:
                    raise OAuthBindingError(
                        "OAuth configuration incomplete."
                    ) from None
                if not hmac.compare_digest(
                    actual.encode('ascii'),
                    expected_binding.encode('utf-8'),
                ):
                    raise OAuthBindingError(
                        "OAuth authorization changed."
                    )

            client_id, client_secret = (
                self._client_credentials(settings)
            )

            client = SuplaClient(
                server=settings.supla.server,
            )

            token = client.exchange_code(
                code=code,
                client_id=client_id,
                client_secret=client_secret,
                redirect_uri=self._redirect_uri(settings),
            )

            self._settings_store.persist_oauth_tokens(
                settings.supla,
                token,
                reauthorize=True,
            )


    def refresh_access_token(self) -> OAuthToken:
        """Explicitly refresh the current OAuth authorization."""

        with self._settings_store.oauth_lock():
            settings = self._settings_store.load()

            return self._refresh_locked(settings)

    def _refresh_locked(
        self,
        settings: Settings,
    ) -> OAuthToken:
        """Refresh while the caller owns the OAuth lock."""

        if not settings.supla.refresh_token:
            raise ApiError(
                "SUPLA refresh token is missing."
            )

        try:
            client_id, client_secret = (
                self._client_credentials(settings)
            )
        except ValueError:
            raise ApiError(
                "SUPLA OAuth configuration incomplete."
            ) from None

        client = SuplaClient(
            server=settings.supla.server,
        )

        token = client.refresh_token(
            refresh_token=settings.supla.refresh_token,
            client_id=client_id,
            client_secret=client_secret,
        )

        self._settings_store.persist_oauth_tokens(
            settings.supla,
            token,
        )

        return token

    @staticmethod
    def _same_authorization(
        first: Settings,
        second: Settings,
    ) -> bool:

        a = first.supla
        b = second.supla

        return (
            a.authorization_revision
                == b.authorization_revision
            and a.server == b.server
            and a.client_id == b.client_id
            and a.client_secret == b.client_secret
            and a.redirect_uri == b.redirect_uri
        )

    def get_access_token(self) -> str:
        settings = self._settings_store.load()

        if not settings.supla.access_token:
            raise ValueError("Access token is missing.")

        return settings.supla.access_token



    def execute_supla_operation(
        self,
        operation_name: str,
        *args,
        authorization: Settings | None = None,
        **kwargs,
    ):
        """Bind the destination and token to one snapshot."""

        allowed = {
            "get_iodevices",
            "get_channels",
            "get_scenes",
            "execute_channel_action",
            "execute_scene_action",
        }

        if operation_name not in allowed:
            raise ValueError("Unsupported SUPLA operation.")

        observed = self._settings_store.load()

        if (
            authorization is not None
            and not self._same_authorization(
                authorization, observed
            )
        ):
            raise ApiError(
                "SUPLA authorization changed. "
                "Retry the operation."
            )

        if not observed.supla.access_token:
            raise ApiError(
                "SUPLA authorization unavailable."
            )

        client = SuplaClient(
            server=observed.supla.server,
        )

        operation = getattr(client, operation_name)

        return self._execute_observed(
            observed, operation, *args, **kwargs
        )

    def execute_with_token_refresh(
        self,
        operation: Callable[..., T],
        *args,
        **kwargs,
    ) -> T:
        """Compatibility entry point for supplied callables."""

        observed = self._settings_store.load()

        return self._execute_observed(
            observed, operation, *args, **kwargs
        )

    def _execute_observed(
        self,
        observed: Settings,
        operation: Callable[..., T],
        *args,
        **kwargs,
    ) -> T:

        access_token = observed.supla.access_token

        if not access_token:
            raise ValueError("Access token is missing.")

        try:
            return operation(
                access_token, *args, **kwargs
            )

        except UnauthorizedError:
            pass

        with self._settings_store.oauth_lock():
            current = self._settings_store.load()

            if not self._same_authorization(
                observed,
                current,
            ):
                raise ApiError(
                    "SUPLA authorization changed. "
                    "Retry the operation."
                )

            if (
                current.supla.token_revision
                    != observed.supla.token_revision
                or current.supla.access_token
                    != observed.supla.access_token
                or current.supla.refresh_token
                    != observed.supla.refresh_token
            ):
                access_token = current.supla.access_token

            else:
                token = self._refresh_locked(current)
                access_token = token.access_token

            if not access_token:
                raise ApiError(
                    "SUPLA authorization unavailable."
                )

            return operation(
                access_token, *args, **kwargs
            )
