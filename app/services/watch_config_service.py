from app.models.settings import (
    Settings,
    WatchItem,
)
from app.stores.settings_store import SettingsStore
from app.services.supla_service import SuplaService


class WatchConfigService:
    def __init__(self) -> None:
        self._settings_store = SettingsStore()
        self._supla_service = SuplaService()

    def get_settings(self) -> Settings:
        return self._settings_store.load()

    def get_item_statuses(
        self,
        items: list[WatchItem],
        *,
        authorization: Settings | None = None,
    ) -> dict[str, tuple[bool, str]]:
        if authorization is None:
            authorization = self._settings_store.load()
        channels = self._supla_service.get_channels_with_state(
            authorization=authorization
        )
        scenes = self._supla_service.get_scenes(
            authorization=authorization
        )

        channels_by_id = {
            channel.get("id"): channel
            for channel in channels
        }

        scenes_by_id = {
            scene.get("id"): scene
            for scene in scenes
        }

        statuses: dict[str, tuple[bool, str]] = {}

        for item in items:
            statuses[item.id] = self._get_item_status(
                item,
                channels_by_id,
                scenes_by_id,
            )

        return statuses

    def _get_item_status(
        self,
        item: WatchItem,
        channels_by_id: dict,
        scenes_by_id: dict,
    ) -> tuple[bool, str]:
        if item.type == "gate":
            if (
                not item.status_enabled
                or item.sensor_channel_id is None
            ):
                return False, "unknown"

            sensor = channels_by_id.get(
                item.sensor_channel_id
            )

            if sensor is None:
                return False, "unknown"

            connected = (
                sensor.get("connected") is True
            )

            if not connected:
                return False, "unknown"

            state = sensor.get("state")

            if not isinstance(state, dict):
                return True, "unknown"

            hi = state.get("hi")

            if hi is True:
                return True, "closed"

            if hi is False:
                return True, "opened"

            return True, "unknown"

        if item.type in ("light", "switch"):
            channel = channels_by_id.get(
                item.supla_id
            )

            if channel is None:
                return False, "unknown"

            connected = (
                channel.get("connected") is True
            )

            if not connected:
                return False, "unknown"

            state = channel.get("state")

            if not isinstance(state, dict):
                return True, "unknown"

            is_on = state.get("on")

            if is_on is True:
                return True, "on"

            if is_on is False:
                return True, "off"

            return True, "unknown"

        if item.type in ("roller_shutter", "awning"):
            channel = channels_by_id.get(
                item.supla_id
            )

            if channel is None:
                return False, "unknown"

            connected = (
                channel.get("connected") is True
            )

            if not connected:
                return False, "unknown"

            state = channel.get("state")

            if not isinstance(state, dict):
                return True, "unknown"

            shut = state.get("shut")

            if not isinstance(shut, (int, float)):
                return True, "unknown"

            if shut == 0:
                if item.type == "awning":
                    return True, "collapsed"

                return True, "opened"

            if shut == 100:
                if item.type == "awning":
                    return True, "expanded"

                return True, "closed"

            return True, f"{round(shut)}%"

        if item.type == "scene":
            scene = scenes_by_id.get(
                item.supla_id
            )

            if scene is None:
                return False, ""

            if scene.get("enabled") is not True:
                return False, ""

            return True, ""

        return False, "unknown"
