"""Vytváří nemocniční směny a hledá jejich platné obsazení."""

from datetime import date, timedelta
from itertools import combinations
import time


def med_create_slots(config):
    """Vytvoří všechny směny v plánovaném období."""
    first_day = date.fromisoformat(config["start_date"])
    slots = []

    for day_number in range(config["days"]):
        current_day = first_day + timedelta(days=day_number)
        weekday = str(current_day.weekday())

        for shift in config["shifts"]:
            required = shift.get("required_by_weekday", {}).get(
                weekday, shift["required"]
            )
            slots.append({
                "day_number": day_number,
                "date": current_day.isoformat(),
                "shift_name": shift["name"],
                "kind": shift["kind"],
                "required": required,
                "min_skills": shift.get("min_skills", {})
            })

    return slots


def med_doctor_can_work(doctor, slot):
    """Zkontroluje běžnou i časově omezenou dostupnost lékaře."""
    shift_date = date.fromisoformat(slot["date"])
    date_text = slot["date"]

    if date_text in doctor.get("unavailable_dates", []):
        return False

    for period in doctor.get("unavailable_periods", []):
        if period["start"] <= date_text <= period["end"]:
            return False

    weekday = shift_date.weekday()
    unavailable_days = doctor.get("unavailable_weekdays", [])
    available_days = doctor.get("available_weekdays", [])
    date_exception = date_text in doctor.get("available_dates", [])

    if not date_exception:
        if weekday in unavailable_days:
            return False
        if available_days and weekday not in available_days:
            return False

    allowed_shifts = doctor.get("available_shift_kinds", [])
    for period in doctor.get("shift_kinds_by_period", []):
        if period["start"] <= date_text <= period["end"]:
            allowed_shifts = period["available_shift_kinds"]

    return not allowed_shifts or slot["kind"] in allowed_shifts


def med_get_combinations(config, slot, deadline=None, pause_event=None, stop_event=None):
    """Postupně vytváří možné skupiny a respektuje pauzu i časový limit."""
    if slot["required"] == 0:
        yield ()
        return

    available = [
        doctor for doctor in config["doctors"]
        if med_doctor_can_work(doctor, slot)
    ]

    for group in combinations(available, slot["required"]):
        if pause_event is not None and stop_event is not None:
            while pause_event.is_set() and not stop_event.is_set():
                stop_event.wait(0.1)
            if stop_event.is_set():
                return
        if deadline is not None and time.monotonic() >= deadline:
            if stop_event is not None:
                stop_event.set()
            return

        has_skills = True
        for skill, minimum in slot["min_skills"].items():
            count = sum(skill in doctor.get("skills", []) for doctor in group)
            if count < minimum:
                has_skills = False
                break

        if has_skills:
            yield tuple(doctor["id"] for doctor in group)


def med_longest_consecutive_days(day_numbers):
    """Vrátí délku nejdelší série po sobě jdoucích dnů."""
    longest = 0
    current = 0
    previous = None

    for day_number in sorted(set(day_numbers)):
        if previous is not None and day_number == previous + 1:
            current += 1
        else:
            current = 1
        longest = max(longest, current)
        previous = day_number

    return longest


def med_is_valid_partial(config, slots, schedule):
    """Kontroluje pravidla, která lze porušit už v rozpracovaném rozpisu."""
    doctors = {doctor["id"]: doctor for doctor in config["doctors"]}
    assigned = {doctor_id: [] for doctor_id in doctors}
    rules = config.get("rules", {})

    for slot_number, group in enumerate(schedule):
        if group is None:
            continue
        if len(group) != slots[slot_number]["required"]:
            return False

        for doctor_id in group:
            if doctor_id not in doctors:
                return False
            assigned[doctor_id].append(slots[slot_number])

        # Pravidla dvojic platí jen pro lékaře na stejné směně.
        for doctor_id in group:
            doctor = doctors[doctor_id]
            partners = set(group) - {doctor_id}
            allowed_partners = doctor.get("only_work_with")
            if allowed_partners and not partners.issubset(set(allowed_partners)):
                return False

            for partner_id in partners:
                partner = doctors[partner_id]
                if partner_id in doctor.get("cannot_work_with", []):
                    return False
                if doctor_id in partner.get("cannot_work_with", []):
                    return False

                forbidden_days = set(doctor.get("cannot_work_with_weekdays", {}).get(partner_id, []))
                forbidden_days.update(partner.get("cannot_work_with_weekdays", {}).get(doctor_id, []))
                weekday = date.fromisoformat(slots[slot_number]["date"]).weekday()
                if weekday in forbidden_days:
                    return False

    for doctor_id, shifts in assigned.items():
        doctor = doctors[doctor_id]
        days = [shift["day_number"] for shift in shifts]

        if rules.get("max_one_shift_per_day") and len(days) != len(set(days)):
            return False
        if doctor.get("max_shifts") is not None and len(shifts) > doctor["max_shifts"]:
            return False

        maximum_week = doctor.get("max_shifts_per_week")
        if maximum_week is not None:
            shifts_per_week = {}
            for shift in shifts:
                week = date.fromisoformat(shift["date"]).isocalendar()[:2]
                shifts_per_week[week] = shifts_per_week.get(week, 0) + 1
            if any(count > maximum_week for count in shifts_per_week.values()):
                return False

        night_days = [shift["day_number"] for shift in shifts if shift["kind"] == "night"]
        day_days = {shift["day_number"] for shift in shifts if shift["kind"] == "day"}

        if rules.get("rest_after_night") and any(day + 1 in day_days for day in night_days):
            return False
        if doctor.get("max_consecutive_days") is not None:
            if med_longest_consecutive_days(days) > doctor["max_consecutive_days"]:
                return False
        if doctor.get("max_consecutive_nights") is not None:
            if med_longest_consecutive_days(night_days) > doctor["max_consecutive_nights"]:
                return False

        # Minima se kontrolují i průběžně: ověříme, že zbývá dost dostupných směn.
        minimum_total = doctor.get("min_shifts", 0)
        minimum_week = doctor.get("min_shifts_per_week", 0)
        minimum_week_kinds = doctor.get("min_shift_kinds_per_week", {})
        if minimum_total or minimum_week or minimum_week_kinds:
            possible_total = 0
            possible_by_week = {}
            for index, slot in enumerate(slots):
                if schedule[index] is None and med_doctor_can_work(doctor, slot):
                    possible_total += 1
                    week = date.fromisoformat(slot["date"]).isocalendar()[:2]
                    counts = possible_by_week.setdefault(week, {})
                    counts[slot["kind"]] = counts.get(slot["kind"], 0) + 1
                    counts["total"] = counts.get("total", 0) + 1

            if len(shifts) + possible_total < minimum_total:
                return False

            assigned_by_week = {}
            for shift in shifts:
                week = date.fromisoformat(shift["date"]).isocalendar()[:2]
                counts = assigned_by_week.setdefault(week, {})
                counts[shift["kind"]] = counts.get(shift["kind"], 0) + 1
                counts["total"] = counts.get("total", 0) + 1

            all_weeks = {
                date.fromisoformat(slot["date"]).isocalendar()[:2]
                for slot in slots
            }
            for week in all_weeks:
                assigned_counts = assigned_by_week.get(week, {})
                possible_counts = possible_by_week.get(week, {})
                if assigned_counts.get("total", 0) + possible_counts.get("total", 0) < minimum_week:
                    return False
                for kind, minimum in minimum_week_kinds.items():
                    total = assigned_counts.get(kind, 0) + possible_counts.get(kind, 0)
                    if total < minimum:
                        return False

    return True


def med_is_complete_valid(config, slots, schedule):
    """Kontroluje úplnost rozpisu a minima za celé období i jednotlivé týdny."""
    if any(group is None for group in schedule):
        return False
    if not med_is_valid_partial(config, slots, schedule):
        return False

    assigned = {doctor["id"]: [] for doctor in config["doctors"]}
    for slot, group in zip(slots, schedule):
        for doctor_id in group:
            assigned[doctor_id].append(slot)

    for doctor in config["doctors"]:
        shifts = assigned[doctor["id"]]
        if len(shifts) < doctor.get("min_shifts", 0):
            return False

        weekly_minimum = doctor.get("min_shifts_per_week", 0)
        weekly_kinds = doctor.get("min_shift_kinds_per_week", {})
        shifts_by_week = {}

        for shift in shifts:
            week = date.fromisoformat(shift["date"]).isocalendar()[:2]
            shifts_by_week.setdefault(week, []).append(shift)

        all_weeks = {
            date.fromisoformat(slot["date"]).isocalendar()[:2]
            for slot in slots
        }
        for week in all_weeks:
            week_shifts = shifts_by_week.get(week, [])
            if len(week_shifts) < weekly_minimum:
                return False
            for kind, minimum in weekly_kinds.items():
                count = sum(shift["kind"] == kind for shift in week_shifts)
                if count < minimum:
                    return False

    return True


def med_search_schedules(config, slots, schedule, start_index,
                         pause_event, stop_event, started_at,
                         stats=None, progress_callback=None):
    """Hledá rozpisy backtrackingem a průběžně kontroluje řízení výpočtu."""
    if stats is None:
        stats = {"nodes": 0}
    stats["nodes"] += 1

    if progress_callback and stats["nodes"] % 1000 == 0:
        progress_callback(stats["nodes"])

    if stop_event.is_set():
        return
    while pause_event.is_set() and not stop_event.is_set():
        stop_event.wait(0.1)
    if stop_event.is_set():
        return

    if (config["PEN_GUINE_MODE"] == "TIMEOUT"
            and time.monotonic() - started_at >= config["timeout_seconds"]):
        stop_event.set()
        return

    if start_index == len(slots):
        if med_is_complete_valid(config, slots, schedule):
            yield [list(group) for group in schedule]
        return

    deadline = None
    if config["PEN_GUINE_MODE"] == "TIMEOUT":
        deadline = started_at + config["timeout_seconds"]

    for group in med_get_combinations(
            config, slots[start_index], deadline, pause_event, stop_event):
        if (config["PEN_GUINE_MODE"] == "TIMEOUT"
                and time.monotonic() - started_at >= config["timeout_seconds"]):
            stop_event.set()
            return
        while pause_event.is_set() and not stop_event.is_set():
            stop_event.wait(0.1)
        if stop_event.is_set():
            return

        schedule[start_index] = group
        if med_is_valid_partial(config, slots, schedule):
            yield from med_search_schedules(
                config, slots, schedule, start_index + 1,
                pause_event, stop_event, started_at, stats, progress_callback
            )
        schedule[start_index] = None

        if stop_event.is_set():
            return


def med_preference_score(config, slots, schedule):
    """Přidělí bod za každou směnu odpovídající preferenci lékaře."""
    preferences = {
        doctor["id"]: doctor.get("preferred_shift_kinds", [])
        for doctor in config["doctors"]
    }
    return sum(
        slots[index]["kind"] in preferences[doctor_id]
        for index, group in enumerate(schedule)
        for doctor_id in group
    )


def med_format_schedule(config, slots, schedule):
    """Převede ID lékařů na jména pro výpis a export."""
    names = {doctor["id"]: doctor["name"] for doctor in config["doctors"]}
    return [
        {
            "date": slot["date"],
            "shift": slot["shift_name"],
            "doctors": [names[doctor_id] for doctor_id in group]
        }
        for slot, group in zip(slots, schedule)
    ]


def med_daily_capacity_possible(config, slots):
    """Rychle odmítne den, který má více míst než dostupných lékařů."""
    if not config.get("rules", {}).get("max_one_shift_per_day"):
        return True

    days = sorted({slot["day_number"] for slot in slots})
    for day_number in days:
        day_slots = [slot for slot in slots if slot["day_number"] == day_number]
        required_total = sum(slot["required"] for slot in day_slots)
        available_doctors = {
            doctor["id"]
            for doctor in config["doctors"]
            for slot in day_slots
            if med_doctor_can_work(doctor, slot)
        }
        if required_total > len(available_doctors):
            return False

    return True


def med_create_first_jobs(config, slots, target_jobs=1, deadline=None):
    """Dělí hledání do disjunktních prefixů až do využitelného počtu větví."""
    if not med_daily_capacity_possible(config, slots):
        return []

    jobs = [[]]
    next_slot = 0
    target_jobs = max(1, target_jobs)

    while next_slot < len(slots) and (next_slot == 0 or len(jobs) < target_jobs):
        expanded_jobs = []
        for prefix in jobs:
            if deadline is not None and time.monotonic() >= deadline:
                raise TimeoutError("Časový limit vypršel při přípravě rozdělení práce.")
            schedule = [None] * len(slots)
            for index, group in enumerate(prefix):
                schedule[index] = group

            for group in med_get_combinations(config, slots[next_slot], deadline):
                if deadline is not None and time.monotonic() >= deadline:
                    raise TimeoutError("Časový limit vypršel při přípravě rozdělení práce.")
                schedule[next_slot] = group
                if med_is_valid_partial(config, slots, schedule):
                    expanded_jobs.append(prefix + [group])

            if deadline is not None and time.monotonic() >= deadline:
                raise TimeoutError("Časový limit vypršel při přípravě rozdělení práce.")

        jobs = expanded_jobs
        next_slot += 1
        if not jobs:
            break

    return jobs
