from app.exceptions import GateStateUnavailableError
from app.models.settings import Settings
from app.models.api.setup import SuplaAvailableItem
from app.services.oauth_service import OAuthService
from app.stores.settings_store import SettingsStore


class SuplaService:
    def __init__(self) -> None:
        self._settings_store = SettingsStore()
        self._oauth_service = OAuthService(store=self._settings_store)


    def get_iodevices(
        self,
        *,
        authorization: Settings | None = None,
    ):
        return self._oauth_service.execute_supla_operation(
            "get_iodevices",
            authorization=authorization,
        )

    def get_channels(
        self,
        *,
        authorization: Settings | None = None,
    ):
        return self._oauth_service.execute_supla_operation(
            "get_channels",
            authorization=authorization,
        )

    def get_channels_with_state(
        self,
        *,
        authorization: Settings | None = None,
    ):
        return self._oauth_service.execute_supla_operation(
            "get_channels",
            "state,connected",
            authorization=authorization,
        )

    def get_scenes(
        self,
        *,
        authorization: Settings | None = None,
    ):
        return self._oauth_service.execute_supla_operation(
            "get_scenes",
            authorization=authorization,
        )

    def get_available_watch_items(
        self,
    ) -> list[SuplaAvailableItem]:
        """
        Return currently available executable SUPLA channels.

        Data is fetched live from SUPLA on every call.
        """

        authorization = self._settings_store.load()
        channels = self.get_channels(
            authorization=authorization
        )
        iodevices = self.get_iodevices(
            authorization=authorization
        )
        scenes = self.get_scenes(
            authorization=authorization
        )

        enabled_iodevice_ids = {
            device.get("id")
            for device in iodevices
            if device.get("enabled") is True
        }

        type_by_function = {
            "CONTROLLINGTHEGATE": "gate",
            "LIGHTSWITCH": "light",
            "POWERSWITCH": "switch",
            "CONTROLLINGTHEROLLERSHUTTER": "roller_shutter",
            "TERRACE_AWNING": "awning",
        }

        items: list[SuplaAvailableItem] = []

        for channel in channels:
            iodevice_id = channel.get("iodeviceId")

            if iodevice_id not in enabled_iodevice_ids:
                continue

            function = channel.get("function")

            if not isinstance(function, dict):
                continue

            function_name = function.get("name")

            item_type = type_by_function.get(
                function_name
            )

            if item_type is None:
                continue

            possible_actions = (
                channel.get("possibleActions")
                or []
            )

            if not possible_actions:
                continue

            channel_id = channel.get("id")

            if not isinstance(channel_id, int):
                continue

            caption = channel.get("caption")

            if not caption:
                caption = (
                    function.get("caption")
                    or f"SUPLA {channel_id}"
                )

            sensor_channel_id = None

            if item_type == "gate":
                config = channel.get("config")

                if isinstance(config, dict):
                    sensor_channel_id = (
                        config.get(
                            "openingSensorChannelId"
                        )
                    )

            items.append(
                SuplaAvailableItem(
                    supla_id=channel_id,
                    type=item_type,
                    name=str(caption),
                    function=str(function_name),
                    sensor_channel_id=(
                        sensor_channel_id
                    ),
                )
            )

        for scene in scenes:
            if scene.get("enabled") is not True:
                continue

            if scene.get("hidden") is True:
                continue

            scene_id = scene.get("id")

            if not isinstance(scene_id, int):
                continue

            possible_actions = (
                scene.get("possibleActions")
                or []
            )

            action_names = {
                action.get("name")
                for action in possible_actions
                if isinstance(action, dict)
            }

            if "EXECUTE" not in action_names:
                continue

            caption = scene.get("caption")

            if not caption:
                caption = f"Scene {scene_id}"

            items.append(
                SuplaAvailableItem(
                    supla_id=scene_id,
                    type="scene",
                    name=str(caption),
                    function="SCENE",
                    sensor_channel_id=None,
                )
            )

        return items

    def execute_gate_action(
        self,
        channel_id: int,
        sensor_channel_id: int,
        *,
        authorization: Settings | None = None,
    ) -> str:
        if authorization is None:
            authorization = self._settings_store.load()
        channels = (
            self._oauth_service.execute_supla_operation(
                "get_channels",
                "state,connected",
                authorization=authorization,
            )
        )

        sensor = next(
            (
                channel
                for channel in channels
                if channel.get("id") == sensor_channel_id
            ),
            None,
        )

        if sensor is None:
            raise GateStateUnavailableError(
                f"Gate sensor channel {sensor_channel_id} not found."
            )

        if sensor.get("connected") is not True:
            raise GateStateUnavailableError(
                "Gate sensor is not connected."
            )

        state = sensor.get("state")

        if not isinstance(state, dict):
            raise GateStateUnavailableError(
                "Gate state is unavailable."
            )

        hi = state.get("hi")

        if hi is True:
            action = "open"
        elif hi is False:
            action = "close"
        else:
            raise GateStateUnavailableError(
                "Gate state is unavailable."
            )

        self._oauth_service.execute_supla_operation(
            "execute_channel_action",
            channel_id,
            action,
            authorization=authorization,
        )

        return action

    def toggle_channel(
        self,
        channel_id: int,
        *,
        authorization: Settings | None = None,
    ) -> None:
        self._oauth_service.execute_supla_operation(
            "execute_channel_action",
            channel_id,
            "toggle",
            authorization=authorization,
        )

    def execute_roller_shutter_action(
        self,
        channel_id: int,
        action: str,
        *,
        authorization: Settings | None = None,
    ) -> None:
        action_map = {
            "open": "reveal",
            "close": "shut",
            "stop": "stop",
        }

        supla_action = action_map.get(action)

        if supla_action is None:
            raise ValueError(
                f"Unsupported roller shutter action: {action}"
            )

        self._oauth_service.execute_supla_operation(
            "execute_channel_action",
            channel_id,
            supla_action,
            authorization=authorization,
        )

    def execute_awning_action(
        self,
        channel_id: int,
        action: str,
        *,
        authorization: Settings | None = None,
    ) -> None:
        action_map = {
            "collapse": "reveal",
            "expand": "shut",
            "stop": "stop",
        }

        supla_action = action_map.get(action)

        if supla_action is None:
            raise ValueError(
                f"Unsupported awning action: {action}"
            )

        self._oauth_service.execute_supla_operation(
            "execute_channel_action",
            channel_id,
            supla_action,
            authorization=authorization,
        )

    def execute_scene(
        self,
        scene_id: int,
        *,
        authorization: Settings | None = None,
    ) -> None:
        self._oauth_service.execute_supla_operation(
            "execute_scene_action",
            scene_id,
            "execute",
            authorization=authorization,
        )
