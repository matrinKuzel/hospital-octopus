"""Integrační test skutečných procesů, fronty, monitoru a režimu LIMIT."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import coordinator


def make_test_config():
    """Malá nemocnice, u které lze rychle najít přesně dva rozpisy."""
    return {
        "hospital": "Multiprocessing test",
        "start_date": "2027-01-04",
        "days": 2,
        "processes": 2,
        "PEN_GUINE_MODE": "LIMIT",
        "limit": 2,
        "timeout_seconds": 10,
        "shifts": [
            {"id": "day", "name": "Day", "kind": "day", "required": 1,
             "start": "07:00", "end": "19:00", "min_skills": {}},
            {"id": "night", "name": "Night", "kind": "night", "required": 1,
             "start": "19:00", "end": "07:00", "min_skills": {}},
        ],
        "doctors": [
            {"id": "adam", "name": "Adam", "skills": []},
            {"id": "barbora", "name": "Barbora", "skills": []},
        ],
        "rules": {
            "max_one_shift_per_day": True,
            "rest_after_night": True,
        },
    }


class MultiprocessingIntegrationTests(unittest.TestCase):
    def test_two_spawned_workers_find_limit_and_write_logs(self):
        with tempfile.TemporaryDirectory() as temporary_folder:
            temporary_path = Path(temporary_folder)
            (temporary_path / "results").mkdir()
            (temporary_path / "logs").mkdir()
            state = coordinator.med_create_state()
            config = make_test_config()

            with patch.object(coordinator, "PROJECT_FOLDER", temporary_path), \
                    patch.object(coordinator, "med_load_config", return_value=config):
                coordinator.med_start_calculation(state)
                processes = list(state["processes"])
                self.assertEqual(len(processes), 2)
                self.assertEqual(len({process.pid for process in processes}), 2)
                self.assertTrue(all(process.name.startswith("_stethoscope_worker")
                                    for process in processes))

                for process in processes:
                    process.join(timeout=10)

                if any(process.is_alive() for process in processes):
                    coordinator.med_stop_calculation(state)
                    self.fail("Worker processes did not finish in time.")

                with state["nocturnalCounter"].get_lock():
                    self.assertEqual(state["nocturnalCounter"].value, 2)

                result_path = Path(state["result_path"])
                log_path = Path(state["log_path"])
                coordinator.dem_show_status(state)

                self.assertTrue(result_path.exists())
                self.assertTrue(log_path.exists())
                with result_path.open(encoding="utf-8") as file:
                    results = [json.loads(line) for line in file if line.strip()]

                self.assertEqual(len(results), 2)
                self.assertEqual(len({json.dumps(item["schedule"], sort_keys=True)
                                      for item in results}), 2)
                self.assertEqual(set(state["worker_status"]), {1, 2})
                log_text = log_path.read_text(encoding="utf-8")
                self.assertIn("Pracovník 1", log_text)
                self.assertIn("Pracovník 2", log_text)

            if state["processes"]:
                coordinator.med_stop_calculation(state)


if __name__ == "__main__":
    unittest.main()
