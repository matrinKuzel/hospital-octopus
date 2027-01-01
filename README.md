# Hospital Octopus – školní projekt

**Autor:** Martin Kůžel  
**Kontakt:** kuzel@spsejecna.cz  
**Škola:** SPŠE ječná  
**Typ práce:** Školní programátorský projekt  
**Datum:** 29. 12. 2026

## 1. Co program dělá

Program vytváří rozpis denních, nočních a dalších nakonfigurovaných služeb pro lékaře. Uživatel nastaví nemocnici, období, lékaře, kvalifikace, dostupnost, pravidla, počet procesů a režim hledání v `config.json`.

Výpočty probíhají ve skutečně samostatných procesech přes standardní knihovnu `multiprocessing`. Menu zůstává dostupné během výpočtu. Uživatel může výpočet spustit, pozastavit, obnovit, restartovat nebo zastavit.

Výsledky se zapisují průběžně do JSON Lines souboru v `results/`. Události pracovníků se zaznamenávají do logu v `logs/`. Výsledky lze exportovat do CSV, například pro otevření v Excelu nebo LibreOffice Calc.

**Upozornění:** Pravidla jsou pouze modelová pro školní projekt. Program není určen k plánování skutečných nemocničních směn bez odborného ověření všech pravidel.

## 2. Jednoduchá struktura

```text
hospital_octopus_simple/
├── main.py             # pouze uživatelské menu a vstupní bod
├── config.py           # načtení a kontrola config.json
├── coordinator.py      # start, pauza, pokračování, restart a stop procesů
├── scheduler.py        # tvorba směn, kontrola pravidel a vyhledávací algoritmus
├── worker.py           # funkce jednoho výpočetního procesu
├── results.py          # ukládání výsledků, logování a CSV export
├── config.json         # lékaři, směny, pravidla a režim hledání
├── LESSON_1.md         # stručný průvodce architekturou
├── tests/
│   ├── test_scheduler.py       # plánovací pravidla a ukázkové scénáře
│   ├── test_config.py          # kontrola konfigurace
│   └── test_multiprocessing.py # spuštění skutečných procesů
├── results/            # automaticky ukládané rozpisy a CSV exporty
├── logs/               # diagnostické záznamy
├── run.bat             # spuštění ve Windows
├── run.sh              # spuštění v Linuxu/macOS
└── README.md
```

## 3. Odpovědnosti jednotlivých souborů

- `main.py` zobrazuje menu, čte volbu uživatele a volá příslušnou funkci. Neobsahuje plánovací algoritmus ani správu procesů.
- `config.py` načítá JSON a kontroluje základní hodnoty konfigurace.
- `coordinator.py` je hlavní koordinátor `hospitalOctopus`. Vytváří procesy, sdílí synchronizační prostředky a obsluhuje start, pauzu, pokračování, restart a zastavení výpočtu.
- `scheduler.py` vytváří směny, kontroluje pravidla a prohledává možné rozpisy.
- `worker.py` obsahuje `_stethoscope_worker`, tedy kód běžící v samostatných procesech.
- `results.py` přijímá zprávy pracovníků, průběžně ukládá výsledky, zapisuje log a exportuje CSV.

Tím má každý soubor jasnější důvod, proč existuje. `main.py` je záměrně krátký: jeho úkolem je pouze propojit uživatelské menu s ostatními částmi programu. Hlavní koordinující komponenta se jmenuje `hospitalOctopus`; její sdílený stav připravuje `med_create_state()` a operace nad ním provádí `coordinator.py`.

## 4. Použité technologie

- Python 3.10 nebo novější.
- Pouze standardní knihovny: `multiprocessing`, `threading`, `itertools`, `datetime`, `json`, `csv`, `logging`, `pathlib`, `time`, `os` a další součásti Pythonu.
- Žádné externí balíčky ani externí služby.

## 5. Spuštění

### Windows

1. Nainstalujte Python 3.10 nebo novější.
2. Otevřete `config.json` a upravte údaje nemocnice.
3. Dvojklikem spusťte `run.bat`.

### Linux/macOS

```sh
python3 main.py
```

Program se po spuštění nepočítá automaticky. Čeká na výběr uživatele v menu.

## 6. Ovládání

| Volba | Akce |
|---|---|
| 1 | Spustit generování podle aktuální konfigurace |
| 2 | Zobrazit počet rozpisů a stav každého pracovníka |
| 3 | Pozastavit výpočet |
| 4 | RESUME – pokračovat |
| 5 | Restartovat výpočet a znovu načíst konfiguraci |
| 6 | Zastavit výpočet, aplikace zůstane spuštěná |
| 7 | Exportovat výsledky do CSV |
| 8 | Ukončit aplikaci |

Konfiguraci lze upravit v textovém editoru. Změny se načtou při novém spuštění výpočtu nebo při jeho restartu; již běžící pracovníci používají konfiguraci, se kterou byli spuštěni.

## 7. Režimy hledání

V `config.json` je proměnná `PEN_GUINE_MODE`:

- `"BEZ OMEZENI"` – hledá všechny přípustné rozpisy, dokud uživatel výpočet nezastaví.
- `"LIMIT"` – skončí po nalezení počtu rozpisů uvedeného v položce `limit`.
- `"TIMEOUT"` – skončí po uplynutí času v `timeout_seconds`.

Počet procesů se nastavuje položkou `processes`.

## 8. Konfigurace

### Nemocnice a období

- `hospital`: název nemocnice nebo oddělení.
- `start_date`: první datum období, formát `YYYY-MM-DD`.
- `days`: počet dnů období, 1 až 90.
- `processes`: počet paralelních procesů, 1 až 64.

### Směny

Každá položka `shifts` má:

- `id`: jedinečný identifikátor směny.
- `name`: zobrazovaný název.
- `kind`: `day`, `night` nebo `other`.
- `start`, `end`: časy začátku a konce; konfigurace ověřuje, že služba trvá přesně 12 hodin. Noční směna může končit následující den.
- `required`: výchozí počet lékařů, kteří musí být na směně.
- `required_by_weekday`: nepovinná mapa počtu lékařů podle dne v týdnu (klíče `0` pondělí až `6` neděle); přepisuje výchozí počet pro vybrané dny.
- `min_skills`: minimální počet lékařů s vybranou kvalifikací.

Příklad:

```json
{
  "id": "day",
  "name": "Denní služba",
  "kind": "day",
  "start": "07:00",
  "end": "19:00",
  "required": 2,
  "min_skills": {"chirurgie": 1}
}
```

### Lékaři

Každý lékař může mít:

- `id` a `name`: jedinečný identifikátor a zobrazované jméno.
- `skills`: seznam kvalifikací, například `chirurgie`.
- `unavailable_dates`: konkrétní data, kdy nemůže pracovat.
- `unavailable_weekdays`: dny v týdnu, kdy nemůže pracovat (0 = pondělí, 6 = neděle).
- `available_weekdays`: pokud je vyplněno, může pracovat pouze v uvedené dny.
- `available_dates`: konkrétní výjimky z omezení dnů v týdnu. Nepřepisují `unavailable_dates` ani interval dovolené v `unavailable_periods`.
- `available_shift_kinds`: běžně povolené druhy směn (`day`, `night`, `other`). Prázdný seznam znamená bez omezení.
- `unavailable_periods`: seznam intervalů `{ "start": "YYYY-MM-DD", "end": "YYYY-MM-DD" }`; obě hranice jsou včetně.
- `shift_kinds_by_period`: seznam časově omezených povolení, například `{ "start": "2027-01-04", "end": "2027-01-17", "available_shift_kinds": ["day"] }`. V uvedeném období přepíše běžné `available_shift_kinds`.
- `min_shifts`: minimum služeb za celé plánované období.
- `max_shifts`: maximum služeb za celé plánované období; `null` znamená bez maxima.
- `max_shifts_per_week`: maximum služeb v každém kalendářním týdnu, který zasahuje do plánovaného období.
- `min_shifts_per_week`: minimum služeb v každém kalendářním týdnu, který zasahuje do plánovaného období.
- `min_shift_kinds_per_week`: minima podle druhu směny v každém týdnu, například `{ "day": 1 }`.
- `max_consecutive_days`: nejvyšší povolený počet kalendářních dnů za sebou, ve kterých lékař pracuje.
- `max_consecutive_nights`: nejvyšší počet nočních směn v po sobě jdoucích dnech.
- `only_work_with`: pokud lékař pracuje ve skupině, všichni jeho kolegové na stejné směně musí být uvedeni v tomto seznamu. Prázdný seznam toto omezení nezavádí.
- `cannot_work_with`: lékaři v tomto seznamu nesmějí být ve stejné skupině na jedné směně. Omezení platí i tehdy, když ho uvede pouze jeden z lékařů.
- `cannot_work_with_weekdays`: omezení dvojic podle dne v týdnu, například `{ "filip": [0, 1, 2, 3, 4] }` zakáže společnou směnu s Filipem od pondělí do pátku.
- `preferred_shift_kinds`: preferované druhy směn. Preference se započítává do skóre, ale není zákazem.

Příklad lékaře s dovolenou, časově omezenou dostupností a týdenními požadavky:

```json
{
  "id": "cyril",
  "name": "Cyril",
  "skills": ["chirurgie"],
  "available_shift_kinds": ["day", "night"],
  "unavailable_periods": [],
  "shift_kinds_by_period": [
    {
      "start": "2027-01-04",
      "end": "2027-01-17",
      "available_shift_kinds": ["day"]
    }
  ],
  "min_shifts_per_week": 2,
  "max_consecutive_days": 3,
  "max_consecutive_nights": 1
}
```

### Pravidla dvojic

Příklad: David může pracovat pouze s Adamem nebo Gabrielou; Barbora nesmí pracovat s Cyrilem:

```json
[
  { "id": "david", "only_work_with": ["adam", "gabriela"] },
  { "id": "barbora", "cannot_work_with": ["cyril"] }
]
```

Pravidla pro dvojice platí pouze pro lékaře zařazené do stejné směny. Pole `cannot_work_with_weekdays` umožňuje přidat výjimku podle dnů v týdnu, například povolit dvojici Eva a Filip pouze o víkendech.

### Společná pravidla

- `max_one_shift_per_day`: pokud je `true`, lékař nesmí mít dvě směny ve stejném dni.
- `rest_after_night`: pokud je `true`, lékař nesmí mít denní směnu den po noční směně.

Většina individuálních pravidel je volitelná. Pokud pole v konfiguraci chybí, dané omezení se nepoužije. Tím lze stejný program nastavit pro různé velikosti nemocnic a různé rozpisy bez změny zdrojového kódu.

## 9. Jak program hledá rozpisy

1. `scheduler.py` vytvoří všechny směny v požadovaném období.
2. Program hledá možné skupiny lékařů pro první směnu a podle potřeby pokračuje i do dalších směn, dokud nevytvoří dost samostatných počátečních větví pro požadovaný počet procesů.
3. Počáteční větve se rozdělí mezi pracovníky. Každá větev patří právě jednomu procesu, takže stejná část hledání se záměrně nespouští dvakrát.
4. Každý pracovník doplňuje zbytek rozpisu algoritmem backtracking (návratové prohledávání).
5. Po každém přiřazení se kontrolují dostupnost, kvalifikace, pravidla dvojic, denní limity, noční odpočinek a maximální série. Neplatná větev se dál neprohledává.
6. Po dokončení se kontrolují i minima za celé období a za jednotlivé týdny.
7. Dokončený platný rozpis pracovník pošle hlavnímu programu.

Kombinace lékařů na jedné směně se vytvářejí pomocí `itertools.combinations`, takže prohozené pořadí stejné skupiny nevytvoří duplicitní řešení.

## 10. Paralelní zpracování a synchronizace

Program používá jednoduché synchronizační prostředky; nepotřebuje zámek kolem celé plánovací logiky:

- `multiprocessing.Process`: samostatné procesy pro výpočet.
- `multiprocessing.Queue`: zprávy mezi pracovníky a hlavním programem.
- `multiprocessing.Event`: společný signál pro pauzu a zastavení.
- `multiprocessing.Value` s 64bitovým čítačem: společné počítadlo `nocturnalCounter`, které zvládne i miliardy nalezených rozpisů.
- `Value.get_lock()`: zámek, který zajistí, že dva procesy neupraví počítadlo současně. Stejný zámek chrání také režim LIMIT před překročením požadovaného počtu výsledků.
- `threading.Thread`: malý monitorovací běh v hlavním procesu, který čte frontu a ukládá zprávy, zatímco menu čeká na vstup uživatele.

Synchronizační část je v `worker.py` označena komentářem `Parallel Hippocrates Protocol`.

## 11. Ukládání výsledků a logů

Každý běh vytváří vlastní soubory s časem spuštění a PID hlavního procesu. Díky tomu si dvě spuštěné kopie programu nepřepisují výsledky.

- `results/schedules_*.jsonl`: jeden nalezený rozpis na jeden řádek ve formátu JSON.
- `results/export_*.csv`: tabulkový export výsledků.
- `logs/activity_*.log`: zprávy o spuštění, práci a dokončení jednotlivých procesů.

Pracovníci průběžně hlásí počet prohledaných uzlů, přidělených větví a nalezených rozpisů. Monitor běží v samostatném vlákně hlavního procesu. Zápis výsledků se provádí průběžně a soubor se po každém výsledku flushne, takže již uložené rozpisy zůstávají dostupné i po neočekávaném ukončení systému.

## 12. Testy

Testy používají pouze standardní modul `unittest`. Spouštějí se z kořenové složky projektu:

```sh
python -m unittest discover -s tests -v
```

- `test_config.py` kontroluje správnost a odmítání chybné konfigurace.
- `test_scheduler.py` kontroluje tvorbu směn, dostupnost včetně datumových intervalů, změnu povoleného druhu směny v čase, kvalifikace, pravidla dvojic, denní a týdenní limity, týdenní minima, maximální po sobě jdoucí dny a noci, rozdělení práce a časový limit.
- `test_multiprocessing.py` spouští dva skutečné procesy pomocí `spawn`; ověřuje různé PID pracovníků, režim LIMIT, jedinečné výsledky, stavové zprávy a trvalý log.

Ukázkové situace ze zadání jsou pokryty takto:

| Situace | Automatická kontrola |
|---|---|
| VO1 | Ověří všechny čtyři rozpisy pro dva lékaře a dva dny. |
| VT2 | Ověří, že při dostupnosti, směnných omezeních, týdenním minimu a maximu existuje přípustný rozpis. |
| VU3 | Ověří nalezení deseti platných rozpisů včetně kvalifikací a pravidel dvojic. |
| O4V | Ověří nalezení platného rozpisu na čtyři týdny včetně změn dostupnosti, víkendového obsazení a týdenních požadavků. |
| R5X | Ověří, že nedostatek dostupných lékařů v pátek je rozpoznán jako neřešitelný. |

Před odevzdáním proveďte také ruční spuštění na cílovém školním PC s Windows. Automatické testy v této vývojové verzi byly spuštěny na Pythonu 3.13 v Linuxu; tím není potvrzeno chování na konkrétním školním počítači.

## 13. Známá omezení

- Pravidla se zadávají v předem připravených polích JSON. Přidání úplně nového typu pravidla vyžaduje úpravu `scheduler.py`.
- Preference se pouze bodují. Program zatím neřadí výsledné rozpisy podle skóre.
- Počet aktivních procesů může být menší než nastavený počet, pokud existuje méně nezávislých počátečních větví, než je procesů. Program se pokusí rozdělit práci i podle dalších směn.
- Při režimu `BEZ OMEZENI` může hledání trvat velmi dlouho; uživatel ho může kdykoliv zastavit.
- Časový limit začíná při přípravě rozdělení práce. Pokud limit vyprší už během této přípravy, program výpočet nespustí.
- Při nuceném ukončení procesu operačním systémem se může ztratit právě odesílaná, ale ještě neuložená zpráva. Již zapsané výsledky zůstávají v souboru.
- Modelovaná pravidla nenahrazují skutečné zdravotnické, pracovněprávní a bezpečnostní požadavky.

