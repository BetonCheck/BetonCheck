# Licenčni sistem BetonChecka

Ena veljavna licenca odpre celoten BetonCheck. Vrsta licence določa evidenco in čas veljavnosti. Skrbnik lahko izda sedemdnevno demo licenco, enoletno študentsko, mesečno ali letno komercialno oziroma stalno licenco. Starejša potrdila ohranijo vrsto in veljavnost. Privzeta omejitev je ena naprava.

## Aktivacija in uporaba

1. V BetonCheckAdmin odprite **Nova licenca**. Vnesite imetnika, e-pošto, vrsto in začetek veljavnosti. Ključ po izdaji kopirajte v podrobnostih licence.
2. V BetonCheck v okno **Aktivacija BetonChecka** prilepite ključ in kliknite **Aktiviraj**. Glavno okno in izbrani projekt se odpreta po uspešni aktivaciji in preverjanju posodobitev.
3. V **O programu → Licenca** so imetnik, vrsta, veljavnost, zadnje preverjanje, aktivacija in zakrit ključ. Tam so tudi ponovni pregled, menjava ključa in sprostitev naprave. Po uspešni sprostitvi se vrne aktivacijsko okno. Prost sedež je mogoče uporabiti na drugi napravi.
4. V BetonCheckAdmin lahko podaljšate veljavnost, spremenite status, ponastavite posamezno napravo, pregledate zgodovino in izvozite filtrirano evidenco v CSV. Preklic je trajen. Pri licenci s pretečenim datumom posodobite konec veljavnosti. CSV ne vsebuje celotnih ključev.

Če je med delom potrebna ponovna aktivacija, izberite **Shrani odprte projekte** v aktivacijskem oknu. BetonCheck zapiše neshranjene spremembe z obstoječo zaščito pred prepisom. Ob napaki prikaže projekt in sporočilo shranjevanja. Po uspešni aktivaciji obnovi tudi prej vidna ločena projektna okna.

## Zagon in uporaba brez povezave

Zagonsko okno prikazuje dejanske korake. Spletna preverjanja tečejo zunaj grafične niti. Primarna instanca sprejme datoteke iz drugih zagonov tudi med aktivacijo. Ko je program že odprt, dodaten projekt uporabi obstoječo instanco.

Odjemalec preveri licenco pri vsakem zagonu ter približno vsakih 15 minut med uporabo. Ponovno preverjanje je mogoče sprožiti tudi ročno. Strežnik v podpisanem potrdilu določi čas uporabe brez povezave od nič do sedem dni, največ do izteka licence. Nič zahteva uspešno spletno preverjanje ob vsakem zagonu. Prva aktivacija zahteva spletno povezavo. Znana začasna blokada, razveljavitev, deaktivacija ali ponastavitev naprave blokira kasnejšo uporabo istega lokalnega potrdila brez povezave. Odjemalec brez povezave za nov preklic izve najpozneje ob izteku potrdila. Ločena politika posodobitev lahko zahteva internet ali novejšo različico tudi ob veljavni licenci.

## Arhitektura in postavitev

- Repozitorij BetonCheck vsebuje odjemalca in preverjanje digitalnega podpisa. Produkcijski vir je obstoječa baza spletnega [portala BetonCheck](https://betoncheck.bolt.host/admin/login). Strežniške funkcije in spletni vmesnik so v [BetonCheck/BCAdmin](https://github.com/BetonCheck/BCAdmin/tree/fix/admin-dashboard-legacy-data).
- Strežnik podpisuje potrdila z Ed25519. V njih so čas preverjanja, obdobje veljavnosti, psevdonim naprave, ID licence in ID aktivacije. Na Windows psevdonim izhaja iz zgoščene vrednosti sistemskega MachineGuid. Administrator vidi psevdonim, ne izvirnega identifikatorja. Klonirane namestitve Windows naj imajo različne sistemske identifikatorje.
- Licenčni račun mora dodeliti sedeže transakcijsko, tudi ob sočasni aktivaciji. Odjemalec v uporabniško mapo BetonCheck atomsko zapiše podpisano potrdilo z zakritim ključem. Na Windows vsebino dodatno šifrira DPAPI v kontekstu trenutnega uporabnika.
- Namizni odjemalec uporablja produkcijski API HTTPS na obstoječem Boltu in zaupanja vreden javni ključ iz `betoncheck/licensing/deployment.json`. Ob manjkajoči konfiguraciji ostane v aktivacijskem oknu. Regresijski testi uporabljajo nadomestne odgovore in preskusne podpise.
- Pred spremembo produkcijskih tabel izdelajte kopijo obstoječe spletne evidence in preizkusite migracijo v ločenem okolju. Produkcijski podpisni ključ sodi v strežniške Secrets. Omejite dostop do administratorskih poti in hitrost zahtev. V dnevnikih izključite avtorizacijske glave, ključe in telesa zahtev.
- Lokalna zaščita pred spremembo ure zazna vračanje časa pred zadnjo podpisano kontrolo ali poznejši lokalni pregled. Lokalni administrator lahko spreminja izvršno okolje ali obnavlja stare kopije. Licenca brez povezave zato ne zagotavlja takojšnjega preklica ali zaščite pred lokalnim posegom.

## Protokol odjemalca v1

Produkcijski Bolt uporablja pot `/functions/v1/betoncheck-v1/license` na `https://mtgcxtkmnodwdhcnmoee.supabase.co`. Namestitveni paket vsebuje pripeti javni ključ, ki se mora ujemati s produkcijskim podpisovalcem.

| Metoda in dejanje | Namen |
|---|---|
| POST activate | Pošlje ključ in psevdonim naprave. Strežnik vrne podpisano potrdilo. |
| POST validate | Pošlje potrdilo in psevdonim naprave. Strežnik vrne obnovljeno potrdilo ali razlog zavrnitve. |
| POST deactivate | Pošlje potrdilo in psevdonim naprave ter sprosti aktivacijo. |

Podpisano potrdilo vsebuje polji Base64 payload in signature. Trenutni odjemalec z oznako status_format 2 zahteva ločen status za začasno blokado. Starejši odjemalec v tem primeru še vedno prejme izrecno zavrnitev z obstoječo oznako revoked. Portal uporablja svojo skrbniško prijavo in funkcijo license-admin. Namizni odjemalec ne potrebuje skrbniške seje.

## Migracija in zamenjava starih ključev

Stari lokalni Excelov zaganjalnik je prenesel celotno podpisano evidenco licenc in lokalno hranil nešifriran uporabniški ključ. V pregledanih zgodovinah so še zapisi s starimi zasebnimi ključi in licenčno evidenco. Ti se ne zaupajo novemu sistemu. Skrbnik mora oceniti izpostavljenost, starim ključem ukiniti zaupanje in po potrebi zamenjati ključe ter izdati novo podpisane pakete starega zaganjalnika. Zgodovina Git ni bila prepisana.

Pred dejanskim uvozom potrdite seznam upravičenih uporabnikov in prehod z modulskih pravic na celoten program. Na kopiji arhivske evidence zaženite suhi pregled iz zasebnega repozitorija. Uvoz zahteva izrecno potrditev in varnostno kopijo trenutne zbirke. Ohrani imetnika, status in lokalni dan veljavnosti; neznane datume označi v opombah. Staro vezavo, ki je ni mogoče varno preslikati v novi format naprave, ohrani kot rezervacijo do administratorske ponastavitve. Za ključ, ki je bil shranjen v zgodovini, priporočeni postopek pomeni izdajo novega ključa, preden je evidenca uporabna v produkciji.

## Preverjanje in izdelava izdaje

Odjemalski regresijski testi preverjajo veljavnost podpisov, zaščito in obnovitev lokalnega potrdila, časovno okno za delo brez povezave, potek in preklic ter odziv na napake. Strežniške transakcije za ponastavitev naprave in zamenjavo ključa se preverjajo z izmišljenimi podatki v repozitoriju BCAdmin.

V repozitoriju **BetonCheck/BetonCheck → Settings → Secrets and variables → Actions → Variables** nastavi:

| Spremenljivka | Vrednost |
|---|---|
| `BCK_RELEASE_PUBLIC_KEY` | Base64 surovega 32-bajtnega javnega ključa obstoječega produkcijskega para Ed25519 iz zaupanja vredne shrambe. |
| `BCK_RELEASE_VERSION_URL` | `https://mtgcxtkmnodwdhcnmoee.supabase.co/functions/v1/storefront/version` |

Gradnja primerja javni ključ s [produkcijskim healthz](https://mtgcxtkmnodwdhcnmoee.supabase.co/functions/v1/betoncheck-v1/healthz). Bolt pred uspešnim odgovorom preveri ujemanje zasebnega in javnega ključa s podpisom vzorčnega sporočila. Gradnja nato vključi javni ključ v `deployment.json` v namestitvenem paketu. Ključ je za preverjanje licenčnih potrdil Ed25519. Datoteka SHA-256 preverja celovitost ZIP-a. Objava uporablja vgrajeni `GITHUB_TOKEN` z dovoljenjem `contents: write` v koraku objave.

1. Posodobi `APP_VERSION` v `betoncheck/versioning.py` in spremembo vključi v privzeto vejo. Ročni zagon workflowa **BetonCheck Windows release** pripravi preizkusni artefakt.
2. Za javno izdajo na potrjenem commitu privzete veje ustvari oznako `vX.Y.Z`, ki se ujema z `APP_VERSION`, in jo potisni na GitHub. Workflow zgradi `BetonCheck-X.Y.Z-windows-x64.zip`, preveri SHA-256, objavi oba artefakta v GitHub Releases in preveri odziv Bolta. Če odpove nalaganje, preveri morebiten osnutek iste izdaje in njegove artefakte pred ponovitvijo. Če odpove samo zadnji pregled Bolta, je GitHub Release že javna.
3. Bolt bere izdaje iz GitHub Releases in vrne JSON s poljema `latest_version` in `min_required_version`. Ločena datoteka `version.json` za ta tok ni potrebna. Namizni program prek HTTPS preveri različici ter ob nedosegljivi politiki uporabi obstoječi časovno omejeni predpomnilnik.

Izvorni razvoj brez datoteke deployment.json ne zahteva lokalnega strežnika. `build/install_windows.ps1` podpira namestitev v ločeno mapo z možnostma `-InstallDirectory` in `-SkipAssociation`.

### Obnovitev ali prva vzpostavitev podpisnega para

Najprej v skrbniškem trezorju ali odobreni varnostni kopiji poišči obstoječi produkcijski par. Njegov javni ključ preveri z uspešnim odgovorom obstoječega podpisovalca. Če nobena izdaja in nobeno licenčno potrdilo še nista uporabljala produkcijskega para, lahko skrbnik prvi par pripravi brez povezave, v zaščiteni mapi zunaj repozitorija. OpenSSL ob prvem ukazu zahteva geslo za šifrirani zasebni ključ. Zadnji ukaz izpiše samo javno vrednost za GitHub Variables.

```text
openssl genpkey -algorithm ED25519 -aes-256-cbc -out bck-ed25519-encrypted.pem
openssl pkey -in bck-ed25519-encrypted.pem -pubout -out bck-ed25519-public.pem
python -c "import base64; from pathlib import Path; from cryptography.hazmat.primitives.serialization import load_pem_public_key; print(base64.b64encode(load_pem_public_key(Path('bck-ed25519-public.pem').read_bytes()).public_bytes_raw()).decode())"
```

Šifrirani zasebni ključ in geslo hrani v odobrenem trezorju. Vnos prvega ključa v Bolt je ločen skrbniški postopek. Če je bil produkcijski par že uporabljen in ga ni mogoče obnoviti, je pred rotacijo potrebna odločitev o prehodu obstoječih potrdil in namestitev.

[Postopek objave in obnovitve podpisovanja](https://github.com/BetonCheck/BCAdmin/blob/fix/admin-dashboard-legacy-data/docs/WEB_DEPLOYMENT.md)
