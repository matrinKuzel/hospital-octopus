"""Ukládání výsledků, diagnostika a export do CSV."""

import csv
import json
import logging
from pathlib import Path
from queue import Empty

def med_monitor_messages(state):
    """Čte zprávy pracovníků, ukládá výsledky a zapisuje diagnostiku."""
    result_path = state["result_path"]
    log_path = state["log_path"]
    result_queue = state["result_queue"]
    monitor_stop = state["monitor_stop"]

    logger = logging.getLogger("hospital_octopus_" + state["run_id"])
    logger.setLevel(logging.INFO)
    handler = logging.FileHandler(log_path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s - %(message)s"))
    logger.addHandler(handler)

    try:
        with open(result_path, "w", encoding="utf-8") as result_file:
            while True:
                try:
                    message = result_queue.get(timeout=0.2)
                except Empty:
                    if monitor_stop.is_set():
                        break
                    continue

                message_type = message["type"]
                worker_id = message.get("worker_id", "-")

                if message_type == "result":
                    result_file.write(json.dumps(message, ensure_ascii=False) + "\n")
                    result_file.flush()
                    logger.info(
                        "Nalezen rozpis %s pracovníkem %s; skóre preference %s.",
                        message["number"], worker_id, message["score"]
                    )

                elif message_type == "status":
                    with state["status_lock"]:
                        state["worker_status"][worker_id] = message["message"]
                    logger.info("Pracovník %s: %s", worker_id, message["message"])

                elif message_type == "finished":
                    with state["status_lock"]:
                        state["worker_status"][worker_id] = message["message"]
                    logger.info("Pracovník %s skončil: %s", worker_id, message["message"])

    finally:
        logger.removeHandler(handler)
        handler.close()


def med_export_csv(result_path, run_id):
    """Vyexportuje uložené rozpisy do CSV pro tabulkový editor."""
    if result_path is None or not Path(result_path).exists():
        print("Nejsou k dispozici žádné výsledky k exportu.")
        return

    project_folder = Path(__file__).resolve().parent
    export_path = project_folder / "results" / f"export_{run_id}.csv"
    exported_rows = 0

    with open(result_path, "r", encoding="utf-8") as result_file:
        with open(export_path, "w", newline="", encoding="utf-8-sig") as csv_file:
            writer = csv.writer(csv_file, delimiter=";")
            writer.writerow(["Číslo rozpisu", "Datum", "Služba", "Lékaři", "Skóre preferencí"])

            for line in result_file:
                result = json.loads(line)
                for shift in result["schedule"]:
                    writer.writerow([
                        result["number"],
                        shift["date"],
                        shift["shift"],
                        ", ".join(shift["doctors"]),
                        result["score"]
                    ])
                    exported_rows += 1

    print(f"CSV export hotov: {export_path}")
    print(f"Vyexportované řádky: {exported_rows}")
