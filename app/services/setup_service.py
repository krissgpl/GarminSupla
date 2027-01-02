from typing import Literal

from app.config import settings as app_settings
from app.services.supla_service import SuplaService
from app.models.api import SetupStatus, WatchStatus
from app.models.setup import SetupForm
from app.models.api.setup import SuplaAvailableItem

from app.models.settings import (
    Settings,
    SuplaSettings,
    WatchDevice,
    WatchItem,
)

from app.stores.settings_store import SettingsStore


class MappingConflict(Exception):
    """The dashboard or source watch belongs to an earlier grant."""


class SetupService:
    """Business logic for the setup wizard."""

    def __init__(
        self,
        store: SettingsStore | None = None,
        supla_service: SuplaService | None = None,
    ) -> None:
        self._store = (
            store if store is not None else SettingsStore()
        )

        self._supla_service = (
            supla_service
            if supla_service is not None
            else SuplaService()
        )

    def save_server(self, form: SetupForm) -> Settings:
        """Save the SUPLA server address."""

        with self._store.oauth_lock():

            settings = self._store.load()

            new_server = str(form.server).rstrip("/")

            if settings.supla.server != new_server:
                settings.supla.server = new_server
                settings.supla.access_token = None
                settings.supla.refresh_token = None
                settings.supla.authorization_revision += 1
            else:
                settings.supla.server = new_server

            self._store.save(settings)

            return settings

    def save_oauth_credentials(
        self,
        *,
        client_id: str,
        client_secret: str,
    ) -> Settings:
        """Save SUPLA OAuth credentials safely."""

        with self._store.oauth_lock():

            client_id = client_id.strip()
            client_secret = client_secret.strip()

            if not client_id or not client_secret:
                raise ValueError(
                    "Both SUPLA OAuth credentials are required."
                )

            settings = self._store.load()

            existing_id = settings.supla.client_id
            existing_secret = settings.supla.client_secret

            if bool(existing_id) != bool(existing_secret):
                raise ValueError(
                    "Existing SUPLA OAuth credentials are incomplete."
                )

            old_client_id = (
                existing_id or app_settings.supla_client_id
            )
            old_client_secret = (
                existing_secret or app_settings.supla_client_secret
            )

            credentials_changed = (
                client_id != old_client_id
                or client_secret != old_client_secret
            )

            settings.supla.client_id = client_id
            settings.supla.client_secret = client_secret

            if credentials_changed:
                settings.supla.access_token = None
                settings.supla.refresh_token = None
                settings.supla.authorization_revision += 1

            self._store.save(settings)

            return settings

    def save_setup(
        self,
        form: SetupForm,
        *,
        client_id: str,
        client_secret: str,
        redirect_uri: str | None = None,
    ) -> Settings:
        """Atomically save SUPLA OAuth configuration."""

        with self._store.oauth_lock():

            client_id = client_id.strip()
            client_secret = client_secret.strip()

            if not client_id:
                raise ValueError(
                    "SUPLA Client ID is required."
                )

            settings = self._store.load()

            stored_id = settings.supla.client_id
            stored_secret = settings.supla.client_secret

            complete_stored_pair = (
                bool(stored_id) == bool(stored_secret)
            )

            if complete_stored_pair:
                previous_id = (
                    stored_id or app_settings.supla_client_id
                )
                previous_secret = (
                    stored_secret or app_settings.supla_client_secret
                )
            else:
                previous_id = stored_id
                previous_secret = stored_secret

            if not client_secret:
                if (
                    not complete_stored_pair
                    or not previous_secret
                    or client_id != previous_id
                ):
                    raise ValueError(
                        "SUPLA Client Secret is required "
                        "when changing Client ID."
                    )

                client_secret = previous_secret

            # Resolve the callback currently used by OAuth.
            previous_redirect_uri = (
                str(settings.supla.redirect_uri)
                if settings.supla.redirect_uri is not None
                else app_settings.supla_redirect_uri
            )

            # None means the caller did not provide a new
            # callback. This preserves existing integrations.
            new_redirect_uri = settings.supla.redirect_uri

            if redirect_uri is not None:
                validated = SuplaSettings.model_validate(
                    {
                        "redirect_uri": redirect_uri.strip(),
                    }
                )

                if validated.redirect_uri is None:
                    raise ValueError(
                        "SUPLA OAuth redirect URI is required."
                    )

                new_redirect_uri = validated.redirect_uri

            effective_redirect_uri = (
                str(new_redirect_uri)
                if new_redirect_uri is not None
                else app_settings.supla_redirect_uri
            )

            if not effective_redirect_uri:
                raise ValueError(
                    "SUPLA OAuth redirect URI is required."
                )

            new_server = str(form.server).rstrip("/")

            configuration_changed = (
                settings.supla.server != new_server
                or client_id != previous_id
                or client_secret != previous_secret
                or effective_redirect_uri != previous_redirect_uri
            )

            settings.supla.server = new_server
            settings.supla.client_id = client_id
            settings.supla.client_secret = client_secret
            settings.supla.redirect_uri = new_redirect_uri

            if configuration_changed:
                settings.supla.access_token = None
                settings.supla.refresh_token = None
                settings.supla.authorization_revision += 1

            self._store.save(settings)

            return settings

    def load_settings(self) -> Settings:
        """Load current application settings."""

        return self._store.load()

    def save_ui_language(
        self,
        language: Literal[
            "auto",
            "pl",
            "en",
        ],
    ) -> str:
        """Persist the dashboard language preference."""

        settings = self._store.load()

        settings.ui.language = language

        self._store.save(settings)

        return settings.ui.language

    def save_ui_theme(
        self,
        theme: Literal[
            "auto",
            "light",
            "dark",
        ],
    ) -> str:
        """Persist the dashboard theme preference."""

        settings = self._store.load()

        settings.ui.theme = theme

        self._store.save(settings)

        return settings.ui.theme

    def get_status(self) -> SetupStatus:
        """Return the current setup status."""

        settings = self._store.load()

        authorized = bool(
            settings.supla.access_token
        )

        setup_completed = bool(
            settings.supla.server
            and authorized
        )

        return SetupStatus(
            server=settings.supla.server,
            authorized=authorized,
        setup_completed=setup_completed,
        )

    @staticmethod
    def _find_watch(
        settings: Settings,
        watch_id: str,
    ) -> WatchDevice | None:
        """Find a Garmin watch by ID."""

        return next(
            (
                watch
                for watch in settings.watches
                if watch.id == watch_id
            ),
            None,
        )

    @staticmethod
    def _build_watch_status(
        watch: WatchDevice | None,
    ) -> WatchStatus:
        """Build safe Garmin watch status information."""

        if watch is None:
            return WatchStatus(
                configured=False,
            )

        return WatchStatus(
            configured=True,
            id=watch.id,
            name=watch.name,
            enabled=watch.enabled,
            device_model=watch.device_model,
            device_id=watch.device_id,
            part_number=watch.part_number,
            firmware_version=watch.firmware_version,
            connect_iq_version=watch.connect_iq_version,
            system_language=watch.system_language,
            application_language=(
                watch.application_language
            ),
            app_version=watch.app_version,
            created_at=watch.created_at,
            last_seen_at=watch.last_seen_at,
            credential_revision=(
                watch.credential_revision
            ),
        )

    def get_watch_statuses(
        self,
    ) -> list[WatchStatus]:
        """Return safe status information for all Garmin watches."""

        settings = self._store.load()

        return [
            self._build_watch_status(
                watch
            )
            for watch in settings.watches
        ]

    def save_watch_name(
        self,
        name: str,
        watch_id: str,
    ) -> WatchStatus | None:
        """Persist the user-defined Garmin watch name."""

        settings = self._store.load()

        watch = self._find_watch(
            settings,
            watch_id,
        )

        if watch is None:
            return None

        watch.name = name

        self._store.save(
            settings
        )

        return self._build_watch_status(
            watch
        )

    def save_watch_application_language(
        self,
        language: Literal[
            "auto",
            "pl",
            "en",
        ],
        watch_id: str,
    ) -> WatchStatus | None:
        """Persist one Garmin watch application language preference."""

        settings = self._store.load()

        watch = self._find_watch(
            settings,
            watch_id,
        )

        if watch is None:
            return None

        watch.application_language = (
            language
        )

        self._store.save(
            settings
        )

        return self._build_watch_status(
            watch
        )

    def delete_watch(
        self,
        watch_id: str,
    ) -> bool:
        """Delete one registered Garmin watch."""

        settings = self._store.load()

        watch = self._find_watch(
            settings,
            watch_id,
        )

        if watch is None:
            return False

        settings.watches = [
            candidate
            for candidate in settings.watches
            if candidate.id != watch_id
        ]

        self._store.save(
            settings
        )

        return True

    def get_watch_items(
        self,
        watch_id: str,
    ) -> list[WatchItem] | None:
        """Return one Garmin watch item configuration."""

        settings = self._store.load()

        watch = self._find_watch(
            settings,
            watch_id,
        )

        if watch is None:
            return None

        if watch.items_revision != settings.supla.authorization_revision:
            return []

        return sorted(
            watch.items,
            key=lambda item: item.order,
        )

    def save_watch_items(
        self,
        items: list[WatchItem],
        watch_id: str,
        *,
        authorization_revision: int,
    ) -> list[WatchItem] | None:
        """Replace one Garmin watch item configuration."""

        settings = self._store.load()
        if authorization_revision != settings.supla.authorization_revision:
            raise MappingConflict()

        watch = self._find_watch(
            settings,
            watch_id,
        )

        if watch is None:
            return None

        sorted_items = sorted(
            items,
            key=lambda item: item.order,
        )

        watch.items_revision = authorization_revision
        watch.items = sorted_items

        self._store.save(
            settings
        )

        return sorted_items

    def copy_watch_items(
        self,
        source_watch_id: str,
        target_watch_id: str,
        *,
        authorization_revision: int,
    ) -> list[WatchItem] | None:
        """Copy watch items between existing Garmin watches."""

        settings = self._store.load()
        if authorization_revision != settings.supla.authorization_revision:
            raise MappingConflict()

        source_watch = self._find_watch(
            settings,
            source_watch_id,
        )

        target_watch = self._find_watch(
            settings,
            target_watch_id,
        )

        if (
            source_watch is None
            or target_watch is None
        ):
            return None

        if source_watch.items_revision != authorization_revision:
            raise MappingConflict()
        target_watch.items_revision = authorization_revision
        copied_items = [
            item.model_copy(
                deep=True
            )
            for item in source_watch.items
        ]

        target_watch.items = (
            copied_items
        )

        self._store.save(
            settings
        )

        return copied_items

    def get_available_supla_items(
        self,
    ) -> list[SuplaAvailableItem]:
        """Return currently available SUPLA watch items."""

        return self._supla_service.get_available_watch_items()
