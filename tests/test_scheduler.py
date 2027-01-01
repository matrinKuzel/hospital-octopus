import sys
import time
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scheduler import (
    med_create_slots,
    med_doctor_can_work,
    med_is_complete_valid,
    med_is_valid_partial,
    med_get_combinations,
    med_search_schedules,
)
from scheduler import med_create_first_jobs


def make_small_config():
    return {
        "hospital": "Test",
        "start_date": "2027-01-04",
        "days": 2,
        "PEN_GUINE_MODE": "BEZ OMEZENI",
        "timeout_seconds": 10,
        "shifts": [
            {"id": "day", "name": "Day", "kind": "day", "required": 1, "min_skills": {}},
            {"id": "night", "name": "Night", "kind": "night", "required": 1, "min_skills": {}},
        ],
        "doctors": [
            {"id": "adam", "name": "Adam", "skills": [], "available_shift_kinds": ["day", "night"]},
            {"id": "barbora", "name": "Barbora", "skills": [], "available_shift_kinds": ["day", "night"]},
        ],
        "rules": {"max_one_shift_per_day": True, "rest_after_night": True},
    }


class SchedulerTests(unittest.TestCase):
    def test_create_slots(self):
        config = make_small_config()
        slots = med_create_slots(config)
        self.assertEqual(len(slots), 4)
        self.assertEqual(slots[0]["date"], "2027-01-04")
        self.assertEqual(slots[2]["date"], "2027-01-05")

    def test_two_doctors_and_two_days_have_two_valid_schedules(self):
        config = make_small_config()
        slots = med_create_slots(config)
        first_jobs = med_create_first_jobs(config, slots)
        pause_event = threading.Event()
        stop_event = threading.Event()
        found = []
        started_at = time.monotonic()

        for first_groups in first_jobs:
            schedule = [None] * len(slots)
            for slot_number, doctor_group in enumerate(first_groups):
                schedule[slot_number] = doctor_group
            found.extend(med_search_schedules(
                config, slots, schedule, len(first_groups),
                pause_event, stop_event, started_at
            ))

        self.assertEqual(len(found), 2)
        for schedule in found:
            self.assertTrue(med_is_complete_valid(config, slots, schedule))

    def test_one_doctor_cannot_work_both_daily_shifts(self):
        config = make_small_config()
        config["doctors"] = [config["doctors"][0]]
        slots = med_create_slots(config)
        first_jobs = med_create_first_jobs(config, slots)
        pause_event = threading.Event()
        stop_event = threading.Event()
        all_found = []

        for first_groups in first_jobs:
            schedule = [None] * len(slots)
            for slot_number, doctor_group in enumerate(first_groups):
                schedule[slot_number] = doctor_group
            all_found.extend(med_search_schedules(
                config, slots, schedule, len(first_groups),
                pause_event, stop_event, time.monotonic()
            ))

        self.assertEqual(all_found, [])

    def test_shift_requires_a_qualification(self):
        config = make_small_config()
        config["shifts"][0]["min_skills"] = {"surgery": 1}
        slots = med_create_slots(config)
        self.assertEqual(med_create_first_jobs(config, slots), [])


    def test_zero_staffing_on_a_weekday_creates_an_empty_group(self):
        config = make_small_config()
        config["shifts"][0]["required_by_weekday"] = {"0": 0}
        slots = med_create_slots(config)
        groups = list(med_get_combinations(config, slots[0]))
        self.assertEqual(groups, [()])

    def test_first_jobs_are_unique(self):
        config = make_small_config()
        slots = med_create_slots(config)
        first_jobs = med_create_first_jobs(config, slots)
        unique_jobs = [tuple(tuple(group) for group in job) for job in first_jobs]
        self.assertEqual(len(unique_jobs), len(set(unique_jobs)))

    def test_doctor_unavailability_is_respected(self):
        config = make_small_config()
        config["doctors"][0]["unavailable_dates"] = ["2027-01-04"]
        slots = med_create_slots(config)
        self.assertFalse(med_doctor_can_work(config["doctors"][0], slots[0]))
        self.assertTrue(med_doctor_can_work(config["doctors"][1], slots[0]))
        # Barbora alone cannot cover both daily and night shift that day.
        self.assertEqual(med_create_first_jobs(config, slots), [])

    def test_staff_count_can_change_on_weekends(self):
        config = make_small_config()
        config["days"] = 7
        config["shifts"][0]["required_by_weekday"] = {"0": 2, "5": 1, "6": 1}
        slots = med_create_slots(config)
        self.assertEqual(slots[0]["required"], 2)   # Monday
        self.assertEqual(slots[10]["required"], 1)  # Saturday

    def test_date_can_be_exception_to_unavailable_weekday(self):
        config = make_small_config()
        doctor = config["doctors"][0]
        doctor["unavailable_weekdays"] = [0]
        doctor["available_dates"] = ["2027-01-04"]
        slots = med_create_slots(config)
        self.assertTrue(med_doctor_can_work(doctor, slots[0]))

    def test_vo1_example_has_four_schedules(self):
        config = make_small_config()
        config["rules"]["rest_after_night"] = False
        slots = med_create_slots(config)
        first_jobs = med_create_first_jobs(config, slots)
        found = []

        for first_groups in first_jobs:
            schedule = [None] * len(slots)
            for slot_number, doctor_group in enumerate(first_groups):
                schedule[slot_number] = doctor_group
            found.extend(med_search_schedules(
                config, slots, schedule, len(first_groups),
                threading.Event(), threading.Event(), time.monotonic()
            ))

        self.assertEqual(len(found), 4)

    def test_vt2_example_has_at_least_one_solution(self):
        config = {
            "hospital": "VT2",
            "start_date": "2027-01-04",
            "days": 7,
            "PEN_GUINE_MODE": "LIMIT",
            "limit": 1,
            "timeout_seconds": 10,
            "shifts": [
                {"id": "day", "name": "Day", "kind": "day", "required": 1, "min_skills": {}},
                {"id": "night", "name": "Night", "kind": "night", "required": 1, "min_skills": {}},
            ],
            "doctors": [
                {"id": "adam", "name": "Adam", "unavailable_weekdays": [0, 2]},
                {"id": "barbora", "name": "Barbora", "unavailable_weekdays": [5, 6]},
                {"id": "cyril", "name": "Cyril", "available_shift_kinds": ["night"]},
                {"id": "david", "name": "David", "min_shifts_per_week": 2},
                {"id": "eva", "name": "Eva", "max_shifts_per_week": 3},
            ],
            "rules": {"max_one_shift_per_day": True, "rest_after_night": True},
        }
        slots = med_create_slots(config)
        found_one = False

        for first_groups in med_create_first_jobs(config, slots):
            schedule = [None] * len(slots)
            for slot_number, doctor_group in enumerate(first_groups):
                schedule[slot_number] = doctor_group
            results = med_search_schedules(
                config, slots, schedule, len(first_groups),
                threading.Event(), threading.Event(), time.monotonic()
            )
            try:
                next(results)
                found_one = True
                break
            except StopIteration:
                continue

        self.assertTrue(found_one)

    def test_search_can_pause_and_resume(self):
        config = make_small_config()
        slots = med_create_slots(config)
        pause_event = threading.Event()
        pause_event.set()
        stop_event = threading.Event()
        found = []

        def run_search():
            found.extend(med_search_schedules(
                config, slots, [None] * len(slots), 0,
                pause_event, stop_event, time.monotonic()
            ))

        thread = threading.Thread(target=run_search)
        thread.start()
        time.sleep(0.05)
        self.assertTrue(thread.is_alive())
        pause_event.clear()
        thread.join(timeout=2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(len(found), 2)

    def test_timeout_stops_search(self):
        config = make_small_config()
        config["PEN_GUINE_MODE"] = "TIMEOUT"
        config["timeout_seconds"] = 0.1
        slots = med_create_slots(config)
        stop_event = threading.Event()
        found = list(med_search_schedules(
            config, slots, [None] * len(slots), 0,
            threading.Event(), stop_event, time.monotonic() - 1
        ))
        self.assertEqual(found, [])
        self.assertTrue(stop_event.is_set())


    def test_doctors_with_forbidden_pair_cannot_share_shift(self):
        config = make_small_config()
        config["doctors"][0]["cannot_work_with"] = ["barbora"]
        config["shifts"][0]["required"] = 2
        slots = med_create_slots(config)
        schedule = [("adam", "barbora")] + [None] * (len(slots) - 1)
        self.assertFalse(med_is_valid_partial(config, slots, schedule))

    def test_doctor_only_works_with_allowed_partners(self):
        config = make_small_config()
        config["doctors"][0]["only_work_with"] = ["barbora"]
        config["doctors"].append({"id": "cyril", "name": "Cyril", "skills": []})
        config["shifts"][0]["required"] = 2
        slots = med_create_slots(config)
        schedule = [("adam", "cyril")] + [None] * (len(slots) - 1)
        self.assertFalse(med_is_valid_partial(config, slots, schedule))

    def test_pair_restriction_can_depend_on_weekday(self):
        config = make_small_config()
        config["doctors"][0]["cannot_work_with_weekdays"] = {"barbora": [0, 1, 2, 3, 4]}
        config["shifts"][0]["required"] = 2
        slots = med_create_slots(config)
        weekday_schedule = [("adam", "barbora")] + [None] * (len(slots) - 1)
        self.assertFalse(med_is_valid_partial(config, slots, weekday_schedule))

        config["start_date"] = "2027-01-09"  # Saturday
        weekend_slots = med_create_slots(config)
        weekend_schedule = [("adam", "barbora")] + [None] * (len(weekend_slots) - 1)
        self.assertTrue(med_is_valid_partial(config, weekend_slots, weekend_schedule))

    def test_unavailable_date_period_is_respected(self):
        config = make_small_config()
        doctor = config["doctors"][0]
        doctor["unavailable_periods"] = [{"start": "2027-01-04", "end": "2027-01-10"}]
        config["days"] = 8
        slots = med_create_slots(config)
        self.assertFalse(med_doctor_can_work(doctor, slots[0]))
        self.assertTrue(med_doctor_can_work(doctor, slots[14]))  # 11 January

    def test_shift_kind_can_change_during_date_period(self):
        config = make_small_config()
        doctor = config["doctors"][0]
        doctor["shift_kinds_by_period"] = [{
            "start": "2027-01-04", "end": "2027-01-10",
            "available_shift_kinds": ["day"]
        }]
        slots = med_create_slots(config)
        self.assertTrue(med_doctor_can_work(doctor, slots[0]))
        self.assertFalse(med_doctor_can_work(doctor, slots[1]))

    def test_weekly_minimum_is_checked_on_complete_schedule(self):
        config = make_small_config()
        config["doctors"][0]["min_shifts_per_week"] = 2
        slots = med_create_slots(config)
        schedule = [("adam",), ("barbora",), ("adam",), ("barbora",)]
        self.assertTrue(med_is_complete_valid(config, slots, schedule))

        config["doctors"][0]["min_shift_kinds_per_week"] = {"night": 1}
        self.assertFalse(med_is_complete_valid(config, slots, schedule))

    def test_maximum_consecutive_working_days_is_enforced(self):
        config = make_small_config()
        config["doctors"][0]["max_consecutive_days"] = 1
        slots = med_create_slots(config)
        schedule = [("adam",), None, ("adam",), None]
        self.assertFalse(med_is_valid_partial(config, slots, schedule))

    def test_maximum_consecutive_nights_is_enforced(self):
        config = make_small_config()
        config["doctors"][0]["max_consecutive_nights"] = 1
        slots = med_create_slots(config)
        schedule = [None, ("adam",), None, ("adam",)]
        self.assertFalse(med_is_valid_partial(config, slots, schedule))

    def test_work_is_split_deeper_when_first_shift_has_one_option(self):
        config = make_small_config()
        config["days"] = 1
        config["doctors"] = [
            {"id": "adam", "name": "Adam", "available_shift_kinds": ["day"]},
            {"id": "barbora", "name": "Barbora", "available_shift_kinds": ["night"]},
            {"id": "cyril", "name": "Cyril", "available_shift_kinds": ["night"]},
        ]
        slots = med_create_slots(config)
        jobs = med_create_first_jobs(config, slots, target_jobs=2)
        self.assertEqual(len(jobs), 2)
        self.assertTrue(all(len(job) == 2 for job in jobs))
        self.assertEqual({job[1][0] for job in jobs}, {"barbora", "cyril"})


    def test_maximum_shifts_per_week_is_enforced(self):
        config = make_small_config()
        config["days"] = 4
        config["doctors"][0]["max_shifts_per_week"] = 2
        slots = med_create_slots(config)
        schedule = [("adam",), ("barbora",), ("adam",), ("barbora",),
                    ("adam",), ("barbora",), ("adam",), ("barbora",)]
        self.assertFalse(med_is_valid_partial(config, slots, schedule))


    def test_r5x_staff_shortage_is_detected_before_search(self):
        config = make_small_config()
        config["shifts"][0]["required"] = 2
        config["shifts"][1]["required"] = 2
        config["days"] = 5
        for doctor in config["doctors"]:
            doctor["unavailable_dates"] = ["2027-01-08"]
        config["doctors"].extend([
            {"id": "cyril", "name": "Cyril", "skills": [], "unavailable_dates": []},
            {"id": "david", "name": "David", "skills": [], "unavailable_dates": []},
            {"id": "eva", "name": "Eva", "skills": [], "unavailable_dates": []},
            {"id": "filip", "name": "Filip", "skills": [], "unavailable_dates": []},
        ])
        # Four doctors are absent on Friday; only two remain for four places.
        for doctor in config["doctors"][:4]:
            doctor["unavailable_dates"] = ["2027-01-08"]
        slots = med_create_slots(config)
        self.assertEqual(med_create_first_jobs(config, slots, target_jobs=2), [])


    def test_timeout_is_checked_while_generating_combinations(self):
        config = make_small_config()
        slots = med_create_slots(config)
        deadline = time.monotonic() - 1
        self.assertEqual(list(med_get_combinations(config, slots[0], deadline)), [])
        with self.assertRaises(TimeoutError):
            med_create_first_jobs(config, slots, target_jobs=2, deadline=deadline)

    def test_vu3_example_can_find_ten_valid_schedules(self):
        config = {
            "hospital": "VU3", "start_date": "2027-01-04", "days": 7,
            "PEN_GUINE_MODE": "LIMIT", "limit": 10, "timeout_seconds": 10,
            "shifts": [
                {"id": "day", "name": "Day", "kind": "day", "required": 2,
                 "min_skills": {"surgery": 1}},
                {"id": "night", "name": "Night", "kind": "night", "required": 2,
                 "min_skills": {"surgery": 1}},
            ],
            "doctors": [
                {"id": "adam", "name": "Adam", "skills": ["surgery"]},
                {"id": "barbora", "name": "Barbora", "skills": ["surgery"],
                 "cannot_work_with": ["cyril"]},
                {"id": "cyril", "name": "Cyril", "skills": ["surgery"]},
                {"id": "david", "name": "David", "skills": [],
                 "only_work_with": ["adam", "gabriela"]},
                {"id": "eva", "name": "Eva", "skills": [],
                 "unavailable_weekdays": [1, 3]},
                {"id": "filip", "name": "Filip", "skills": [],
                 "available_weekdays": [0, 1, 2, 3, 4]},
                {"id": "gabriela", "name": "Gabriela", "skills": ["surgery", "intensive"],
                 "max_consecutive_nights": 1},
                {"id": "hana", "name": "Hana", "skills": ["anesthesia"],
                 "available_shift_kinds": ["day"]},
            ],
            "rules": {"max_one_shift_per_day": True},
        }
        slots = med_create_slots(config)
        found = []
        for prefix in med_create_first_jobs(config, slots, target_jobs=4):
            schedule = [None] * len(slots)
            for index, group in enumerate(prefix):
                schedule[index] = group
            for result in med_search_schedules(
                    config, slots, schedule, len(prefix),
                    threading.Event(), threading.Event(), time.monotonic()):
                found.append(result)
                if len(found) == 10:
                    break
            if len(found) == 10:
                break

        self.assertEqual(len(found), 10)
        self.assertTrue(all(med_is_complete_valid(config, slots, result) for result in found))

    def test_o4v_example_can_find_a_valid_four_week_schedule(self):
        names = ["Adam", "Barbora", "Cyril", "David", "Eva", "Filip",
                 "Gabriela", "Hana", "Ivan", "Jana"]
        ids = ["adam", "barbora", "cyril", "david", "eva", "filip",
               "gabriela", "hana", "ivan", "jana"]
        doctors = [
            {"id": doctor_id, "name": name, "skills": [],
             "available_shift_kinds": ["day", "night"]}
            for doctor_id, name in zip(ids, names)
        ]
        doctors[0]["unavailable_periods"] = [{"start": "2027-01-11", "end": "2027-01-17"}]
        doctors[1]["unavailable_weekdays"] = [0]
        doctors[1]["available_dates"] = ["2027-01-25"]
        doctors[2]["shift_kinds_by_period"] = [{
            "start": "2027-01-04", "end": "2027-01-17",
            "available_shift_kinds": ["day"]
        }]
        doctors[3]["max_shifts"] = 8
        doctors[4]["cannot_work_with_weekdays"] = {"filip": [0, 1, 2, 3, 4]}
        doctors[5]["cannot_work_with_weekdays"] = {"eva": [0, 1, 2, 3, 4]}
        doctors[6]["max_consecutive_days"] = 3
        doctors[7]["min_shift_kinds_per_week"] = {"day": 1}
        doctors[8]["preferred_shift_kinds"] = ["night"]
        doctors[9]["preferred_shift_kinds"] = ["day"]
        config = {
            "hospital": "O4V", "start_date": "2027-01-04", "days": 28,
            "PEN_GUINE_MODE": "LIMIT", "limit": 1, "timeout_seconds": 10,
            "shifts": [
                {"id": "day", "name": "Day", "kind": "day", "required": 3,
                 "required_by_weekday": {"5": 2, "6": 2}},
                {"id": "night", "name": "Night", "kind": "night", "required": 2},
            ],
            "doctors": doctors,
            "rules": {"max_one_shift_per_day": True},
        }
        slots = med_create_slots(config)
        found = None
        for prefix in med_create_first_jobs(config, slots, target_jobs=4):
            schedule = [None] * len(slots)
            for index, group in enumerate(prefix):
                schedule[index] = group
            found = next(med_search_schedules(
                config, slots, schedule, len(prefix),
                threading.Event(), threading.Event(), time.monotonic()), None)
            if found is not None:
                break

        self.assertIsNotNone(found)
        self.assertTrue(med_is_complete_valid(config, slots, found))
        self.assertEqual(len(found), 56)


if __name__ == "__main__":
    unittest.main()
