# Razvojni dnevnik

## 14. december 2026 · ločitev namiznega okolja in Bolta

- Namizni zagon uporablja samo produkcijski Bolt HTTPS za licenciranje. Ohranja pripeti javni ključ, preverjanje potrdila, DPAPI in obstoječa pravila uporabe brez povezave. Gradnja Windows izdaje zahteva delujoč podpisovalec in ujemanje pripetega javnega ključa.
- Lokalna spletna mapa, pregledni checkout in razvojni prototip licenčnega strežnika so v preverjenem arhivu zunaj aktivnega projekta. Izvorni namizni zagon je po selitvi dosegel aktivacijsko okno in vseh 107 regresijskih testov namiznega programa je uspelo. Spletna gradnja in izolirani transakcijski preizkusi licenc so uspeli.
- Produkcijski `license-admin`, `vault-import` in `storefront/manage` so brez prijave vrnili HTTP 401. Produkcijski licenčni API vrača `503 signing_unavailable`; Bolt obe podpisni spremenljivki Ed25519 označuje kot manjkajoči. Produkcijsko aktivacijo in namestitveno izdajo je zato treba potrditi po obnovitvi istega para. Javni cenik je prazen in katalog izdaj vrača HTTP 503. Objavljene strežniške funkcije in podatkovna zbirka v tej iteraciji niso bile posodobljene.


## 14. december 2026 · Uskladitev stanj licence

- Namizni odjemalec prikaže oznako licenčnega paketa iz podpisanega potrdila in razlikuje začasno blokado od trajne razveljavitve. Znana blokada prekine tudi uporabo predpomnjenega potrdila brez povezave, dokler je znova ne potrdi strežnik.
- Preverjenih je bilo 106 lokalnih regresijskih testov. Produkcijski preizkus nameščene izdaje čaka na spletno objavo in obnovljeno podpisovanje.

## 11. december 2026 · Nakup licence brez uporabniškega računa

- Aktivacija ponuja spletni povezavi za demo in nakup ter kontaktni naslov podpore. Pogled veljavne licence prikaže preostale dni in omogoča prehod na spletno podaljšanje.
- Če licenca med delom zahteva ponovno aktivacijo, se skrijejo glavno in ločena projektna okna. Gumb **Shrani odprte projekte** shrani neshranjene spremembe prek obstoječega shranjevanja in prikaže morebitne napake. Po uspešni aktivaciji se vidna ločena okna obnovijo.
- Ciljni preizkus licenc je uspešno izvedel osem testov. Preizkus vključuje potek licence, shranjevanje iz aktivacijskega okna in vrnitev ločenega projektnega okna.
- Spletna veja vsebuje migracijo in zaščiten PayPal Sandbox tok za evidentiranje enkratnega testnega plačila. Lokalne regresije so preverile zavrnitev napačnega zneska in podpisa ter enkratni zapis zajema. Dejanski PayPal Sandbox, pošta in aktivacija iz nameščene izdaje še čakajo na objavo in povezavo podatkov.

## 7. december 2026

### Cikel 1 · Svetla vizualna identiteta

- Odstranjen je preklop teme. Stare nastavitve temnega načina se ob zagonu prezrejo.
- Skupna paleta povezuje vmesnik, ikone, skice in interakcijske diagrame. Slog napake v polju na skici uporablja isti mehanizem kot obrazci.
- Po spremembi je uspelo vseh tedanjih 40 regresijskih testov.

### Cikel 2 · Prilagodljiva postavitev

- Projektna orodna vrstica ima dostop do ukazov tudi pri omejeni širini. Na ozkem zaslonu se projektno kazalo privzeto umakne in ga je mogoče ponovno prikazati.
- Pri omejeni višini se ukaz za račun preseli ob izbiro elementa. Samodejni račun je dostopen v meniju elementa. Skica ima prilagodljivo orodno vrstico in po potrebi pomik.
- V urejevalniku poročila sta drevo in nastavitve samostojno dostopna tudi v ozkem oknu. Pri nizkem oknu je privzeti predogled cele strani.
- Nastavitve shranjujejo položaj in stanje glavnega okna ter širine kazala, lastnosti in panelov poročila. Če zaslon ni več na voljo, se okno prestavi na razpoložljivi zaslon. Glavno in ločeno projektno okno imata Qt-ročico za spreminjanje velikosti.

### Cikel 3 · Lokalizacija

- Slovenščina je privzeta. Jezik vmesnika se shrani in uporabi ob naslednjem zagonu, da med delom ni treba ponovno ustvariti odprtih projektnih oken.
- Prevedeni so glavno okolje, prikazana imena vseh 22 vrst kontrol, glavne komponente računskih strani in urejevalnik poročila. Katalog je v translations_en.py. Interni statusi, identifikatorji in podatki projekta ohranijo svoje vrednosti.
- Jezik PDF-ja je ločena nastavitev projekta. Prevedeni so naslovnica, pregled, standardni naslovi, skice in del strokovne vsebine. Nekatera obstoječa strokovna pojasnila, besedilni dodatki k enačbam in sporočila posameznih modulov še uporabljajo slovensko besedilo.

### Cikel 4 · Zanesljivost uporabniškega poteka

- Pregled kontrol upošteva izključitve na ravni posameznega elementa v poročilu.
- Predogled ponovno uporabi že pripravljen PDF pri nespremenjeni vsebini. Pri zamenjavi dokumenta se pogled ponovno poveže z dokumentom, da osveži prikaz strani.
- Dodani so testi za postavitev po odklopu zaslona, obnovitev nastavitev, filtre v angleškem vmesniku in angleški PDF pri slovenskem vmesniku. Celoten nabor vsebuje 45 testov.
- Pri preskusu postavitve je uspelo 60 kombinacij. V ločenih procesih Qt smo preverili šest ločljivosti od 1280 × 720 do 3840 × 2160, faktorje 100 %, 125 %, 150 %, 175 % in 200 % ter oba jezika. Fizični premik med monitorjema z različnim DPI ostaja v načrtu.

Računske enačbe in merila kontrol so enaki kot pred temi cikli.

### Cikel 5 · Strokovna lokalizacija

- Dopolnjeni so angleški prevodi vhodov, opisov, rezultatov, tabel, grafičnih oznak in računskih postopkov vseh 22 vrst kontrol. Prevedena so tudi sporočila validacije, zagona ter izvoza. Imena referenčnih datotek, matematične oznake in uporabniški podatki ohranijo zapis.
- Prevodi dinamičnih besedil se uporabljajo ob prikazu. Shranjeni rezultati, interni ključi in vrednosti ostanejo združljivi z obstoječimi projekti.
- Preverjen je standardni in podrobni izvoz vseh 22 vrst kontrol v obeh jezikih ter predogled poročila v jeziku, ki se razlikuje od jezika programa. Nabor ima 47 testov.
- Ponovljenih je bilo 60 simuliranih preizkusov postavitve v obeh jezikih. Premik preskusnega okna je uspel na obeh zaznanih monitorjih 1920 × 1200, ki oba uporabljata 100-odstotno povečavo.

### Cikel 6 · Takojšnji preklop jezika in zavihki

- Izbira jezika neposredno posodobi odprta okna in panele. Preklop ohrani vnos, izbiro, zgodovino razveljavitev, prikazani PDF in njegov jezik.
- Zavihki imajo jasnejše aktivno stanje. Projektno drevo, zavihki in knjižnica kontrol uporabljajo ikone za obliko prereza ali vrsto kontrole.
- Dodan je regresijski preizkus za preklop iz slovenščine v angleščino in nazaj na že odprtem projektu.

### Cikel 7 · Zanesljivost rezultata in zavihki

- **R01**. Stara kontrola plošče uporablja skupen izračun striga z osnovno vejo EC2 (6.6N), (6.9) oziroma (6.14) in absolutno vrednostjo prečne sile. Stari ključ in enote obrazca ostanejo berljivi. Dolžine `b_cm`, `h_cm`, `a_s_tension_cm`, `s_cm` ter novi `st_cm` se za izračun pomnožijo z 10, `Asl_cm2` s 100, sile ostanejo v kN. `theta_deg` se pretvori v cot θ, obseg je 1–2,5. Manjkajoči `st_cm` pomeni nepopolno kontrolo, dokazana prekoračitev pa se še vedno izpiše kot neuspeh. Pri ±750 kN je meja 711,3744 kN (105,43 %). Računska podlaga vključuje SIST EN 1992-1-1:2005/A101:2006 in predpostavko neprednapetega prereza. [Primeri EC2 JRC](https://publications.jrc.ec.europa.eu/repository/handle/JRC89037)
- **R02**. Rezultat vsebuje revizijo metode in zgoščeni vrednosti normaliziranih vhodov ter izračunanih vrednosti. Branje starega ali spremenjenega projekta pokaže potrebo po ponovnem izračunu. Prejšnje vrednosti so na voljo pod **Možnosti → Prejšnji rezultat …**. Test R02 pri spremembi 90 → 250 kNm po ponovnem računu dobi 163,87 % izkoriščenosti betona in 133,52 % izkoriščenosti meje razpok. Pri spremembi algoritma posodobi `METHOD_REVISIONS` v `core/calculation.py`.
- **R03/R04**. Vključene in izključene kontrole se presojajo z istimi kodami. Pri VEd = 100 kN se izpis ločeno odzove na izključitev poglavja ali elementa. Neznan modul ohrani zapis v projektu in dobi opozorilo v poročilu. Preverjeni so pregled, predogled in izvoz v slovenščini in angleščini.
- **Zavihki**. Skupni Qt slog poenoti tri ravni zavihkov na 32 logičnih pik. Skupni gumb za zapiranje v projektnih zavihkih rezervira štiri dodatne pike desnega odmika. Test preveri, da po preurejanju zavihkov križec še vedno zapre pravi zavihek.

### Cikel 8 · Neposreden pogled opozorila in izbor slik v poročilu

- Klik na status opozorila, merodajno vrstico ali status v pregledu projekta prikaže dejansko računsko zahtevo, mejo in pripadajoče korake. Obrazec in skica se osredotočita na povezan vnos oziroma območje prikaza. Pri kompaktni postavitvi sta na voljo gumba za vnos in skico. **Nazaj** obnovi prejšnji pogled tudi iz projektnega pregleda. Izračun je dosegljiv s tipkovnico. Kjer ni veljavne geometrije, program prikaže vhodno omejitev in omogoči popravek vnosa.
- **Vključi diagrame N–M** je ločena projektna nastavitev neodvisna od **Vključi skice elementov**. V standardnih in podrobnih poglavjih je mogoče izbrati obe, eno ali nobene. Povzetek ostaja brez slik. Starejši projekti brez nove nastavitve privzeto obdržijo vključene diagrame. Primerjali smo predogled in izvoženi PDF za 16 kombinacij obeh stikal, ravni in jezikov.
- Gumb **+** ima enako višino kot zavihki, simetrično ikono in isti vizualni slog normalnega, hover in pritisnjenega stanja. Pri polni vrstici prostor zanj rezervira Qt, da ostanejo puščice za pomikanje dostopne.

### Cikel 9 · Običajni zagon in robovi oken

- **R05**. Uspešen zagon običajne namestitve je neodvisen od prej nedosegljivega privzetega naslova. Upravljana namestitev še uporablja nastavljeni naslov in zadnjo veljavno politiko istega naslova največ 24 ur. Preizkusi pokrivajo HTTP 200 in 404, neveljaven odgovor, prekinjeno povezavo, zastarel predpomnilnik in obvezno posodobitev.
- Glavno in ločeno projektno okno uporabljata skupno 7 pik široko območje za prijem robov in vogalov. Avtomatizirani preizkusi pokrivajo kazalce, minimalne in maksimalne mere ter obnašanje pri povečanem oknu. Celotna matrika fizičnega vlečenja in odklopa monitorja ostaja odprta.

### Cikel 10 · Enoten izbor mape in ohranjanje prikaza

- Ukazi za odpiranje na začetnem zaslonu, v meniju **Datoteka** in pod **+** uporabljajo isti sistemski izbirnik mape. Preizkus pokriva odprtje dveh projektov, ponovno izbiro prvega z odprtim modulom in neshranjenimi podatki, preklic in mapo brez projekta.
- Prehod med kompaktnim in širokim pogledom ohrani diagram skice, povečavo in zadnji zavihek lastnosti. Ob vrnitvi v kompaktni pogled se skica znova prikaže, kadar je bila izbrana pred razširitvijo. Medtem opravljena izbira zavihka ima prednost.
- Meritve s 100 pravokotnimi prerezi s skicami. Prvi predogled je trajal 1,78 s pri 101 strani oziroma 2,73 s pri 252 straneh. Po izključitvi enega elementa je mediana treh ponovitev 1,72 s za standardni in 2,70 s za podrobni izpis. Ponovni prikaz brez spremembe je trajal 8–9 ms. Izris pri spremembi poteka v niti vmesnika in je naslednje ozko grlo.

### Cikel 11 · Projektni zavihek in pregled delovnih postopkov

- Levi klik gumba **+** odpre obstoječi dialog za nov projekt. Desni klik odpre meni za nov ali obstoječi projekt. Opis gumba je dvojezičen. Ponovna izbira mape ohrani že odprti zavihek in njegove vnose.
- V aplikaciji na Windows so bili preizkušeni dialog za nov projekt, več odprtih projektov, preklic zapiranja z neshranjenimi podatki, ponovna priključitev ločenega okna, preverjanje neveljavne širine in urejanje s skice. Izveden je bil privzeti račun v vseh 22 modulih. Ujemanje obsega predogleda in izvoza je bilo preverjeno v obeh jezikih. Ročni pregled vseh kombinacij redkih menijev, fizični odklop zaslona in prenos pri mešanem DPI ostajajo odprti.

### Cikel 12 · Odziven urejevalnik poročila

- Predogled se gradi v delovni niti iz kopije izbranega poročila. Urejevalnik v svoji niti objavi le zadnji zahtevani rezultat in zadrži stran ter povečavo. Zaprt urejevalnik zavrne pozni rezultat. PDF se gradi z istim izrisovalnikom kot izvoz, zaradi skupnih pisav pa so gradnje zaporedne.
- Izdelavo 252 strani za 100 elementov je spremljal periodični dogodek Qt. V končnem preizkusu je izdelava trajala 2,51 s, najdaljši izmerjeni razmik dogodkov vmesnika pa je bil 49 ms.
- Urejevalnik po osvežitvi ohrani razprta poglavja, izbor in položaj drevesa. Statusi v drevesu imajo isto preverjanje veljavnosti kot PDF. Potrditev uspešnega izvoza se prikaže v vrstici stanja. Morebitne napake izvoza še vedno dobijo jasno sporočilo. Računske metode ostajajo enake.

### Cikel 13 · Izvoz PDF v ozadju

- Izvoz po izbiri datoteke pripravi posnetek in zapiše PDF v delovni niti. Isto ciljno datoteko obdeluje največ en izvoz naenkrat. Posamezni projekt je med izdelavo mogoče zapreti. Zapiranje celotne aplikacije med izvozom dobi obvestilo v vrstici stanja, da lahko uporabnik počaka na atomski zapis.
- Preizkus pokriva podvojen izvoz na isto pot in dokončanje po zaprtju zavihka. Pri neuspešni zamenjavi ostane predhodna datoteka berljiva. Namizni preizkus izvoza v obeh jezikih primerja število strani s predogledom.

### Cikel 14 · Projektni izvoz in tehnična predloga poročila

- Izvoz PDF predlaga podmapo **Poročila** trenutnega projekta in jo po potrebi ustvari. Ime vsebuje oznako oziroma naziv in revizijo. Izbira druge mape je še vedno na voljo. Zaporedna pripona in objava brez zamenjave obstoječe datoteke ščitita tudi pri sočasnem zapisu.
- Računski obrazci imajo skupne omejitve širin, levi stolpec z opisi in ločene merske enote. Projektni podatki uporabljajo širine glede na vrsto vnosa ter prilagodljivo razporeditev odgovornih oseb in oznak. Pri vizualnem pregledu je bila popravljena odrezana oznaka dolgega naziva.
- Oblikovni pregled priloženega PZI-vzorca je zajel naslovnico, kazalo, glavo, navedbo podlag, enačbe in grafične prikaze. Skupni izrisovalnik uporablja ločeno naslovnico, povezano kazalo s stranmi, hierarhično številčenje, konvencije in podlage po modulu, poravnane tabele, oblikovane enačbe in napise pod vektorskimi slikami. Povzetek ostane strnjen. Standardna raven prikaže ključne enačbe, podrobna pa tudi vmesne korake.
- Preizkus v namizni aplikaciji je pokril predogled in dva izvoza v projektno mapo ter izbor že obstoječega imena v drugi mapi. Izvirna datoteka se je ohranila. Vizualno so bili pregledani slovenski standardni PDF (7 strani), angleški podrobni PDF (14 strani) ter enostranski povzetek, del izpisov tudi v sivinah. Preizkušeni so bili pravokotni in krožni prerez, povesi ter strig plošče. Preverjanje vseh 22 modulov v obeh jezikih je del regresijskega nabora. Uspešno je bilo izvedenih 73 testov in običajni zagon na Windows.
- Namizni preizkus je izbiro cilja podal programu prek preskusnega vmesnika. Ročna potrditev v dejanskem sistemskem dialogu, tisk na fizičnem tiskalniku in delo na fizičnih monitorjih z različnim DPI ostajajo odprti.
- Ponovitev meritve s 100 pravokotnimi prerezi s skicami je z novo predlogo dala 236 strani v 6,81 s, z največjim razmikom 57 ms med dogodki vmesnika. Čas daljših predogledov je naslednja prednostna naloga pri poročanju.

### Cikel 15 · Kontekstni ukazi, bližnjice in obnova seje

- Projektni zavihek ima meni za nov ali obstoječ projekt, varovano zapiranje, shranjevanje, kopijo projekta, odpiranje mape in kopiranje poti do `project.json`. Vsi ciljni ukazi uporabljajo kliknjeni zavihek. Srednji klik uporablja obstoječi postopek zapiranja, neshranjene spremembe so označene z zvezdico.
- Projektno drevo podpira kopiranje kontrol med projekti, podvajanje variant, preimenovanje, premik in preračun. Vložena kontrola dobi nove identifikatorje in neodvisne vhode. Rezultati se po prenosu izračunajo v ciljnem projektu. Uspešen skupinski račun se javi v vrstici stanja, napake ohranijo podroben pregled.
- Računska polja imajo ponastavitev, pojasnilo in kopiranje z enoto. Rezultati podpirajo kopiranje formul in vrednosti ter neposreden dostop do opozorila. V pregledu je mogoče izbrati več vrstic in jih kopirati v Excel ter nastaviti vidnost in širine stolpcev. Skice podpirajo prilagajanje pogleda, vidnost kotirnic ter kopiranje slike ali SVG.
- Iz skice je mogoče vključiti slike posamezne kontrole. Urejevalnik poročila ima kontekstne ukaze za obseg, zaporedje, podrobnost, skice in prelom pred računskim poglavjem. Odprtje zadnjega izvoza ali njegove mape je na voljo v isti seji.
- Obnova zadnje seje je izrecen ukaz. Obnovi shranjene projekte in zavihke kontrol, izpusti nedosegljive mape ter uporablja obstoječe odprte projekte. Odpiranje podpira tudi spust projektne mape ali `project.json`. Bližnjice za delo z besedilom ostajajo vezane na vnos, izrezovanje več kontrol in samodejna obnova nezapisanih podatkov sta odprti nalogi.
- Uspešnih je 81 regresijskih testov. Preizkus na Windows je vizualno zajel menije projekta, drevesa, parametra, rezultata, skice, tabele in poročila v obeh jezikih. Namenski testi pokrivajo klik neaktivnega zavihka, preklic zapiranja, neodvisnost kopije, bližnjice, obnovo seje, spuščanje dokumenta ter prelom in obseg PDF-ja. Fizični prehod med monitorji z različnim DPI ni bil ponovljen.

### Cikel 16 · Prilagodljivi paneli in berljive tabele

- Skupni računski delovni prostor začne s približno 60/40 med skico in lastnostmi. Rezultat lahko samodejno dobi več prostora, kadar to zahteva tabela. Ob ožjem oknu se skica preseli na svoj zavihek. Gumb **Razširi rezultate** uporablja celotno širino modula, vrnitev pa obnovi razmerje ločilnika.
- Računske tabele in projektni pregled merijo besedilo in glave stolpcev. Kadar običajna tabela ne gre v prostor, se vrednosti in statusi prikažejo pod nazivom kontrole. Vrstice rastejo glede na besedilo. Robove stolpcev je mogoče povleči in z dvoklikom ponovno samodejno prilagoditi. Razmerje ločilnika in ročne širine se shranijo v uporabniške nastavitve.
- Daljši nazivi se v projektnem drevesu in poglavjih poročila prelomijo po besedah. Orodne vrstice se zložijo, nastavitve poročila imajo navpični pomik. Majhna okna ohranijo več prostora za aktivno vsebino, po potrebi se odpre projektno kazalo.
- Namizna matrika je vključevala 22 modulov, tri velikosti okna od 1280 × 800 do 1920 × 1080 ter oba jezika pri merilih 100, 125, 150 in 200 %. Preverila je širine besedila, stolpcev in višine vrstic, poleg tega še projektne podatke, pregled kontrol, poročilo in dva projektna dialoga. Merila DPI so bila nastavljena prek Qt na istem zaslonu.
- Ločena zagona sta potrdila obnovo povlečenega ločilnika in stolpcev pri slovenščini na 150 % in angleščini na 125 %. Preverjeni so bili tudi samodejna prilagoditev z dvoklikom, razširitev rezultatov in vrnitev v razdeljeni pogled. Prehod fizičnega okna med dvema monitorjema z različnim DPI ostaja odprt.
- Uspešnih je 82 regresijskih testov. Po popravku oddaje signala pri zapiranju med predogledom so znova uspešni namenski preizkusi predogleda in ločena namizna zagona. Program je zagnan v običajnem načinu.

### Cikel 17 · Tipografija in tehnični izris PDF

- Priloženi PZI-vzorec je služil kot vizualna referenca. Na pregledanih straneh je bilo osnovno besedilo Calibri 10 pt, v besedilu so bile enačbe Cambria Math, opisi slik pa ležeči in manjši. Skupni modul `report_theme.py` določa pisave BetonChecka, velikosti, vodila, robove in tanko črtovje. Obstoječa modularna zgradba in nastavitve poročila so ohranjene.
- Računski izpis loči opis koraka, enačbo in poravnan rezultat. Merodajna kontrola prikaže simbolni in numerični ulomek. Dodatno numerično vstavljanje je omejeno na enačbe z izrecno preslikavo v normalizirane vhode. Izračunane vrednosti se berejo iz objavljenega rezultata. Potence v znanstvenem zapisu in enotah so tipografsko ločene.
- Črte so tanjše, številke poravnane desno, barvna polja zmanjšana. Vektorske risbe in diagrami imajo sredinsko poravnavo, zaporedne številke in opise pod grafiko. Dve manjši zaporedni skici se lahko prikažeta v isti vrstici. Prvi izris je razkril preozek stolpec za enoto mm²/m, neporavnane skice in manjkajoč znak v cm⁴. Popravki so bili pregledani v ponovnem izrisu.
- V končnem pregledu so bile rasterizirane in vizualno pregledane vse 23 strani štirih vzorcev, vključno s slovenskim standardnim izpisom in povzetkom ter angleškim podrobnim in mešanim izpisom. V sivinah so bili preverjeni enačbe, diagram N–M in napisi. Pregledi vključujejo neodvisno izbiro skic in diagrama N–M.
- Uspešnih je 83 regresijskih testov. Numerično vstavljanje je pokrito s primerom statične višine, vnesene v centimetrih, in delnih faktorjev materiala. Preverjeni so bili tudi cilji zaznamkov kazala in povezave do poglavij.

### Cikel 18 · Naziv projekta in več avtorjev

- Projektni obrazec vsebuje naziv in urejen seznam avtorjev. Vrstice imajo vnos polnega imena, križec in ročico za vlečenje. Z ročico v fokusu je na voljo tudi `Alt+↑` oziroma `Alt+↓`.
- `project.json` zapisuje urejen seznam `authors` ter združljiv povzetek `author`. Stari zapis `author` se prikaže kot en vnos. Obstoječe oznake, revizije, naročniki, logotipi in opombe ostanejo v datoteki pri ponovnem shranjevanju. Obstoječa pravila predlaganih imen PDF se ohranijo.
- PDF in predogled uporabljata naziv in vse avtorje po vrstnem redu. Stara oznaka, revizija in naročnik se v novo poročilo ne vključujejo. Urejanje logotipa in opomb je v urejevalniku poročila, premik mape je v meniju projektnega zavihka.
- Namenski preizkusi pokrivajo dodajanje, urejanje, vlečenje, odstranjevanje, odpiranje starejšega zapisa, premik projekta, predogled in izvoz v obeh jezikih. Namizni prikaz in oba izvožena vzorca sta bila tudi vizualno pregledana.
- Uspešnih je 87 regresijskih testov. Po končni prilagoditvi položaja gumba za shranjevanje so bili ponovljeni štirje namenski preizkusi in namizni izvoz v obeh jezikih.
- Po uporabniški dopolnitvi sta v projektni obrazec vrnjena prikaz poti do mape in izbor nove lokacije. Klik **Uporabi** potrdi spremembo, izbor lokacije sam pa mape še ne premakne. Premik iz menija zavihka osveži tudi prikaz poti na obrazcu.

### Cikel 19 · Projektni dokument, samodejno shranjevanje in prenos

- Projektna datoteka `.bck` uporablja verzioniran JSON. Ob naslednjem shranjevanju se starejši `project.json` varno pretvori. Urejanje naziva preimenuje datoteko po koncu vnosa, skupaj z nazivom zavihka in nedavnega projekta. Usklajeno preimenovanje samodejno poimenovane mape je ločen ukaz.
- Celoten projekt se samodejno shrani po kratkem zamiku. Obrazec vedno prikazuje dejansko mapo z ukazi za odpiranje, kopiranje poti in premik. `Ctrl+S` shrani takoj, `Ctrl+Shift+S` izdela neodvisno kopijo s prilogami, poročili in varnostnimi kopijami. Prenos čez nosilca preveri vsebino pred odstranitvijo izvora.
- Atomski zapis in omejeno število varnostnih kopij omogočata obnovo prejšnje veljavne revizije. Konflikt ali neuspešno shranjevanje ohrani urejanje v pomnilniku in poskusi zapisati ločeno obnovitveno kopijo. Spremembe tik pred prisilno prekinitvijo lahko še čakajo na prvi samodejni zapis.
- Windows je prek registrirane končnice odprl dve testni projektni datoteki v istem oknu in ponovno zagnal program iz datoteke. Registracija je vključena v namestitveni skript. Namestitev pakiranega EXE in fizični prenos med dvema nosilcema še nista preizkušena. Pot kopiranja med nosilcema je bila preverjena s simulirano napako `EXDEV`, premik mape na istem nosilcu pa z dejanskim datotečnim sistemom.
- Uspešnih je bilo 95 regresijskih testov. Po dodatnem preizkusu ustvarjanja in neodvisne kopije so bili znova uspešni vsi namenski preizkusi shranjevanja, projektnih ukazov in poročil z več avtorji v obeh jezikih.

### Cikel 20 · Enotna licenca in BetonCheckAdmin

- Odjemalec preveri podpisano potrdilo Ed25519 pred odpiranjem delovnega okna. Zagonski koraki, aktivacija in pregled licence so lokalizirani. Lokalno potrdilo omogoča največ 24 ur od zadnje spletne kontrole, če je strežnik nedosegljiv in licenca še velja.
- Zasebni BetonCheckAdmin vsebuje licenčni API, transakcijsko evidenco SQLite, namizno upravljanje naprav in licenc ter uvoz iz starega formata. Produkcijska postavitev in zamenjava zgodovinskih ključev ostajata skrbniška koraka. Testi niso spremenili uporabniških licenc.
- Uspešna sta bila nabora 102 odjemalskih in petih skrbniških preizkusov. Na Windows je administratorska aplikacija izdala testno licenco, odjemalec jo je aktiviral, sprejel dva projekta v isti instanci in se brez testnega API-ja ponovno odprl prek datoteke `.bck`.

## 11. 12. 2026 · Aktivna namizna izdaja in Windows paket

- Ukaz za razvoj v VS Code uporablja interpreter iz aktivnega imenika venv. Razvojni zagon je samostojen po premiku zgodovinske mape Licence.
- Izdelava Windows kandidata preveri različico, produkcijsko predpono HTTPS in javni ključ Ed25519. Izdela arhiv z namestitvenim skriptom in SHA-256. Preizkusni paket je bil zgrajen z izmišljenimi parametri, nameščen v ločeno mapo in zagnan brez spreminjanja registracije projektnih datotek.
- Odpravljeno je sesutje med preizkusom zagonskega licenčnega okna. Licenčna zahteva teče v ozadju, rezultat se v obstoječi uporabniški tok vrne prek Qt signala.
- Po združitvi projektnih in poročevalskih sprememb ter po popravku licenčnega zagona je uspešno prestalo vseh 103 namiznih regresijskih preizkusov.
