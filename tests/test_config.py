import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config as config_module


class ConfigTests(unittest.TestCase):
    def save_and_load(self, config):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        config_path = Path(temporary.name) / "config.json"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        with patch.object(config_module, "CONFIG_FILE", config_path):
            return config_module.med_load_config()

    def base_config(self):
        with open(Path(__file__).resolve().parents[1] / "config.json", encoding="utf-8") as file:
            return json.load(file)

    def test_new_optional_rules_are_accepted(self):
        config = self.base_config()
        config["doctors"][0].update({
            "unavailable_periods": [{"start": "2027-01-11", "end": "2027-01-17"}],
            "shift_kinds_by_period": [{
                "start": "2027-01-04", "end": "2027-01-10",
                "available_shift_kinds": ["day"]
            }],
            "only_work_with": ["barbora"],
            "cannot_work_with": ["cyril"],
            "cannot_work_with_weekdays": {"barbora": [0, 1, 2, 3, 4]},
            "min_shifts_per_week": 1,
            "min_shift_kinds_per_week": {"day": 1},
            "max_consecutive_days": 3,
            "max_consecutive_nights": 1,
        })
        self.assertEqual(self.save_and_load(config)["doctors"][0]["min_shifts_per_week"], 1)

    def test_unknown_pair_reference_is_rejected(self):
        config = self.base_config()
        config["doctors"][0]["cannot_work_with"] = ["not-a-doctor"]
        with self.assertRaises(ValueError):
            self.save_and_load(config)

    def test_reversed_unavailable_period_is_rejected(self):
        config = self.base_config()
        config["doctors"][0]["unavailable_periods"] = [{
            "start": "2027-01-20", "end": "2027-01-10"
        }]
        with self.assertRaises(ValueError):
            self.save_and_load(config)


if __name__ == "__main__":
    unittest.main()
