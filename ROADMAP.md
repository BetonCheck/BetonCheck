# Načrt razvoja

V izvedbi 11. decembra 2026 · namizna aktivacija povezuje spletni cenik in podporo ter omogoča varno shranjevanje odprtih projektov ob poteku. V Boltu je pripravljen zaščiten testni zajem PayPal. Do spletne prodaje ostajajo povezava naročila z licenco, transakcijska pošta, objava in preizkus nameščene izdaje.

Zaključeno v ciklu 7 · odpravljeni R01–R03, obravnavan R04 in poenoteni zavihki. Preizkusi prenosa oken pri različnem fizičnem DPI ostajajo odprti.

Zaključeno v ciklu 8 · opozorila vodijo do formul, vnosov in pripadajočih skic. V PDF-ju sta skica in diagram N–M neodvisna. Gumb **+** je usklajen z vrstico zavihkov.

Zaključeno v ciklih 9–10 · običajni zagon brez nastavljene spletne politike, prijem robov oken, enoten izbor projektne mape in ohranjanje pogleda pri spremembi širine. Izmerjen je predogled s 100 elementi.

Zaključeno v ciklih 11–12 · neposredni levi klik gumba **+**, meni ob desnem kliku, namizni pregled 22 modulov, predogled PDF v ozadju ter ohranjanje izbire v urejevalniku poročila.

Zaključeno v ciklu 13 · končni izvoz PDF v ozadju in en izvoz na posamezno ciljno pot.

Zaključeno v ciklu 14 · projektna mapa **Poročila** z zaščito pred prepisom, kompaktni obrazci in skupna zasnova tehničnih poročil z naslovnico in kazalom.

Zaključeno v ciklu 15 · projektni in lokalni kontekstni ukazi, kopiranje kontrol, obnova shranjene seje, izmenjava rezultatov z Excelom ter prelomi in slike posameznega poglavja PDF.

Zaključeno v ciklu 16 · prilagodljiva širina skice in rezultatov, celoširinski prikaz, prelamljanje nazivov in ohranjanje ročnih širin panelov ter stolpcev.

Zaključeno v ciklu 17 · skupni tipografski slog PDF, zanesljivo vstavljanje numeričnih vrednosti pri izbranih formulah, tabele in oštevilčene vektorske slike. Nespremenjene ostajajo ravni, vrstni red in izbor vsebine v urejevalniku.

Zaključeno v ciklih 18–19 · več avtorjev, datoteka `.bck`, samodejno shranjevanje, obnova varnostnih kopij, neodvisna kopija projekta, prenos projektne mape ter odpiranje prek Windows v obstoječi instanci.

Zaključeno v testnem okolju v ciklu 20 · enotna licenca, zagonsko in aktivacijsko okno, licenčni API, upravljanje naprav v BetonCheckAdmin in priprava migracije. Pred distribucijo sta potrebni produkcijska postavitev in preveritev pakirane izdaje.

| Prioriteta | Naslednja naloga | Merilo zaključka |
|---|---|---|
| 1 | Preveriti delovno okolje na fizičnih monitorjih z različnim DPI | Odpiranje, odklop zaslona in prenos glavnega ter ločenega okna med monitorjema. Dialogi ostanejo dosegljivi, položaj pa se po ponovnem zagonu obnovi. |
| 2 | Izboljšati urejanje skice in rezultatov | V kompaktnem načinu ostanejo dostopni kota, armatura, izračun in grafi. Ohranijo se povezave opozoril z vnosom, formulo in območjem skice. |
| 3 | Razširiti grafično urejanje vzdolžne in prečne armature | Razporeditev je sledljiva v vnosih, skici in poročilu. Dodatne računske metode imajo ločene referenčne primere in preskuse. |
| 4 | Uvesti paketno urejanje variant | Paketni vnos ima predogled, enote, validacijo in eno razveljavitev. |
| 5 | Preveriti namestitev in prenos projekta na dveh nosilcih | Pakirani EXE prevzame končnico v ločenem Windows profilu. Uporabniški prenos na drug nosilec ohrani priloge, poročila in varnostne kopije. |

Pri izboljšavah vmesnika uporabi obstoječe računske rezultate kot regresijsko osnovo. Za nove metode najprej določi področje veljavnosti in preveri ustrezne standarde.
