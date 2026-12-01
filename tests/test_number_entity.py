"""Unit tests for UC number entity support."""

import unittest

from number_entity import NumberEntity, build_number_command


class NumberEntityTests(unittest.TestCase):
    def setUp(self):
        self.definition = {
            "entity_id": "amp-1_bass",
            "entity_type": "number",
            "name": {"en": "Bass"},
            "options": {
                "min": -10,
                "max": 10,
                "step": 0.5,
                "decimals": 1,
                "unit": "dB",
            },
        }

    def test_definition_metadata_is_loaded(self):
        entity = NumberEntity.from_definition(self.definition)
        self.assertEqual(entity.entity_id, "amp-1_bass")
        self.assertEqual(entity.name, "Bass")
        self.assertEqual(entity.minimum, -10)
        self.assertEqual(entity.maximum, 10)
        self.assertEqual(entity.step, 0.5)
        self.assertEqual(entity.decimals, 1)
        self.assertEqual(entity.unit, "dB")
        self.assertTrue(entity.readable)
        self.assertEqual(entity.features, ("value",))
        self.assertEqual(entity.display_mode, "auto")

    def test_default_options_and_unbounded_limits(self):
        entity = NumberEntity.from_definition(
            {"entity_id": "counter", "name": {"en": "Counter"}, "options": {"max": None}}
        )
        self.assertEqual(entity.minimum, 0)
        self.assertIsNone(entity.maximum)
        self.assertEqual(entity.step, 1)
        self.assertEqual(entity.effective_display_mode, "stepper")

    def test_device_class_supplies_default_unit_and_explicit_unit_overrides(self):
        definition = self.definition | {"device_class": "current", "options": {"min": 0, "max": 32}}
        entity = NumberEntity.from_definition(definition)
        self.assertEqual(entity.unit, "A")
        entity = NumberEntity.from_definition(definition | {"options": {"unit": "mA"}})
        self.assertEqual(entity.unit, "mA")

    def test_device_class_and_features_are_loaded(self):
        definition = self.definition | {
            "device_class": "temperature",
            "features": ["transition"],
        }
        entity = NumberEntity.from_definition(definition)
        self.assertEqual(entity.device_class, "temperature")
        self.assertEqual(entity.features, ("value", "transition"))
        self.assertTrue(entity.supports_transition)

    def test_all_uc_device_classes_have_the_documented_default_units(self):
        expected_units = {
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
        for device_class, unit in expected_units.items():
            with self.subTest(device_class=device_class):
                definition = self.definition | {
                    "device_class": device_class,
                    "options": {"min": -10, "max": 10, "step": 0.5},
                }
                entity = NumberEntity.from_definition(definition)
                self.assertEqual(entity.unit, unit)

    def test_minimum_supported_step_and_precision(self):
        entity = NumberEntity.from_definition(
            self.definition | {"options": {"min": 0, "max": 1, "step": 0.000001}}
        )
        entity.update_attributes({"value": 0.123456})
        self.assertEqual(entity.format_value(), "0.123456")

    def test_remote_user_overrides_are_not_driver_options(self):
        definition = self.definition | {
            "options": {
                "min": 0,
                "max": 100,
                "step": 1,
                "user": {"decimals": 2, "display_mode": "stepper"},
            }
        }
        entity = NumberEntity.from_definition(definition)
        self.assertIsNone(entity.decimals)
        self.assertEqual(entity.display_mode, "auto")

    def test_options_must_be_an_object_and_features_must_be_strings(self):
        with self.assertRaises(ValueError):
            NumberEntity.from_definition(self.definition | {"options": []})
        with self.assertRaises(ValueError):
            NumberEntity.from_definition(self.definition | {"features": [None]})

    def test_attributes_must_be_objects(self):
        with self.assertRaises(ValueError):
            NumberEntity.from_definition(self.definition | {"attributes": []})
        entity = NumberEntity.from_definition(self.definition)
        with self.assertRaises(ValueError):
            entity.update_attributes([])

    def test_display_mode_resolution(self):
        bounded = NumberEntity.from_definition(self.definition)
        self.assertEqual(bounded.effective_display_mode, "slider")
        stepper = NumberEntity.from_definition(self.definition | {"options": {"display_mode": "stepper"}})
        self.assertEqual(stepper.effective_display_mode, "stepper")
        forced_slider = NumberEntity.from_definition(
            self.definition | {"options": {"min": None, "max": 10, "display_mode": "slider"}}
        )
        self.assertEqual(forced_slider.effective_display_mode, "stepper")
        many_positions = NumberEntity.from_definition(
            self.definition | {"options": {"min": 0, "max": 1000, "step": 1}}
        )
        self.assertEqual(many_positions.effective_display_mode, "stepper")

    def test_invalid_definition_is_rejected(self):
        invalid_options = [
            {"min": 5, "max": 4},
            {"step": 0},
            {"step": -1},
            {"step": 0.0000001},
            {"step": float("inf")},
            {"step": float("nan")},
            {"decimals": -1},
            {"decimals": 7},
            {"decimals": 1.5},
            {"decimals": True},
            {"display_mode": "invalid"},
            {"readable": "false"},
            {"min": float("nan")},
            {"max": float("inf")},
        ]
        for options in invalid_options:
            with self.subTest(options=options):
                with self.assertRaises(ValueError):
                    NumberEntity.from_definition(self.definition | {"options": options})

    def test_invalid_device_class_and_feature_are_rejected(self):
        with self.assertRaises(ValueError):
            NumberEntity.from_definition(self.definition | {"device_class": "binary"})
        with self.assertRaises(ValueError):
            NumberEntity.from_definition(self.definition | {"features": ["unknown"]})

    def test_value_and_state_updates(self):
        entity = NumberEntity.from_definition(self.definition)
        entity.update_attributes({"value": 2.5, "state": "ON"})
        self.assertEqual(entity.value, 2.5)
        self.assertEqual(entity.state, "ON")
        entity.update_attributes({"state": "UNAVAILABLE", "value": None})
        self.assertIsNone(entity.value)
        self.assertEqual(entity.state, "UNAVAILABLE")
        self.assertEqual(entity.format_value(), "Unavailable")
        entity.update_attributes({"state": "UNKNOWN"})
        self.assertEqual(entity.state, "UNKNOWN")

    def test_null_value_without_unavailable_state(self):
        entity = NumberEntity.from_definition(self.definition)
        entity.update_attributes({"value": None})
        self.assertEqual(entity.format_value(), "—")

    def test_invalid_state_and_values_are_rejected(self):
        entity = NumberEntity.from_definition(self.definition)
        for state in ("OFF", "unknown", None):
            with self.subTest(state=state):
                with self.assertRaises(ValueError):
                    entity.update_attributes({"state": state})
        for value in (-10.5, 10.5, float("inf"), float("nan"), True, "3"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    entity.update_attributes({"value": value})

    def test_write_only_entity_retains_last_value_on_updates(self):
        definition = self.definition | {"options": {"readable": False}}
        entity = NumberEntity.from_definition(definition)
        entity.value = 4
        entity.update_attributes({"value": 8, "state": "ON"})
        self.assertEqual(entity.value, 4)
        self.assertEqual(entity.state, "ON")

    def test_write_only_entity_can_update_local_value_after_successful_command(self):
        entity = NumberEntity.from_definition(
            self.definition | {"options": {"min": -10, "max": 10, "readable": False}}
        )
        entity.set_local_value(5.5)
        self.assertEqual(entity.value, 5.5)
        with self.assertRaises(ValueError):
            entity.set_local_value(11)

    def test_value_format_uses_inferred_precision(self):
        entity = NumberEntity.from_definition(
            {"entity_id": "counter", "name": {"en": "Counter"}, "options": {"step": 0.25}}
        )
        entity.update_attributes({"value": 1.5})
        self.assertEqual(entity.format_value(), "1.50")

    def test_explicit_decimals_are_used_exactly(self):
        entity = NumberEntity.from_definition(self.definition)
        entity.update_attributes({"value": 2})
        self.assertEqual(entity.format_value(), "2.0")
        integer = NumberEntity.from_definition(self.definition | {"options": {"decimals": 0}})
        integer.update_attributes({"value": 2.8})
        self.assertEqual(integer.format_value(), "3")

    def test_definition_update_changes_static_options_but_preserves_runtime_state(self):
        entity = NumberEntity.from_definition(self.definition)
        entity.update_attributes({"value": 2.5, "state": "ON"})
        updated = self.definition | {
            "device_class": "temperature",
            "features": ["transition"],
            "options": {"min": -20, "max": 20, "step": 0.1, "display_mode": "stepper"},
        }
        entity.update_definition(updated)
        self.assertEqual(entity.minimum, -20)
        self.assertEqual(entity.maximum, 20)
        self.assertEqual(entity.step, 0.1)
        self.assertEqual(entity.unit, "°C")
        self.assertEqual(entity.device_class, "temperature")
        self.assertTrue(entity.supports_transition)
        self.assertEqual(entity.display_mode, "stepper")
        self.assertEqual(entity.value, 2.5)
        self.assertEqual(entity.state, "ON")

    def test_set_value_command(self):
        command = build_number_command("amp-1_bass", "set_value", value=2.5, minimum=-10, maximum=10)
        self.assertEqual(
            command,
            {
                "cmd_id": "set_value",
                "entity_id": "amp-1_bass",
                "entity_type": "number",
                "params": {"value": 2.5},
            },
        )

    def test_set_value_requires_value_and_respects_limits(self):
        with self.assertRaises(ValueError):
            build_number_command("amp-1_bass", "set_value")
        with self.assertRaises(ValueError):
            build_number_command("amp-1_bass", "set_value", value=-10.5, minimum=-10)
        with self.assertRaises(ValueError):
            build_number_command("amp-1_bass", "set_value", value=10.5, maximum=10)

    def test_transition_duration_is_only_sent_when_supported(self):
        command = build_number_command(
            "lamp-intensity", "set_value", value=80, duration=2000, supports_transition=True
        )
        self.assertEqual(command["params"], {"value": 80.0, "duration": 2000})
        with self.assertRaises(ValueError):
            build_number_command("amp-1_bass", "set_value", value=1, duration=1000)
        for duration in (-1, 1.5, True):
            with self.subTest(duration=duration):
                with self.assertRaises(ValueError):
                    build_number_command(
                        "lamp-intensity", "set_value", value=1, duration=duration, supports_transition=True
                    )

    def test_increment_and_decrement_payloads(self):
        self.assertEqual(
            build_number_command("amp-1_bass", "increment"),
            {"cmd_id": "increment", "entity_id": "amp-1_bass", "entity_type": "number"},
        )
        self.assertEqual(
            build_number_command("amp-1_bass", "decrement", step=0.5),
            {
                "cmd_id": "decrement",
                "entity_id": "amp-1_bass",
                "entity_type": "number",
                "params": {"step": 0.5},
            },
        )

    def test_invalid_command_and_step_are_rejected(self):
        with self.assertRaises(ValueError):
            build_number_command("amp-1_bass", "toggle")
        for step in (0, -1, float("inf"), float("nan"), True):
            with self.subTest(step=step):
                with self.assertRaises(ValueError):
                    build_number_command("amp-1_bass", "increment", step=step)

    def test_command_rejects_invalid_duration_and_entity_id(self):
        with self.assertRaises(ValueError):
            build_number_command("", "set_value", value=1)
        with self.assertRaises(ValueError):
            build_number_command("number-1", "increment", duration=100)


if __name__ == "__main__":
    unittest.main()
