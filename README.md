# BetonCheck

Namizna aplikacija za projektantske kontrole armiranobetonskih elementov. Kontrole vsebujejo računske korake, primerjavo z mejami in izvoz PDF.

---

## Version policy JSON (primer)

Objavi JSON na GitHub (raw URL) ali drug HTTP endpoint:

```json
{
  "min_required_version": "1.0.0",
  "latest_version": "1.0.0"
}
```

### Nastavitev URL

Aplikacija bere URL iz env spremenljivke:

- `BETONCHECK_VERSION_URL`

Privzeta lokacija je določena v `betoncheck/versioning.py`.

---

## Zagon (razvoj)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python run.py --local-version-policy ../Licence/version_policy.json
```

---

V VS Code izberite **BetonCheck – lokalni razvoj** in namestitev Python, v kateri so odvisnosti. Razvojni zagon preveri zahtevano različico iz navedene lokalne datoteke in ne zapisuje spletnega stanja preverjanja. Za običajni zagon uporabite `python run.py` z delujočim spletnim naslovom politike.

## Offline grace period

- Ob uspešnem online preverjanju aplikacija shrani `update_state.json` v AppData/Config.
- Če je uporabnik offline, aplikacija deluje **do 24 ur** od zadnjega uspešnega preverjanja.
- Po tem obdobju (in če še vedno ni interneta) se aplikacija blokira.

---

## Monetization scaffold (pripravljeno, ni v uporabi)

- `betoncheck/licensing/` vsebuje scaffold (interface + free/server provider), da kasneje dodaš licenčni server z minimalnimi spremembami.
- `server_future/` vsebuje FastAPI skeleton, ki ga lahko nadgradiš v poln licenčni server.
- Default način je FREE. Kasneje (monetizacija) boš lahko uporabil:
  - `BETONCHECK_MODE=paid`
  - `BETONCHECK_LICENSE_SERVER_URL=http://127.0.0.1:8000`

## Kontrole MSN in MSU

Na začetnem zaslonu lahko ustvarite projekt iz predloge **AB nosilec**, **AB steber**, **Plošča in preboj** ali **Detajliranje**. V odprtem projektu izberite **Dodaj kontrolo**. Po izračunu gumb **Postopek** prikaže formule, vmesne vrednosti in podlago. Enake podatke vsebuje PDF-poročilo. Zavihek **Rezultati → Pregled kontrol** združuje statuse projekta, omogoča filtriranje in odpre izbrani element.

- **Skica** prikazuje prerez, armaturo ali razpon. Za večji pogled izberite **Povečaj**. **Izvoz skice** omogoča kopiranje, zapis PNG in vektorski zapis SVG.
- **Pregled kontrol** podpira iskanje po oznakah, filtriranje in izvoz prikazanih vrstic v CSV. **Izračunaj neizvedene** obdeluje prikazane neizvedene elemente.
- Pod **Podatki o projektu** vnesite oznako, revizijo in naročnika za naslovnico. V meniju **Nastavitve → Poročilo PDF** izberite, ali PDF vključuje skice.

[Povezava med Excelovimi preglednicami in kontrolami](betoncheck/tasks/workbook_reference.md)
