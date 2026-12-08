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

Spremenljivko nastavite pri upravljani namestitvi, kjer želite uporabljati objavljeno politiko. Običajna namestitev brez tega naslova uporabi različico, vgrajeno v izdajo, in se lahko zažene brez omrežja.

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

V VS Code izberite **BetonCheck – lokalni razvoj** in namestitev Python, v kateri so odvisnosti. Razvojni zagon preveri zahtevano različico iz navedene lokalne datoteke in ne zapisuje spletnega stanja preverjanja. Za običajni zagon uporabite `python run.py`.

## Zagon upravljane namestitve brez povezave

- Pri nastavljenem `BETONCHECK_VERSION_URL` aplikacija po uspešnem preverjanju shrani politiko in njen naslov v `update_state.json` v AppData/Config.
- Ko nastavljeni naslov ni dosegljiv, ista politika velja do 24 ur od zadnjega uspešnega preverjanja. Po izteku se mora aplikacija znova povezati s strežnikom.

---

## Monetization scaffold (pripravljeno, ni v uporabi)

- `betoncheck/licensing/` vsebuje scaffold (interface + free/server provider), da kasneje dodaš licenčni server z minimalnimi spremembami.
- `server_future/` vsebuje FastAPI skeleton, ki ga lahko nadgradiš v poln licenčni server.
- Default način je FREE. Kasneje (monetizacija) boš lahko uporabil:
  - `BETONCHECK_MODE=paid`
  - `BETONCHECK_LICENSE_SERVER_URL=http://127.0.0.1:8000`

## Kontrole MSN in MSU

Obstoječi projekt odprete z izbiro njegove mape na začetnem zaslonu, v meniju **Datoteka** ali v meniju, ki ga odpre desni klik gumba **+**. Levi klik gumba **+** odpre dialog za nov projekt. Če je mapa že odprta, program prikaže obstoječi zavihek z njegovimi spremembami.

Projektno mapo ali njeno datoteko `project.json` lahko tudi povlečete na okno. Desni klik projektnega zavihka odpre ukaze za ta projekt. V meniju **Datoteka → Obnovi zadnjo delovno sejo** znova odprete shranjene projekte in njihove računske zavihke.

Na začetnem zaslonu lahko ustvarite projekt iz predloge **AB nosilec**, **AB steber**, **Plošča in preboj** ali **Detajliranje**. V odprtem projektu izberite **Dodaj kontrolo**. Po izračunu gumb **Postopek** prikaže formule, vmesne vrednosti in podlago. Enake podatke vsebuje PDF-poročilo. Zavihek **Rezultati → Pregled kontrol** združuje statuse projekta, omogoča filtriranje in odpre izbrani element.

- **Skica** prikazuje prerez, armaturo ali razpon. Za večji pogled izberite **Povečaj**. **Izvoz skice** omogoča kopiranje, zapis PNG in vektorski zapis SVG.
- **Pregled kontrol** podpira iskanje po oznakah, filtriranje in izvoz prikazanih vrstic v CSV. **Izračunaj neizvedene** obdeluje prikazane neizvedene elemente.
- Ločilnik med skico in rezultati povlecite za spremembo razmerja. **Razširi rezultate** začasno izkoristi širino računskega zavihka. Širino stolpca spremenite s potegom roba v glavi, dvoklik pa ponovno prilagodi stolpec podatkom. Izbrane širine se obnovijo ob naslednjem zagonu.
- Pod **Podatki o projektu** vnesite oznako, revizijo in naročnika za naslovnico. V meniju **Nastavitve → Poročilo PDF** izberite, ali PDF vključuje skice.
- **Izvozi PDF** privzeto odpre podmapo **Poročila** v mapi trenutnega projekta. Lokacijo lahko spremenite v pogovornem oknu. Predlagano ime vključuje oznako oziroma naziv projekta in revizijo. Če datoteka že obstaja, program izbere naslednje prosto ime, na primer `Porocilo-BetonCheck-AB-026-R03-02.pdf`.

[Povezava med Excelovimi preglednicami in kontrolami](betoncheck/tasks/workbook_reference.md)
