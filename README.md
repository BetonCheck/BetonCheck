# BetonCheck – Free phase (MVP)a

V brezplačni fazi sistem vsebuje **samo**:

1. **Online version check** (npr. GitHub raw JSON)
2. **Minimal required version** (hard block)
3. **Offline grace period 7 dni** (če ni interneta)

Kasneje (monetizacija) se doda licenčni server in modularni subscription sistem.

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

Če ni nastavljena, uporabi placeholder:
`https://raw.githubusercontent.com/your-org/BetonCheck/main/version_policy.json`

---

## Zagon (razvoj)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

---

## Offline grace period

- Ob uspešnem online preverjanju aplikacija shrani `update_state.json` v AppData/Config.
- Če je uporabnik offline, aplikacija deluje **do 7 dni** od zadnjega uspešnega preverjanja.
- Po tem obdobju (in če še vedno ni interneta) se aplikacija blokira.

---

## Monetization scaffold (pripravljeno, ni v uporabi)

- `betoncheck/licensing/` vsebuje scaffold (interface + free/server provider), da kasneje dodaš licenčni server z minimalnimi spremembami.
- `server_future/` vsebuje FastAPI skeleton, ki ga lahko nadgradiš v poln licenčni server.
- Default način je FREE. Kasneje (monetizacija) boš lahko uporabil:
  - `BETONCHECK_MODE=paid`
  - `BETONCHECK_LICENSE_SERVER_URL=http://127.0.0.1:8000`
