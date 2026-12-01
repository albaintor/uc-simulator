"""Number entity model and protocol helpers for the UC simulator."""

from dataclasses import dataclass
import math
from typing import Any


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

    @classmethod
    def from_definition(cls, entity: dict[str, Any]) -> "NumberEntity":
        """Create a number entity from its available-entities definition."""
        options = entity.get("options") or {}
        step = float(options.get("step", 1))
        if not math.isfinite(step) or step <= 0:
            raise ValueError("Number entity step must be a finite value greater than zero")

        minimum = options.get("min", 0)
        maximum = options.get("max", 100)
        return cls(
            entity_id=entity["entity_id"],
            name=_localized_name(entity.get("name", {})) or entity["entity_id"],
            minimum=None if minimum is None else float(minimum),
            maximum=None if maximum is None else float(maximum),
            step=step,
            decimals=options.get("decimals"),
            unit=options.get("unit", ""),
            readable=options.get("readable", True),
        )

    def update_attributes(self, attributes: dict[str, Any]) -> None:
        """Apply a number entity_change payload to the current state."""
        if "value" in attributes:
            value = attributes["value"]
            if value is not None:
                value = float(value)
                if not math.isfinite(value):
                    raise ValueError("Number entity value must be finite")
            self.value = value
        if "state" in attributes:
            self.state = attributes["state"]

    def format_value(self) -> str:
        """Format the current value using the configured or inferred precision."""
        if self.value is None:
            return "Unavailable" if self.state == "UNAVAILABLE" else "—"
        decimals = self.decimals
        if decimals is None:
            decimals = max(
                (_decimal_places(value) for value in (self.step, self.minimum, self.maximum) if value is not None),
                default=0,
            )
        return f"{self.value:.{decimals}f}"


def _localized_name(name: dict[str, str]) -> str | None:
    """Return an English name when available, otherwise the first translation."""
    if not name:
        return None
    if "en" in name:
        return name["en"]
    for language, value in name.items():
        if language.startswith("en_"):
            return value
    return next(iter(name.values()), None)


def _decimal_places(value: float) -> int:
    """Return the number of decimal places represented by a numeric option."""
    text = f"{value:.12f}".rstrip("0").rstrip(".")
    return len(text.partition(".")[2])


def build_number_command(
    entity_id: str,
    cmd_id: str,
    *,
    value: float | int | None = None,
    step: float | int | None = None,
    minimum: float | None = None,
    maximum: float | None = None,
) -> dict[str, Any]:
    """Build and validate an entity_command payload for a number entity."""
    if cmd_id not in {"set_value", "increment", "decrement"}:
        raise ValueError(f"Unsupported number command: {cmd_id}")

    command: dict[str, Any] = {
        "cmd_id": cmd_id,
        "entity_id": entity_id,
        "entity_type": "number",
    }
    params: dict[str, float] = {}
    if cmd_id == "set_value":
        if value is None:
            raise ValueError("set_value requires a value")
        numeric_value = float(value)
        if not math.isfinite(numeric_value):
            raise ValueError("Number entity value must be finite")
        if minimum is not None and numeric_value < minimum:
            raise ValueError(f"Value {numeric_value} is below minimum {minimum}")
        if maximum is not None and numeric_value > maximum:
            raise ValueError(f"Value {numeric_value} is above maximum {maximum}")
        params["value"] = numeric_value
    elif step is not None:
        numeric_step = float(step)
        if not math.isfinite(numeric_step) or numeric_step <= 0:
            raise ValueError("Command step must be a finite value greater than zero")
        params["step"] = numeric_step

    if params:
        command["params"] = params
    return command
