# Licenčni sistem BetonChecka

Ena veljavna licenca odpre celoten BetonCheck. Vrsta licence določa evidenco in čas veljavnosti. Izdati je mogoče brezplačno, preizkusno, komercialno ali trajno licenco. Privzeta omejitev je ena naprava.

## Aktivacija in uporaba

1. V BetonCheckAdmin odprite **Nova licenca**. Vnesite imetnika, e-pošto, vrsto, obdobje veljavnosti in dovoljeno število naprav. Po izdaji je ključ v odložišču.
2. V BetonCheck v okno **Aktivacija BetonChecka** prilepite ključ in kliknite **Aktiviraj**. Glavno okno in izbrani projekt se odpreta po uspešni aktivaciji in preverjanju posodobitev.
3. V **O programu → Licenca** so imetnik, vrsta, veljavnost, zadnje preverjanje, aktivacija in zakrit ključ. Tam so tudi ponovni pregled, menjava ključa in sprostitev naprave. Po uspešni sprostitvi se vrne aktivacijsko okno. Prost sedež je mogoče uporabiti na drugi napravi.
4. V BetonCheckAdmin lahko podaljšate veljavnost, spremenite status, ponastavite posamezno napravo, pregledate zgodovino in izvozite filtrirano evidenco v CSV. Preklic je trajen. Pri licenci s pretečenim datumom posodobite konec veljavnosti. CSV ne vsebuje celotnih ključev.

## Zagon in uporaba brez povezave

Zagonsko okno prikazuje dejanske korake. Spletna preverjanja tečejo zunaj grafične niti. Primarna instanca sprejme datoteke iz drugih zagonov tudi med aktivacijo. Ko je program že odprt, dodaten projekt uporabi obstoječo instanco.

Odjemalec preveri licenco pri vsakem zagonu ter približno vsakih 15 minut med uporabo. Ponovno preverjanje je mogoče sprožiti tudi ročno. Ob nedosegljivem strežniku odjemalec do 24 ur od zadnjega uspešnega preverjanja sprejme podpisano lokalno potrdilo, največ do izteka licence. Prva aktivacija zahteva spletno povezavo. Znani preklic, deaktivacija ali ponastavitev naprave blokira kasnejšo uporabo istega lokalnega potrdila brez povezave. Odjemalec brez povezave za nov preklic izve najpozneje ob izteku potrdila. Ločena politika posodobitev lahko zahteva internet ali novejšo različico tudi ob veljavni licenci.

## Arhitektura in postavitev

- Javni repozitorij BetonCheck vsebuje odjemalca in preverjanje digitalnega podpisa. Zasebni BetonCheckAdmin vsebuje administratorski vmesnik, strežnik FastAPI, evidenco SQLite, orodje za generiranje ključev ter migracijo. API za posodobitve ostaja ločen.
- Strežnik podpisuje potrdila z Ed25519. V njih so čas preverjanja, obdobje veljavnosti, psevdonim naprave, ID licence in ID aktivacije. Na Windows psevdonim izhaja iz zgoščene vrednosti sistemskega MachineGuid. Administrator vidi psevdonim, ne izvirnega identifikatorja. Klonirane namestitve Windows naj imajo različne sistemske identifikatorje.
- Sedeži se dodeljujejo transakcijsko, tudi ob sočasni aktivaciji. Celotni licenčni ključi so na strežniku šifrirani. Za iskanje se uporablja HMAC; razkritje ključa prek administratorskega API-ja se zabeleži. Odjemalec zapiše samo podpisano potrdilo z zakritim ključem v uporabniško mapo BetonCheck, z atomskim zapisom.
- Produkcijski odjemalec uporablja naslov HTTPS in vgrajeni javni ključ iz `betoncheck/licensing/deployment.json`. Ta datoteka vsebuje le `origin` in `ed25519_public_key`; pripravi jo ukaz za postavitev v zasebnem repozitoriju. Testni izvorni zagon sprejme `BETONCHECK_LICENSE_SERVER_URL` in `BETONCHECK_LICENSE_PUBLIC_KEY` tudi iz okolja, kadar namestitvena datoteka ni prisotna. HTTP je dovoljen samo na loopbacku. Če nastavitve manjkajo, uporabniški program prikaže razlog in ostane v aktivaciji.
- Pri produkcijski objavi določite skrbnika gostovanja, domeno HTTPS z veljavnim certifikatom, varnostne kopije SQLite in ločeno hrambo podpisnega ključa, ključa za šifriranje in skrbniškega žetona. Omejite dostop do administratorskih poti, omejite zahteve ter v dnevnikih izključite glavo Authorization in telesa zahtev. Konfiguracija odjemalca vsebuje samo javne podatke.
- Lokalna zaščita pred spremembo ure zazna vračanje časa pred zadnjo podpisano kontrolo ali poznejši lokalni pregled. Lokalni administrator lahko spreminja izvršno okolje ali obnavlja stare kopije. Licenca brez povezave zato ne zagotavlja takojšnjega preklica ali zaščite pred lokalnim posegom.

## API v1

| Metoda in pot | Namen |
|---|---|
| `POST /api/v1/license/activate` | `key` in `device`; vrne podpisano `lease`. |
| `POST /api/v1/license/validate` | `lease` in `device`; vrne sveže potrdilo. |
| `POST /api/v1/license/deactivate` | `lease` in `device`; sprosti aktivacijo. |
| `GET`, `POST /api/v1/admin/licenses` | Evidenca oziroma izdaja. |
| `GET`, `PUT /api/v1/admin/licenses/{id}` | Podrobnosti oziroma sprememba metapodatkov in statusa. |
| `POST /api/v1/admin/licenses/{id}/reveal` | Razkrije ključ s sledjo v dnevniku. |
| `POST /api/v1/admin/licenses/{id}/devices/{activation}/reset` | Ponastavitev naprave ali stare vezave prek oznake `legacy`. |

`lease` vsebuje Base64 polji `payload` (bajti podpisanega UTF-8 JSON-a) in `signature`. Napake z avtorizacijo in napravo imajo strojno berljivo polje `status`, med drugim `expired`, `revoked`, `other_device`, `invalid_key` in `device_reset`. Skrbniške poti zahtevajo `Authorization: Bearer …`. Uporabniške poti ne potrebujejo skrbniškega žetona.

## Migracija in zamenjava starih ključev

Stari lokalni Excelov zaganjalnik je prenesel celotno podpisano evidenco licenc in lokalno hranil nešifriran uporabniški ključ. V pregledanih zgodovinah so še zapisi s starimi zasebnimi ključi in licenčno evidenco. Ti se ne zaupajo novemu sistemu. Skrbnik mora oceniti izpostavljenost, starim ključem ukiniti zaupanje in po potrebi zamenjati ključe ter izdati novo podpisane pakete starega zaganjalnika. Zgodovina Git ni bila prepisana.

Pred dejanskim uvozom potrdite seznam upravičenih uporabnikov in prehod z modulskih pravic na celoten program. Na kopiji arhivske evidence zaženite suhi pregled iz zasebnega repozitorija. Uvoz zahteva izrecno potrditev in varnostno kopijo trenutne zbirke. Ohrani imetnika, status in lokalni dan veljavnosti; neznane datume označi v opombah. Staro vezavo, ki je ni mogoče varno preslikati v novi format naprave, ohrani kot rezervacijo do administratorske ponastavitve. Za ključ, ki je bil shranjen v zgodovini, priporočeni postopek pomeni izdajo novega ključa, preden je evidenca uporabna v produkciji.

## Preverjanje in odprti koraki

- 102 regresijska testa v odjemalski veji in pet testov API-ja ter migracije v administratorski veji. Pokriti so potek, podaljšanje, preklic, napačen ključ, sočasna aktivacija, druga naprava, ponastavitev, neveljaven podpis, izpad API-ja, obnovitev lokalnega potrdila ter testni uvoz z varnostno kopijo.
- Namizni preizkus v Windows je uporabil dejanski lokalni API. BetonCheckAdmin je izdal ločeno testno licenco, BetonCheck jo je aktiviral, odprl dva dokumenta v isti instanci in naložil vseh 22 modulov. Po izklopu testnega API-ja je zagon prek povezave datotek v Windows uporabil veljavno predpomnjeno potrdilo in odprl izbrano datoteko `.bck`.
- Izveden je bil suhi pregled lokalnih evidenc in preverjen podpis enega lokalnega arhiva s pripadajočim starim javnim ključem. Dejanske uporabniške licence in njihova vezava se niso spreminjale. Produkcijski javni naslov API-ja, namestitev produkcijske izdaje in upravljavec gostovanja še niso potrjeni.
