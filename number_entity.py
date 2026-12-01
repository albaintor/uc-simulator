"""Number entity model and protocol helpers for the UC simulator."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import math
from typing import Any


MINIMUM_STEP = 0.000001
MAX_DECIMALS = 6

DEVICE_CLASS_UNITS = {
    "audio_level": "dB",
    "battery": "%",
    "current": "A",
    "duration": "s",
    "energy": "kWh",
    "humidity": "%",
    "illuminance": "lx",
    "power": "W",
    "temperature": "°C",
    "voltage": "V",
}
VALID_STATES = {"ON", "UNAVAILABLE", "UNKNOWN"}
VALID_FEATURES = {"value", "transition"}
VALID_DISPLAY_MODES = {"auto", "slider", "stepper"}


@dataclass
class NumberEntity:
    """Runtime state and static options for a UC number entity."""

    entity_id: str
    name: str
    minimum: float | None = 0
    maximum: float | None = 100
    step: float = 1
    decimals: int | None = None
    unit: str = ""
    readable: bool = True
    value: float | None = None
    state: str = "ON"
    device_class: str | None = None
    features: tuple[str, ...] = ("value",)
    display_mode: str = "auto"
    icon: str | None = None
    description: str | None = None
    area: str | None = None

    @classmethod
    def from_definition(cls, entity: dict[str, Any]) -> "NumberEntity":
        """Create and validate a number entity from its available-entities definition."""
        if entity.get("entity_type", "number") != "number":
            raise ValueError("Entity definition must have entity_type 'number'")
        entity_id = entity.get("entity_id")
        if not isinstance(entity_id, str) or not entity_id:
            raise ValueError("Number entity requires a non-empty entity_id")

        options = entity.get("options", {})
        if options is None:
            options = {}
        if not isinstance(options, dict):
            raise ValueError("Number entity options must be an object")

        device_class = entity.get("device_class")
        if device_class is not None and (
            not isinstance(device_class, str) or device_class not in DEVICE_CLASS_UNITS
        ):
            raise ValueError(f"Unsupported number device class: {device_class}")

        minimum = _optional_number(options.get("min", 0), "min")
        maximum = _optional_number(options.get("max", 100), "max")
        if minimum is not None and maximum is not None and minimum > maximum:
            raise ValueError("Number entity min must not be greater than max")

        step = _finite_number(options.get("step", 1), "step")
        if step < MINIMUM_STEP:
            raise ValueError(f"Number entity step must be at least {MINIMUM_STEP:g}")

        decimals = options.get("decimals")
        if decimals is not None:
            if isinstance(decimals, bool) or not isinstance(decimals, int) or not 0 <= decimals <= MAX_DECIMALS:
                raise ValueError(f"Number entity decimals must be an integer from 0 to {MAX_DECIMALS}")

        display_mode = options.get("display_mode", "auto")
        if not isinstance(display_mode, str) or display_mode not in VALID_DISPLAY_MODES:
            raise ValueError(f"Unsupported number display_mode: {display_mode}")

        readable = options.get("readable", True)
        if not isinstance(readable, bool):
            raise ValueError("Number entity readable option must be a boolean")

        features = entity.get("features", [])
        if features is None:
            features = []
        if not isinstance(features, list):
            raise ValueError("Number entity features must be a list")
        if any(not isinstance(feature, str) for feature in features):
            raise ValueError("Number entity features must contain strings")
        unknown_features = set(features) - VALID_FEATURES
        if unknown_features:
            raise ValueError(f"Unsupported number entity features: {', '.join(sorted(unknown_features))}")
        normalized_features = tuple(dict.fromkeys(["value", *features]))

        name = _localized_name(entity.get("name")) or entity_id
        unit = options.get("unit")
        if unit is None:
            unit = DEVICE_CLASS_UNITS.get(device_class, "")
        if not isinstance(unit, str):
            raise ValueError("Number entity unit option must be text")

        result = cls(
            entity_id=entity_id,
            name=name,
            minimum=minimum,
            maximum=maximum,
            step=step,
            decimals=decimals,
            unit=unit,
            readable=readable,
            device_class=device_class,
            features=normalized_features,
            display_mode=display_mode,
            icon=entity.get("icon"),
            description=(
                _localized_name(entity.get("description"))
                if isinstance(entity.get("description"), dict)
                else entity.get("description")
            ),
            area=entity.get("area"),
        )
        attributes = entity.get("attributes")
        if attributes is not None:
            if not isinstance(attributes, dict):
                raise ValueError("Number entity attributes must be an object")
            result.update_attributes(attributes)
        return result

    @property
    def supports_transition(self) -> bool:
        """Whether the entity advertises the optional transition feature."""
        return "transition" in self.features

    @property
    def effective_display_mode(self) -> str:
        """Resolve the display_mode hint to the Remote's default slider/stepper choice."""
        if self.display_mode != "auto":
            if self.display_mode == "slider" and (self.minimum is None or self.maximum is None):
                return "stepper"
            return self.display_mode
        if self.minimum is None or self.maximum is None:
            return "stepper"
        positions = (self.maximum - self.minimum) / self.step
        return "slider" if positions <= 256 else "stepper"

    def update_definition(self, entity: dict[str, Any]) -> None:
        """Apply a complete entity_available definition while preserving runtime state."""
        if entity.get("entity_id") != self.entity_id or entity.get("entity_type", "number") != "number":
            raise ValueError("Updated number definition must retain its entity_id and entity_type")
        updated = self.from_definition(entity)
        current_value, current_state = self.value, self.state
        self.minimum = updated.minimum
        self.maximum = updated.maximum
        self.step = updated.step
        self.decimals = updated.decimals
        self.unit = updated.unit
        self.readable = updated.readable
        self.device_class = updated.device_class
        self.features = updated.features
        self.display_mode = updated.display_mode
        self.name = updated.name
        self.icon = updated.icon
        self.description = updated.description
        self.area = updated.area
        self.value, self.state = current_value, current_state
        attributes = entity.get("attributes")
        if attributes is not None:
            if not isinstance(attributes, dict):
                raise ValueError("Number entity attributes must be an object")
            self.update_attributes(attributes)

    def update_attributes(self, attributes: dict[str, Any]) -> None:
        """Apply number entity_change attributes, validating the UC state and value."""
        if not isinstance(attributes, dict):
            raise ValueError("Number entity attributes must be an object")
        state = attributes.get("state", self.state)
        if not isinstance(state, str) or state not in VALID_STATES:
            if "state" in attributes:
                raise ValueError(f"Unsupported number entity state: {state}")
        value = self.value
        if "value" in attributes and self.readable:
            raw_value = attributes["value"]
            if raw_value is None:
                value = None
            else:
                value = self._validated_value(raw_value)
        self.state = state
        self.value = value

    def set_local_value(self, value: float | int) -> None:
        """Update the displayed value after a successful command on a write-only entity."""
        self.value = self._validated_value(value)

    def _validated_value(self, value: Any) -> float:
        """Validate a value against the entity's finite numeric range."""
        numeric_value = _finite_number(value, "value")
        if self.minimum is not None and numeric_value < self.minimum:
            raise ValueError(f"Number entity value {numeric_value} is below minimum {self.minimum}")
        if self.maximum is not None and numeric_value > self.maximum:
            raise ValueError(f"Number entity value {numeric_value} is above maximum {self.maximum}")
        return numeric_value

    def format_value(self) -> str:
        """Format the current value using configured or inferred precision."""
        if self.value is None:
            return "Unavailable" if self.state == "UNAVAILABLE" else "—"
        decimals = self.decimals
        if decimals is None:
            decimals = max(
                (_decimal_places(value) for value in (self.step, self.minimum, self.maximum) if value is not None),
                default=0,
            )
        return f"{self.value:.{decimals}f}"


def _localized_name(name: Any) -> str | None:
    """Return an English name when available, otherwise the first translation."""
    if isinstance(name, str):
        return name or None
    if not isinstance(name, dict) or not name:
        return None
    if name.get("en"):
        return name["en"]
    for language, value in name.items():
        if language.startswith("en_") and value:
            return value
    return next((value for value in name.values() if value), None)


def _finite_number(value: Any, field: str) -> float:
    """Convert a numeric value to a finite float, rejecting booleans and strings."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Number entity {field} must be numeric")
    try:
        numeric = float(value)
    except (OverflowError, ValueError) as ex:
        raise ValueError(f"Number entity {field} must be finite") from ex
    if not math.isfinite(numeric):
        raise ValueError(f"Number entity {field} must be finite")
    return numeric


def _optional_number(value: Any, field: str) -> float | None:
    """Validate an optional numeric bound."""
    return None if value is None else _finite_number(value, field)


def _decimal_places(value: float) -> int:
    """Return the decimal precision represented by a numeric option."""
    try:
        exponent = Decimal(str(value)).normalize().as_tuple().exponent
        return min(MAX_DECIMALS, max(0, -exponent))
    except (InvalidOperation, ValueError):
        return 0


def build_number_command(
    entity_id: str,
    cmd_id: str,
    *,
    value: float | int | None = None,
    step: float | int | None = None,
    duration: int | None = None,
    minimum: float | None = None,
    maximum: float | None = None,
    supports_transition: bool = False,
) -> dict[str, Any]:
    """Build and validate an entity_command payload for a UC number entity."""
    if not isinstance(entity_id, str) or not entity_id:
        raise ValueError("Number command requires a non-empty entity_id")
    if not isinstance(cmd_id, str) or cmd_id not in {"set_value", "increment", "decrement"}:
        raise ValueError(f"Unsupported number command: {cmd_id}")

    command: dict[str, Any] = {
        "cmd_id": cmd_id,
        "entity_id": entity_id,
        "entity_type": "number",
    }
    params: dict[str, float | int] = {}
    if cmd_id == "set_value":
        if value is None:
            raise ValueError("set_value requires a value")
        numeric_value = _finite_number(value, "command value")
        if minimum is not None and numeric_value < minimum:
            raise ValueError(f"Value {numeric_value} is below minimum {minimum}")
        if maximum is not None and numeric_value > maximum:
            raise ValueError(f"Value {numeric_value} is above maximum {maximum}")
        params["value"] = numeric_value
        if duration is not None:
            if not supports_transition:
                raise ValueError("duration requires the number entity transition feature")
            if isinstance(duration, bool) or not isinstance(duration, int) or duration < 0:
                raise ValueError("Transition duration must be a non-negative integer in milliseconds")
            params["duration"] = duration
    else:
        if duration is not None:
            raise ValueError("duration is only valid for set_value")
        if step is not None:
            numeric_step = _finite_number(step, "command step")
            if numeric_step <= 0:
                raise ValueError("Command step must be greater than zero")
            params["step"] = numeric_step

    if params:
        command["params"] = params
    return command
