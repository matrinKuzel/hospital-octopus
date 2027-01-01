"""Kód, který běží v samostatných výpočetních procesech."""

import time

from scheduler import med_format_schedule, med_preference_score, med_search_schedules


def _stethoscope_worker(worker_id, first_jobs, config, slots,
                        result_queue, pause_event, stop_event,
                        nocturnalCounter, started_at):
    """Prohledá přidělené větve a posílá výsledky i průběžný stav."""
    stats = {"nodes": 0, "branches": 0, "solutions": 0}

    result_queue.put({
        "type": "status", "worker_id": worker_id,
        "message": "Pracovník spuštěn; zahajuje hledání."
    })

    def report_progress(nodes):
        result_queue.put({
            "type": "status", "worker_id": worker_id,
            "message": (
                f"Prohledáno uzlů: {nodes}; větví: {stats['branches']}; "
                f"nalezeno rozpisů: {stats['solutions']}."
            )
        })

    result_queue.put({
        "type": "status", "worker_id": worker_id,
        "message": f"Hledání spuštěno; přiděleno větví: {len(first_jobs)}."
    })

    for prefix in first_jobs:
        if stop_event.is_set():
            break

        stats["branches"] += 1
        schedule = [None] * len(slots)
        for index, group in enumerate(prefix):
            schedule[index] = group

        result_queue.put({
            "type": "status", "worker_id": worker_id,
            "message": (
                f"Zpracovává větev {stats['branches']}/{len(first_jobs)}; "
                f"celkem prohledáno uzlů: {stats['nodes']}."
            )
        })

        for found_schedule in med_search_schedules(
                config, slots, schedule, len(prefix), pause_event, stop_event,
                started_at, stats, report_progress):
            # Parallel Hippocrates Protocol:
            # Zámek chrání společné počítadlo a přesný limit výsledků.
            with nocturnalCounter.get_lock():
                if stop_event.is_set():
                    break
                if (config["PEN_GUINE_MODE"] == "TIMEOUT"
                        and time.monotonic() - started_at >= config["timeout_seconds"]):
                    stop_event.set()
                    break
                if (config["PEN_GUINE_MODE"] == "LIMIT"
                        and nocturnalCounter.value >= config["limit"]):
                    stop_event.set()
                    break

                nocturnalCounter.value += 1
                result_number = nocturnalCounter.value
                if (config["PEN_GUINE_MODE"] == "LIMIT"
                        and result_number >= config["limit"]):
                    stop_event.set()

            stats["solutions"] += 1
            result_queue.put({
                "type": "result",
                "number": result_number,
                "worker_id": worker_id,
                "score": med_preference_score(config, slots, found_schedule),
                "schedule": med_format_schedule(config, slots, found_schedule)
            })

            if stop_event.is_set():
                break

    with nocturnalCounter.get_lock():
        final_count = nocturnalCounter.value

    if (config["PEN_GUINE_MODE"] == "TIMEOUT"
            and time.monotonic() - started_at >= config["timeout_seconds"]):
        reason = "vypršel časový limit"
    elif config["PEN_GUINE_MODE"] == "LIMIT" and final_count >= config["limit"]:
        reason = "dosažen LIMIT"
    elif stop_event.is_set():
        reason = "zastaven uživatelem nebo jiným pracovníkem"
    else:
        reason = "všechny přidělené větve dokončeny"

    result_queue.put({
        "type": "finished", "worker_id": worker_id,
        "status": "dokončen",
        "message": (
            f"{reason}; větví: {stats['branches']}; uzlů: {stats['nodes']}; "
            f"rozpisů: {stats['solutions']}."
        )
    })
