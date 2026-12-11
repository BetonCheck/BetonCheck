# Licenčni sistem BetonChecka

Ena veljavna licenca odpre celoten BetonCheck. Vrsta licence določa evidenco in čas veljavnosti. Izdati je mogoče brezplačno, preizkusno, komercialno ali trajno licenco. Privzeta omejitev je ena naprava.

## Aktivacija in uporaba

1. V BetonCheckAdmin odprite **Nova licenca**. Vnesite imetnika, e-pošto, vrsto, obdobje veljavnosti in dovoljeno število naprav. Po izdaji je ključ v odložišču.
2. V BetonCheck v okno **Aktivacija BetonChecka** prilepite ključ in kliknite **Aktiviraj**. Glavno okno in izbrani projekt se odpreta po uspešni aktivaciji in preverjanju posodobitev.
3. V **O programu → Licenca** so imetnik, vrsta, veljavnost, zadnje preverjanje, aktivacija in zakrit ključ. Tam so tudi ponovni pregled, menjava ključa in sprostitev naprave. Po uspešni sprostitvi se vrne aktivacijsko okno. Prost sedež je mogoče uporabiti na drugi napravi.
4. V BetonCheckAdmin lahko podaljšate veljavnost, spremenite status, ponastavite posamezno napravo, pregledate zgodovino in izvozite filtrirano evidenco v CSV. Preklic je trajen. Pri licenci s pretečenim datumom posodobite konec veljavnosti. CSV ne vsebuje celotnih ključev.

## Zagon in uporaba brez povezave

Zagonsko okno prikazuje dejanske korake. Spletna preverjanja tečejo zunaj grafične niti. Primarna instanca sprejme datoteke iz drugih zagonov tudi med aktivacijo. Ko je program že odprt, dodaten projekt uporabi obstoječo instanco.

Odjemalec preveri licenco pri vsakem zagonu ter približno vsakih 15 minut med uporabo. Ponovno preverjanje je mogoče sprožiti tudi ročno. Strežnik v podpisanem potrdilu določi čas uporabe brez povezave od nič do sedem dni, največ do izteka licence. Nič zahteva uspešno spletno preverjanje ob vsakem zagonu. Prva aktivacija zahteva spletno povezavo. Znani preklic, deaktivacija ali ponastavitev naprave blokira kasnejšo uporabo istega lokalnega potrdila brez povezave. Odjemalec brez povezave za nov preklic izve najpozneje ob izteku potrdila. Ločena politika posodobitev lahko zahteva internet ali novejšo različico tudi ob veljavni licenci.

## Arhitektura in postavitev

- Javni repozitorij BetonCheck vsebuje odjemalca in preverjanje digitalnega podpisa. Produkcijski vir je obstoječa baza spletnega [portala BetonCheck](https://betoncheck.bolt.host/admin/login). Zasebni repozitorij BetonCheckAdmin ohranja starejša orodja, preskusni strežnik in lokalni testni vmesnik. Njegov običajni zagon odpre spletni portal. API za posodobitve ostaja ločen.
- Strežnik podpisuje potrdila z Ed25519. V njih so čas preverjanja, obdobje veljavnosti, psevdonim naprave, ID licence in ID aktivacije. Na Windows psevdonim izhaja iz zgoščene vrednosti sistemskega MachineGuid. Administrator vidi psevdonim, ne izvirnega identifikatorja. Klonirane namestitve Windows naj imajo različne sistemske identifikatorje.
- Licenčni račun mora dodeliti sedeže transakcijsko, tudi ob sočasni aktivaciji. Odjemalec v uporabniško mapo BetonCheck atomsko zapiše podpisano potrdilo z zakritim ključem. Na Windows vsebino dodatno šifrira DPAPI v kontekstu trenutnega uporabnika.
- Produkcijski odjemalec uporablja HTTPS in vgrajeni javni ključ iz `betoncheck/licensing/deployment.json`. Javna polja so `origin`, `ed25519_public_key` in izbirno `api_prefix`. Testni izvorni zagon sprejme `BETONCHECK_LICENSE_SERVER_URL` in `BETONCHECK_LICENSE_PUBLIC_KEY` iz okolja, kadar namestitvena datoteka ni prisotna. HTTP je dovoljen samo za lokalne regresije. Če nastavitve manjkajo, uporabniški program prikaže razlog in ostane v aktivaciji.
- Pred spremembo produkcijskih tabel izdelajte kopijo obstoječe spletne evidence in preizkusite migracijo v ločenem okolju. Produkcijski podpisni ključ sodi v strežniške Secrets. Omejite dostop do administratorskih poti in hitrost zahtev. V dnevnikih izključite avtorizacijske glave, ključe in telesa zahtev.
- Lokalna zaščita pred spremembo ure zazna vračanje časa pred zadnjo podpisano kontrolo ali poznejši lokalni pregled. Lokalni administrator lahko spreminja izvršno okolje ali obnavlja stare kopije. Licenca brez povezave zato ne zagotavlja takojšnjega preklica ali zaščite pred lokalnim posegom.

## Protokol odjemalca v1

Spodnja tabela je pogodba odjemalca. Obstoječa Bolt Database je že povezana s portalom. Na dejanskem naslovu `https://mtgcxtkmnodwdhcnmoee.supabase.co` in predponi `/functions/v1/betoncheck-v1/license` sta bila preverjena odziv JSON za neveljaven ključ in zdravstveni pregled. Trenutna javna Edge Function še ni pregledana različica iz veje s spletnimi popravki. Nastavitev tega naslova in novega javnega ključa v uporabniški izdaji sledi šele po namestitvenem preskusu s spletno izdano licenco.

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
- Nameščeni `BetonCheck.exe` je v ločenem profilu sprejel testni ključ prek lokalnega HTTPS in odprl glavno okno. Neznana CA je bila zavrnjena. Objavljena domena `betoncheck.bolt.host` je pri preverjanju POST na `/api/v1/license/activate` vrnila 404 HTML. To še ni potrditev produkcijske integracije.
- Ponovni zagon nameščenega EXE je prek lokalnega HTTPS osvežil licenco, zaščitil lokalni predpomnilnik z DPAPI in odprl izbrani projekt. Celoten odjemalski regresijski nabor vsebuje 103 preizkuse. Spletna koda, SQL migracija in navodila za obstoječo Bolt Database so v [veji BetonCheckAdmin](https://github.com/BetonCheck/BetonCheckAdmin/tree/web/centralized-licensing). Migracija je bila preizkušena v ločeni zbirki, spletni paket se zgradi, dva testa Deno pa preverita podpis in skrbniške pravice. Pregledani popravek še potrebuje objavo in uspešen produkcijski preizkus.

Za pakiranje s PyInstallerjem uporabite `build/package_windows.ps1`. Produkcijska izdelava zahteva konfiguracijo oddaljenega HTTPS in produkcijski javni ključ. Z `-LoopbackTest` se izdela ločeni preizkusni EXE. `build/install_windows.ps1` podpira `-InstallDirectory` in `-SkipAssociation` za namestitev brez spreminjanja obstoječe povezave `.bck`.

## Ločena namestitev za test Stripe

V sveži kopiji repozitorija nastavi `betoncheck/licensing/deployment.json` z javnim HTTPS naslovom iste Bolt Database, predpono `/functions/v1/betoncheck-v1/sandbox/license`, ločenim javnim ključem Ed25519 in `"sandbox_build": true`. Za Windows uporabi `build/package_windows.ps1 -SandboxTest`. Nastane `BetonCheckSandbox.exe` z lastnim profilom `BetonCheckSandbox`. Namestitveni skript ga privzeto doda v ločeno mapo in ne registrira datotek `.bck`. Produkcijski distribucijski paket zavrne testno predpono. Lokalne regresije lahko uporabijo še `-LoopbackTest` z namenskim testnim CA.
