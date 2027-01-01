"""Vstupní bod programu a jednoduché textové menu."""

import multiprocessing

from coordinator import (
    med_create_state,
    med_start_calculation,
    dem_show_status,
    med_pause_calculation,
    med_resume_calculation,
    med_restart_calculation,
    med_stop_calculation,
    med_export_results,
)


def med_print_menu():
    print("\n========== HOSPITAL OCTOPUS ==========")
    print("1 - Spustit generování")
    print("2 - Zobrazit aktuální stav")
    print("3 - Pozastavit výpočet")
    print("4 - RESUME – pokračovat")
    print("5 - Restartovat výpočet")
    print("6 - Zastavit výpočet")
    print("7 - Exportovat výsledky do CSV")
    print("8 - Ukončit aplikaci")


def med_main():
    hospitalOctopus = med_create_state()

    print("Hospital Octopus – plánování lékařských služeb")
    print("Konfiguraci před spuštěním upravte v souboru config.json.")
    print("Výpočet se nespustí automaticky; čeká na pokyn uživatele.")

    try:
        while True:
            med_print_menu()
            choice = input("Vyberte akci: ").strip()

            if choice == "1":
                med_start_calculation(hospitalOctopus)
            elif choice == "2":
                dem_show_status(hospitalOctopus)
            elif choice == "3":
                med_pause_calculation(hospitalOctopus)
            elif choice == "4":
                med_resume_calculation(hospitalOctopus)
            elif choice == "5":
                med_restart_calculation(hospitalOctopus)
            elif choice == "6":
                med_stop_calculation(hospitalOctopus)
            elif choice == "7":
                med_export_results(hospitalOctopus)
            elif choice == "8":
                break
            else:
                print("Neznámá volba. Zadejte číslo 1 až 8.")

    except (KeyboardInterrupt, EOFError):
        print("\nUkončuji aplikaci...")

    finally:
        if hospitalOctopus["processes"]:
            med_stop_calculation(hospitalOctopus)
        print("Hospital Octopus byl ukončen.")


if __name__ == "__main__":
    multiprocessing.freeze_support()
    med_main()
