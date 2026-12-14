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

- Javni repozitorij BetonCheck vsebuje odjemalca in preverjanje digitalnega podpisa. Produkcijski vir je obstoječa baza spletnega [portala BetonCheck](https://betoncheck.bolt.host/admin/login). Zasebni repozitorij BetonCheckAdmin ohranja starejša orodja, preskusni strežnik in lokalni testni vmesnik. Njegov običajni zagon odpre spletni portal. API za posodobitve ostaja ločen.
- Strežnik podpisuje potrdila z Ed25519. V njih so čas preverjanja, obdobje veljavnosti, psevdonim naprave, ID licence in ID aktivacije. Na Windows psevdonim izhaja iz zgoščene vrednosti sistemskega MachineGuid. Administrator vidi psevdonim, ne izvirnega identifikatorja. Klonirane namestitve Windows naj imajo različne sistemske identifikatorje.
- Licenčni račun mora dodeliti sedeže transakcijsko, tudi ob sočasni aktivaciji. Odjemalec v uporabniško mapo BetonCheck atomsko zapiše podpisano potrdilo z zakritim ključem. Na Windows vsebino dodatno šifrira DPAPI v kontekstu trenutnega uporabnika.
- Produkcijski odjemalec uporablja HTTPS in vgrajeni javni ključ iz `betoncheck/licensing/deployment.json`. Javna polja so `origin`, `ed25519_public_key` in izbirno `api_prefix`. Testni izvorni zagon sprejme `BETONCHECK_LICENSE_SERVER_URL` in `BETONCHECK_LICENSE_PUBLIC_KEY` iz okolja, kadar namestitvena datoteka ni prisotna. HTTP je dovoljen samo za lokalne regresije. Če nastavitve manjkajo, uporabniški program prikaže razlog in ostane v aktivaciji.
- Pred spremembo produkcijskih tabel izdelajte kopijo obstoječe spletne evidence in preizkusite migracijo v ločenem okolju. Produkcijski podpisni ključ sodi v strežniške Secrets. Omejite dostop do administratorskih poti in hitrost zahtev. V dnevnikih izključite avtorizacijske glave, ključe in telesa zahtev.
- Lokalna zaščita pred spremembo ure zazna vračanje časa pred zadnjo podpisano kontrolo ali poznejši lokalni pregled. Lokalni administrator lahko spreminja izvršno okolje ali obnavlja stare kopije. Licenca brez povezave zato ne zagotavlja takojšnjega preklica ali zaščite pred lokalnim posegom.

## Protokol odjemalca v1

Produkcijski Bolt uporablja pot /functions/v1/betoncheck-v1/license. Namestitveni paket potrebuje izrecno predpono API-ja in pripeti javni ključ, ki se ujema s produkcijskim podpisovalcem. Lokalni preskusni strežnik uporablja predpono /api/v1/license.

| Metoda in dejanje | Namen |
|---|---|
| POST activate | Pošlje ključ in psevdonim naprave. Strežnik vrne podpisano potrdilo. |
| POST validate | Pošlje potrdilo in psevdonim naprave. Strežnik vrne obnovljeno potrdilo ali razlog zavrnitve. |
| POST deactivate | Pošlje potrdilo in psevdonim naprave ter sprosti aktivacijo. |

Podpisano potrdilo vsebuje polji Base64 payload in signature. Trenutni odjemalec z oznako status_format 2 zahteva ločen status za začasno blokado. Starejši odjemalec v tem primeru še vedno prejme izrecno zavrnitev z obstoječo oznako revoked. Portal uporablja svojo skrbniško prijavo in funkcijo license-admin. Namizni odjemalec ne potrebuje skrbniške seje.

## Migracija in zamenjava starih ključev

Stari lokalni Excelov zaganjalnik je prenesel celotno podpisano evidenco licenc in lokalno hranil nešifriran uporabniški ključ. V pregledanih zgodovinah so še zapisi s starimi zasebnimi ključi in licenčno evidenco. Ti se ne zaupajo novemu sistemu. Skrbnik mora oceniti izpostavljenost, starim ključem ukiniti zaupanje in po potrebi zamenjati ključe ter izdati novo podpisane pakete starega zaganjalnika. Zgodovina Git ni bila prepisana.

Pred dejanskim uvozom potrdite seznam upravičenih uporabnikov in prehod z modulskih pravic na celoten program. Na kopiji arhivske evidence zaženite suhi pregled iz zasebnega repozitorija. Uvoz zahteva izrecno potrditev in varnostno kopijo trenutne zbirke. Ohrani imetnika, status in lokalni dan veljavnosti; neznane datume označi v opombah. Staro vezavo, ki je ni mogoče varno preslikati v novi format naprave, ohrani kot rezervacijo do administratorske ponastavitve. Za ključ, ki je bil shranjen v zgodovini, priporočeni postopek pomeni izdajo novega ključa, preden je evidenca uporabna v produkciji.

## Preverjanje in odprti koraki

- Regresijski testi so v odjemalskem in spletnem repozitoriju. Pokriti so potek, podaljšanje, preklic, napačen ključ, sočasna aktivacija, druga naprava, ponastavitev, neveljaven podpis, izpad API-ja, obnovitev lokalnega potrdila ter testni uvoz z varnostno kopijo.
- Namizni preizkus v Windows je uporabil dejanski lokalni API. BetonCheckAdmin je izdal ločeno testno licenco, BetonCheck jo je aktiviral, odprl dva dokumenta v isti instanci in naložil vseh 22 modulov. Po izklopu testnega API-ja je zagon prek povezave datotek v Windows uporabil veljavno predpomnjeno potrdilo in odprl izbrano datoteko `.bck`.
- Izveden je bil suhi pregled lokalnih evidenc in preverjen podpis enega lokalnega arhiva s pripadajočim starim javnim ključem. Dejanske uporabniške licence in njihova vezava se niso spreminjale. Produkcijski javni naslov API-ja, namestitev produkcijske izdaje in upravljavec gostovanja še niso potrjeni.
- Nameščeni `BetonCheck.exe` je v ločenem profilu sprejel testni ključ prek lokalnega HTTPS in odprl glavno okno. Neznana CA je bila zavrnjena. Objavljena domena `betoncheck.bolt.host` je pri preverjanju POST na `/api/v1/license/activate` vrnila 404 HTML. To še ni potrditev produkcijske integracije.
- Ponovni zagon nameščenega EXE je prek lokalnega HTTPS osvežil licenco, zaščitil lokalni predpomnilnik z DPAPI in odprl izbrani projekt. Celoten odjemalski regresijski nabor vsebuje 103 preizkuse. Spletna koda, SQL migracija in navodila za obstoječo Bolt Database so v [veji BetonCheckAdmin](https://github.com/BetonCheck/BetonCheckAdmin/tree/web/centralized-licensing). Migracija je bila preizkušena v ločeni zbirki, spletni paket se zgradi, dva testa Deno pa preverita podpis in skrbniške pravice. Pregledani popravek še potrebuje objavo in uspešen produkcijski preizkus.

Za pakiranje s PyInstallerjem uporabite `build/package_windows.ps1`. Produkcijska izdelava zahteva konfiguracijo oddaljenega HTTPS in produkcijski javni ključ. Z `-LoopbackTest` se izdela ločeni preizkusni EXE. `build/install_windows.ps1` podpira `-InstallDirectory` in `-SkipAssociation` za namestitev brez spreminjanja obstoječe povezave `.bck`.
