"""Řízení výpočetních procesů a společného stavu aplikace."""

import json
import multiprocessing
import os
import threading
import time
from datetime import datetime
from pathlib import Path

from config import med_load_config
from results import med_monitor_messages
from scheduler import med_create_slots, med_create_first_jobs
from worker import _stethoscope_worker
from results import med_export_csv

PROJECT_FOLDER = Path(__file__).resolve().parent

def med_create_state():
    """Připraví jednoduchý slovník se stavem hlavního programu."""
    return {
        "processes": [],
        "worker_count": 0,
        "result_queue": None,
        "pause_event": None,
        "stop_event": None,
        "nocturnalCounter": None,
        "monitor_stop": None,
        "monitor_thread": None,
        "worker_status": {},
        "status_lock": threading.Lock(),
        "result_path": None,
        "log_path": None,
        "run_id": None,
        "config": None
    }

def med_cleanup_finished_run(hospitalOctopus):
    """Uvolní frontu a monitor po výpočtu, jehož procesy už skončily."""
    if not hospitalOctopus["processes"]:
        return

    hospitalOctopus["monitor_stop"].set()
    monitor = hospitalOctopus["monitor_thread"]
    if monitor is not None:
        monitor.join(timeout=3)

    result_queue = hospitalOctopus["result_queue"]
    if result_queue is not None:
        result_queue.close()

    hospitalOctopus["processes"] = []

def med_start_calculation(hospitalOctopus):
    """Načte konfiguraci a spustí samostatné procesy pro hledání."""
    if any(process.is_alive() for process in hospitalOctopus["processes"]):
        print("Výpočet už běží. Nejdříve ho zastavte nebo restartujte.")
        return

    # Předchozí výpočet mohl skončit přirozeně. Uvolníme jeho monitor a frontu.
    med_cleanup_finished_run(hospitalOctopus)

    try:
        config = med_load_config()
        slots = med_create_slots(config)
        started_at = time.monotonic()
        deadline = (started_at + config["timeout_seconds"]
                    if config["PEN_GUINE_MODE"] == "TIMEOUT" else None)
        first_jobs = med_create_first_jobs(
            config, slots, config["processes"], deadline
        )
    except TimeoutError as error:
        print("Časový limit vypršel:", error)
        return
    except (AttributeError, OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        print("Chyba konfigurace:", error)
        return

    if not first_jobs:
        print("Není možné vytvořit platnou počáteční větev hledání.")
        print("Zkontrolujte dostupnost, kapacity, kvalifikace a pravidla v config.json.")
        return

    process_count = min(config["processes"], len(first_jobs))
    context = multiprocessing.get_context("spawn")

    # Události a fronta jsou společné pro všechny výpočetní procesy.
    result_queue = context.Queue()
    pause_event = context.Event()  # Nastavená událost znamená pauzu.
    stop_event = context.Event()
    nocturnalCounter = context.Value("q", 0)

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + str(os.getpid())
    result_folder = PROJECT_FOLDER / "results"
    log_folder = PROJECT_FOLDER / "logs"
    result_folder.mkdir(exist_ok=True)
    log_folder.mkdir(exist_ok=True)

    hospitalOctopus["processes"] = []
    hospitalOctopus["worker_count"] = process_count
    hospitalOctopus["result_queue"] = result_queue
    hospitalOctopus["pause_event"] = pause_event
    hospitalOctopus["stop_event"] = stop_event
    hospitalOctopus["nocturnalCounter"] = nocturnalCounter
    hospitalOctopus["monitor_stop"] = threading.Event()
    hospitalOctopus["worker_status"] = {}
    hospitalOctopus["config"] = config
    hospitalOctopus["run_id"] = run_id
    hospitalOctopus["result_path"] = result_folder / f"schedules_{run_id}.jsonl"
    hospitalOctopus["log_path"] = log_folder / f"activity_{run_id}.log"

    hospitalOctopus["monitor_thread"] = threading.Thread(
        target=med_monitor_messages,
        args=(hospitalOctopus,),
        daemon=True
    )
    hospitalOctopus["monitor_thread"].start()

    for worker_number in range(process_count):
        jobs_for_worker = first_jobs[worker_number::process_count]
        process = context.Process(
            target=_stethoscope_worker,
            name=f"_stethoscope_worker_{worker_number + 1}",
            args=(
                worker_number + 1,
                jobs_for_worker,
                config,
                slots,
                result_queue,
                pause_event,
                stop_event,
                nocturnalCounter,
                started_at
            )
        )
        process.start()
        hospitalOctopus["processes"].append(process)

    print(f"Výpočet spuštěn pro nemocnici: {config['hospital']}")
    print(f"Počet výpočetních procesů: {process_count}")
    print(f"Počet připravených větví hledání: {len(first_jobs)}")
    print(f"Režim: {config['PEN_GUINE_MODE']}")
    print("Výsledky se ukládají do:", hospitalOctopus["result_path"])

def dem_worker_status(hospitalOctopus):
    """Vypíše poslední známý stav každého výpočetního pracovníka."""
    with hospitalOctopus["status_lock"]:
        statuses = dict(hospitalOctopus["worker_status"])

    if not statuses:
        print("Zatím nejsou dostupné žádné zprávy od pracovníků.")
        return

    for worker_id in sorted(statuses):
        print(f"Pracovník {worker_id}: {statuses[worker_id]}")

def dem_show_status(hospitalOctopus):
    """Zobrazí celkový stav výpočtu a počítadlo nalezených rozpisů."""
    if (hospitalOctopus["processes"]
            and not any(process.is_alive() for process in hospitalOctopus["processes"])):
        med_cleanup_finished_run(hospitalOctopus)

    counter = hospitalOctopus["nocturnalCounter"]

    if counter is None:
        print("Žádný výpočet zatím nebyl spuštěn.")
        return

    with counter.get_lock():
        found_count = counter.value

    running_count = sum(process.is_alive() for process in hospitalOctopus["processes"])
    print("\n--- AKTUÁLNÍ STAV ---")
    print("Nalezené rozpisy (nocturnalCounter):", found_count)
    print("Aktivní procesy:", running_count, "/", hospitalOctopus["worker_count"])
    print("Výsledek:", hospitalOctopus["result_path"])
    print("Log:", hospitalOctopus["log_path"])
    dem_worker_status(hospitalOctopus)

def med_pause_calculation(hospitalOctopus):
    """Pozastaví všechny pracovníky."""
    if hospitalOctopus["pause_event"] is None:
        print("Nejdříve spusťte výpočet.")
        return
    hospitalOctopus["pause_event"].set()
    print("Výpočet pozastaven. Zvolte RESUME pro pokračování.")

def med_resume_calculation(hospitalOctopus):
    """Obnoví všechny pracovníky po pauze."""
    if hospitalOctopus["pause_event"] is None:
        print("Nejdříve spusťte výpočet.")
        return
    hospitalOctopus["pause_event"].clear()
    print("Výpočet pokračuje.")

def med_stop_calculation(hospitalOctopus):
    """Požádá pracovníky o ukončení a počká na jejich procesy."""
    processes = hospitalOctopus["processes"]
    if not processes:
        print("Žádný výpočet není spuštěný.")
        return

    if not any(process.is_alive() for process in processes):
        med_cleanup_finished_run(hospitalOctopus)
        print("Výpočet už byl dokončen.")
        return

    hospitalOctopus["stop_event"].set()
    hospitalOctopus["pause_event"].clear()

    for process in processes:
        process.join(timeout=2)
        if process.is_alive():
            process.terminate()
            process.join()

    hospitalOctopus["monitor_stop"].set()
    monitor = hospitalOctopus["monitor_thread"]
    if monitor is not None:
        monitor.join(timeout=3)

    result_queue = hospitalOctopus["result_queue"]
    if result_queue is not None:
        result_queue.close()

    hospitalOctopus["processes"] = []
    print("Výpočet byl zastaven.")

def med_restart_calculation(hospitalOctopus):
    """Ukončí aktuální výpočet a načte konfiguraci znovu od začátku."""
    if hospitalOctopus["processes"]:
        med_stop_calculation(hospitalOctopus)
    med_start_calculation(hospitalOctopus)


def med_export_results(hospitalOctopus):
    """Připraví dokončený výpočet a předá soubor k exportu do CSV."""
    if (hospitalOctopus["processes"]
            and not any(process.is_alive() for process in hospitalOctopus["processes"])):
        med_cleanup_finished_run(hospitalOctopus)

    med_export_csv(hospitalOctopus["result_path"], hospitalOctopus["run_id"])
