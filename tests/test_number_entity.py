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

    def test_default_options_and_unbounded_limits(self):
        entity = NumberEntity.from_definition(
            {"entity_id": "counter", "name": {"en": "Counter"}, "options": {"max": None}}
        )
        self.assertEqual(entity.minimum, 0)
        self.assertIsNone(entity.maximum)
        self.assertEqual(entity.step, 1)

    def test_invalid_step_is_rejected(self):
        for step in (0, -1, float("inf"), float("nan")):
            with self.subTest(step=step):
                definition = self.definition | {"options": {"step": step}}
                with self.assertRaises(ValueError):
                    NumberEntity.from_definition(definition)

    def test_value_and_state_updates(self):
        entity = NumberEntity.from_definition(self.definition)
        entity.update_attributes({"value": 2.5, "state": "ON"})
        self.assertEqual(entity.value, 2.5)
        self.assertEqual(entity.state, "ON")
        entity.update_attributes({"state": "UNAVAILABLE", "value": None})
        self.assertIsNone(entity.value)
        self.assertEqual(entity.state, "UNAVAILABLE")
        self.assertEqual(entity.format_value(), "Unavailable")

    def test_null_value_without_unavailable_state(self):
        entity = NumberEntity.from_definition(self.definition)
        entity.update_attributes({"value": None})
        self.assertEqual(entity.format_value(), "—")

    def test_value_format_uses_inferred_precision(self):
        entity = NumberEntity.from_definition(
            {"entity_id": "counter", "name": {"en": "Counter"}, "options": {"step": 0.25}}
        )
        entity.update_attributes({"value": 1.5})
        self.assertEqual(entity.format_value(), "1.50")

    def test_set_value_command(self):
        command = build_number_command(
            "amp-1_bass", "set_value", value=2.5, minimum=-10, maximum=10
        )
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
        for step in (0, -1, float("inf"), float("nan")):
            with self.subTest(step=step):
                with self.assertRaises(ValueError):
                    build_number_command("amp-1_bass", "increment", step=step)


if __name__ == "__main__":
    unittest.main()
