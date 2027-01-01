"""Načtení a kontrola nastavení nemocnice."""

import json
from datetime import date
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parent
CONFIG_FILE = PROJECT_FOLDER / "config.json"
SHIFT_KINDS = {"day", "night", "other"}


def med_check_date_list(values, field_name):
    """Ověří seznam konkrétních dat zapsaných jako YYYY-MM-DD."""
    if not isinstance(values, list):
        raise ValueError(f"Pole '{field_name}' musí být seznam dat.")
    for value in values:
        try:
            date.fromisoformat(value)
        except (TypeError, ValueError):
            raise ValueError(f"Neplatné datum v poli '{field_name}': {value}")


def med_check_periods(periods, field_name):
    """Ověří seznam intervalů s poli start a end."""
    if not isinstance(periods, list):
        raise ValueError(f"Pole '{field_name}' musí být seznam intervalů.")

    for period in periods:
        try:
            start = date.fromisoformat(period["start"])
            end = date.fromisoformat(period["end"])
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"Každý interval v '{field_name}' musí mít platné start a end.")
        if start > end:
            raise ValueError(f"Začátek intervalu v '{field_name}' je po jeho konci.")


def med_load_config():
    """Načte JSON konfiguraci a zkontroluje její hodnoty."""
    with open(CONFIG_FILE, "r", encoding="utf-8") as file:
        config = json.load(file)

    if not isinstance(config.get("hospital"), str):
        raise ValueError("Pole 'hospital' musí být text.")

    try:
        date.fromisoformat(config["start_date"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("Pole 'start_date' musí mít formát YYYY-MM-DD.")

    if type(config.get("days")) is not int or not 1 <= config["days"] <= 90:
        raise ValueError("Pole 'days' musí být celé číslo od 1 do 90.")
    if type(config.get("processes")) is not int or not 1 <= config["processes"] <= 64:
        raise ValueError("Pole 'processes' musí být celé číslo od 1 do 64.")

    modes = ["BEZ OMEZENI", "LIMIT", "TIMEOUT"]
    if config.get("PEN_GUINE_MODE") not in modes:
        raise ValueError("PEN_GUINE_MODE musí být BEZ OMEZENI, LIMIT nebo TIMEOUT.")
    if config["PEN_GUINE_MODE"] == "LIMIT":
        if type(config.get("limit")) is not int or config["limit"] < 1:
            raise ValueError("Pro režim LIMIT musí být limit celé číslo alespoň 1.")
    if config["PEN_GUINE_MODE"] == "TIMEOUT":
        timeout = config.get("timeout_seconds")
        if not isinstance(timeout, (int, float)) or timeout <= 0:
            raise ValueError("Pro režim TIMEOUT musí být timeout_seconds větší než 0.")

    doctors = config.get("doctors")
    shifts = config.get("shifts")
    if not isinstance(doctors, list) or not doctors:
        raise ValueError("Konfigurace musí obsahovat alespoň jednoho lékaře.")
    if not isinstance(shifts, list) or not shifts:
        raise ValueError("Konfigurace musí obsahovat alespoň jednu službu.")
    if any(not isinstance(doctor, dict) for doctor in doctors):
        raise ValueError("Každá položka doctors musí být slovník.")
    if any(not isinstance(shift, dict) for shift in shifts):
        raise ValueError("Každá položka shifts musí být slovník.")

    doctor_ids = [doctor.get("id") for doctor in doctors]
    shift_ids = [shift.get("id") for shift in shifts]
    if any(not isinstance(value, str) or not value for value in doctor_ids):
        raise ValueError("Každý lékař musí mít textové ID.")
    if any(not isinstance(value, str) or not value for value in shift_ids):
        raise ValueError("Každá služba musí mít textové ID.")
    if len(doctor_ids) != len(set(doctor_ids)):
        raise ValueError("ID lékařů musí být jedinečná.")
    if len(shift_ids) != len(set(shift_ids)):
        raise ValueError("ID služeb musí být jedinečná.")

    rules = config.get("rules", {})
    if not isinstance(rules, dict):
        raise ValueError("Pole 'rules' musí být slovník.")
    for rule_name in ["max_one_shift_per_day", "rest_after_night"]:
        if rule_name in rules and type(rules[rule_name]) is not bool:
            raise ValueError(f"Pravidlo '{rule_name}' musí být true nebo false.")

    for shift in shifts:
        if not isinstance(shift, dict):
            raise ValueError("Každá položka shifts musí být slovník.")
        if not isinstance(shift.get("name"), str) or not shift["name"]:
            raise ValueError(f"Služba {shift.get('id')} musí mít název.")
        if type(shift.get("required")) is not int or not 1 <= shift["required"] <= len(doctors):
            raise ValueError(f"Neplatný počet lékařů u služby {shift['id']}.")
        if shift.get("kind") not in SHIFT_KINDS:
            raise ValueError(f"Neplatný druh služby u služby {shift['id']}.")

        weekday_requirements = shift.get("required_by_weekday", {})
        if not isinstance(weekday_requirements, dict):
            raise ValueError(f"required_by_weekday u služby {shift['id']} musí být slovník.")
        for weekday, required in weekday_requirements.items():
            if (weekday not in [str(day) for day in range(7)]
                    or type(required) is not int
                    or not 0 <= required <= len(doctors)):
                raise ValueError(f"Neplatné required_by_weekday u služby {shift['id']}.")

        try:
            start_hour, start_minute = map(int, shift["start"].split(":"))
            end_hour, end_minute = map(int, shift["end"].split(":"))
            valid_times = (
                0 <= start_hour <= 23 and 0 <= end_hour <= 23
                and 0 <= start_minute <= 59 and 0 <= end_minute <= 59
            )
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"Neplatný čas začátku nebo konce služby {shift['id']}.")

        start_minutes = start_hour * 60 + start_minute
        end_minutes = end_hour * 60 + end_minute
        duration = (end_minutes - start_minutes) % (24 * 60)
        if not valid_times or duration != 12 * 60:
            raise ValueError(f"Služba {shift['id']} musí trvat přesně 12 hodin.")

        min_skills = shift.get("min_skills", {})
        if not isinstance(min_skills, dict):
            raise ValueError(f"min_skills u služby {shift['id']} musí být slovník.")
        for skill, minimum in min_skills.items():
            if type(minimum) is not int or not 0 <= minimum <= shift["required"]:
                raise ValueError(f"Neplatný počet kvalifikací '{skill}' u služby {shift['id']}.")

    for doctor in doctors:
        if not isinstance(doctor, dict):
            raise ValueError("Každá položka doctors musí být slovník.")
        if not isinstance(doctor.get("name"), str) or not doctor["name"]:
            raise ValueError(f"Lékař {doctor['id']} musí mít jméno.")
        if not isinstance(doctor.get("skills", []), list):
            raise ValueError(f"skills u lékaře {doctor['id']} musí být seznam.")

        med_check_date_list(doctor.get("unavailable_dates", []), "unavailable_dates")
        med_check_date_list(doctor.get("available_dates", []), "available_dates")
        med_check_periods(doctor.get("unavailable_periods", []), "unavailable_periods")
        med_check_periods(doctor.get("shift_kinds_by_period", []), "shift_kinds_by_period")

        for period in doctor.get("shift_kinds_by_period", []):
            allowed = period.get("available_shift_kinds")
            if not isinstance(allowed, list) or any(kind not in SHIFT_KINDS for kind in allowed):
                raise ValueError(f"Neplatné available_shift_kinds v časovém pravidle lékaře {doctor['id']}.")

        for field in ["unavailable_weekdays", "available_weekdays"]:
            days = doctor.get(field, [])
            if not isinstance(days, list) or any(type(day) is not int or not 0 <= day <= 6 for day in days):
                raise ValueError(f"Pole '{field}' u lékaře {doctor['id']} musí obsahovat dny 0 až 6.")

        allowed_kinds = doctor.get("available_shift_kinds", [])
        if not isinstance(allowed_kinds, list) or any(kind not in SHIFT_KINDS for kind in allowed_kinds):
            raise ValueError(f"Neplatné available_shift_kinds u lékaře {doctor['id']}.")
        preferences = doctor.get("preferred_shift_kinds", [])
        if not isinstance(preferences, list) or any(kind not in SHIFT_KINDS for kind in preferences):
            raise ValueError(f"Neplatné preferred_shift_kinds u lékaře {doctor['id']}.")

        for field in ["min_shifts", "min_shifts_per_week"]:
            value = doctor.get(field, 0)
            if type(value) is not int or value < 0:
                raise ValueError(f"Pole '{field}' u lékaře {doctor['id']} musí být nezáporné celé číslo.")

        for field in ["max_shifts", "max_shifts_per_week",
                      "max_consecutive_days", "max_consecutive_nights"]:
            value = doctor.get(field)
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError(f"Pole '{field}' u lékaře {doctor['id']} musí být nezáporné celé číslo nebo null.")

        weekly_kinds = doctor.get("min_shift_kinds_per_week", {})
        if not isinstance(weekly_kinds, dict):
            raise ValueError(f"min_shift_kinds_per_week u lékaře {doctor['id']} musí být slovník.")
        for kind, minimum in weekly_kinds.items():
            if kind not in SHIFT_KINDS or type(minimum) is not int or minimum < 0:
                raise ValueError(f"Neplatné min_shift_kinds_per_week u lékaře {doctor['id']}.")

        for field in ["only_work_with", "cannot_work_with"]:
            partner_ids = doctor.get(field, [])
            if not isinstance(partner_ids, list):
                raise ValueError(f"Pole '{field}' u lékaře {doctor['id']} musí být seznam ID.")
            if any(partner not in doctor_ids or partner == doctor["id"] for partner in partner_ids):
                raise ValueError(f"Neplatné ID v poli '{field}' u lékaře {doctor['id']}.")

        weekday_pairs = doctor.get("cannot_work_with_weekdays", {})
        if not isinstance(weekday_pairs, dict):
            raise ValueError(f"cannot_work_with_weekdays u lékaře {doctor['id']} musí být slovník.")
        for partner, days in weekday_pairs.items():
            if partner not in doctor_ids or partner == doctor["id"]:
                raise ValueError(f"Neznámý partner v cannot_work_with_weekdays u lékaře {doctor['id']}.")
            if not isinstance(days, list) or any(type(day) is not int or not 0 <= day <= 6 for day in days):
                raise ValueError(f"Neplatné dny pro dvojici lékařů {doctor['id']} a {partner}.")

    return config
