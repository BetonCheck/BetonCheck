# Excelove predloge za kontrole

V projektu izberite **Dodaj kontrolo**, vnesite podatke za eno kombinacijo in izberite **Izračunaj kontrolo**. Gumb **Postopek** prikaže uporabljene vnose, računske korake in vire. Enak postopek je v poglavju elementa v PDF-ju. Po spremembi vnosa znova izračunajte rezultat.

| Preglednica | Kontrola v BetonChecku |
| --- | --- |
| MSN_kontrola striga_nosilec.xlsx | MSN · Strig nosilca – stremena in razmiki |
| nosilec_paviljon_dvojno armiran prerez_napetosti+razpoke.xlsx | MSU · Pravokotni prerez – napetosti in razpoke |
| nosilec_paviljon_MSN+MSU_napetosti+povesi.xlsx | MSN · Strig nosilca in potrebna armatura; MSU · Pravokotni prerez, poves po vitkosti ter račun povesov |
| MSN_Armatura.xlsx | MSN · Potrebna armatura in razporeditev palic |
| Kontrola_razpok_napetosti.xlsx | MSU · Pravokotni prerez – napetosti in razpoke |
| MSU_Razpoke.xlsx | MSU · Pravokotni prerez – napetosti in razpoke |
| MSU - kontrola povesov.xlsx | MSU · Poves po vitkosti l/d |
| MSU_Povesi.xlsx | MSU · Račun povesov in pomikov |
| MSU_Račun pomikov 2023.xlsm | MSU · Račun povesov in pomikov |
| Kontrola_povesov.xlsx | MSU · Poves po vitkosti l/d |
| Krožni prerez_MSU+MSUinterakcijski.xlsx | MSU · Krožni prerez – nelinearni lamelni račun. Izberite referenčni primer z interakcijo. |
| MSU_krožni prerez.xlsx | MSU · Krožni prerez – nelinearni lamelni račun. Privzeti vnos in prvi referenčni primer. |
| MSU_Napetosti.xlsx | MSU · Pravokotni prerez – napetosti in razpoke |
| MSU_Račun napetosti 2023.xlsm | MSU · Pravokotni prerez – napetosti in razpoke |
| pravokotni_MSN+MSU(napetosti,razpoke,l_d).xlsx | MSN · Potrebna armatura; MSU · Pravokotni prerez in poves po vitkosti |
| kontrola_napetosti_razpok_v2.xlsx | MSU · Pravokotni prerez – napetosti in razpoke |
| Kontrola_napetosti_v_prerezu.xlsx | MSU · Mejne napetosti iz analize |

Pri prenosu podatkov uporabite enote in konvencijo predznakov v posameznem obrazcu. Pri kontroli MSU napetosti je referenca momenta težišče betonskega prereza. V preglednici MSU_Račun napetosti 2023 je navedena referenca pri natezni armaturi, zato je treba pri neničelni osni sili moment ustrezno preračunati.

Izračuni se izvajajo v programu z aktualnimi vnosi. Pri MSN za potrebno armaturo uporabljajo pravokotni tlačni blok in področje ene natezne cone. Pri linearnih kontrolah MSU je beton modeliran linearno elastično. Nelinearna kontrola krožnega prereza uporablja krivuljo EC2 in 100 lamel. Natezni beton se v razpokanem prerezu izloči. Širina razpok uporablja odmik do površine vzdolžne palice. Neposredni račun pomika je omejen na konstanten prerez in armaturo, enakomerno obtežbo ter podana krajna momenta. Količnik lezenja in deformacija krčenja se vneseta za projekt. Linearna kontrola krožnega prereza poda mejna momenta pri podani osni sili. Nelinearna kontrola prikaže celotno ovojnico mejnih napetosti MSU in vneseno kombinacijo.

Referenčni primeri v preizkusih preverjajo Excelove rezultate striga in l/d, ravnotežje in predznak momenta ter zaprto formulo elastičnega pomika. Tabelarični faktorji kₛ, VBA in Solver so lastnosti izvornih preglednic. BetonCheck ravnotežje in mejne deformacije izračuna na novo. Pred vsakim prenosom njihovega rezultata preverite računski model in obseg kontrole.



## Nelinearni krožni prerez

- Referenca MSU_krožni prerez, list nap.in def.stanje, F55, F56 in F72. Pri N = 855 kN v tlaku in M = 1.400 kNm dobi program |σc| = 12,78170 MPa, σs = 127,66807 MPa in wk = 0,193042 mm. Excel ima pri vseh treh kontrolah status OK.
- Referenca Krožni prerez_MSU+MSUinterakcijski, list nap.in def.stanje, F61, F62 in F78. Pri N = 900 kN v tlaku in M = 246,98178 kNm dobi program |σc| = 2,34699 MPa, σs = 4,13862 MPa in wk = 0,012866 mm. Excel ima pri vseh treh kontrolah status OK.
- Prag za izbor palic je v prvi preglednici merjen od težišča do hc,eff. Druga uporablja geometrijski krožni odsek višine hc,eff, merjen od nateznega roba. Pri projektnem računu izberite in dokumentirajte uporabljeno pravilo. Pri točni ponovitvi prve predloge lahko prag v izbor vključi palice zunaj geometrijskega Ac,eff.
- Diagram je ovojnica mejnih napetosti MSU. Ne predstavlja nosilnosti MSN ali meje širine razpoke. Širina razpoke je posebej preverjena v vneseni točki. Predznak N je v programu pozitiven v tlaku, v izvornih listih pa negativen.
- Za ovojnico program neposredno reši enačbo mejne tlačne deformacije. Excelov list int.diagrami pri mejnem tlaku uporabi končno približno vrednost iz iteracije T5. Primerjava vseh 15 točk pozitivne veje zato dopušča do 2 kN in 0,25 kNm razlike.
- Račun velja za enakomerno armiran krožni prerez, enoosni upogib in naraščajočo vejo tlačnega zakona. Za projekt preverite predpisano izdajo standarda, nacionalni dodatek, kombinacije in relevantne mejne vrednosti.

### Računska in normativna podlaga

- [EN 1992-1-1:2004, členi 3.1.2, 3.1.5, 7.2 in 7.3.4](https://www.phd.eng.br/wp-content/uploads/2015/12/en.1992-1-1.2004.pdf).
- [JRC89037, projektiranje betonskih stavb z računskimi primeri, poglavje 3.3](https://publications.jrc.ec.europa.eu/repository/handle/JRC89037).
- [Računski primeri projektiranja po EC2, JRC in CEMBUREAU](https://eurocodes.jrc.ec.europa.eu/publications/eurocode-2-worked-examples).
- [EN 1992-1-1:2023 in slovenski privzem SIST EN 1992-1-1:2024, katalog SIST](https://ecommerce.sist.si/catalog/standards/cen/22675aa4-413a-411c-95fc-d709513845de/en-1992-1-1-2023).
- [JRC in CEN, prehod na drugo generacijo Evrokodov](https://eurocodes.jrc.ec.europa.eu/second-generation-eurocodes).


## Razširitev na stebre, plošče in detajliranje

Za nove kontrole sta bila uporabljena lokalna izvoda *SIST EN 1992-1-1:2005* in *SIST EN 1992-1-1:2005/A101:2006* ter *SIST EN 1990:2004* iz knjižnice Eurocode. Izbiro izdaje, faktorjev in obseg kontrole preverite za projekt. Modul kombinacij uporablja izbrani izraz za stavbe in tri neodvisne Q, pri katerih je možen izpust ugodnega učinka.

| Excel v mapi 1_Projektiranje | Kontrola in primerjava |
| --- | --- |
| MSN - steber TDR | Nazivna togost, vitkost in povečanje momenta. Za primer šibke osi NB = 13.332,74 kN in MEd = 120,18 kNm. Kontrola preseka je ločena. |
| interakcijski_MSN_pravokotni | Ovojnica MSN pravokotnega prereza. Pri NEd = 500 kN je mejni moment 71,48 kNm. Prispevek betona na mestu tlačene armature je odštet. |
| Določitev krovnega sloja in Krovni_sloj | Krovni sloj 60 mm za XD3/S5 oziroma 30 mm za XC3/S3. |
| Določitev minimalne armature in Temelji_Amin | Glavna in razdelilna armatura plošče ali temelja. Minimum 316,68 mm² za referenčni pas; pri dodatnem deležu 0,20 % znaša projektni minimum za temeljni pas 900 mm²/m. |
| MSN - lokalno obtežena območja | Lokalna tlačna odpornost 1.507,96 kN in prečna natezna sila 146,81 kN. |
| Strig_stene_plosce | Referenčna pasova temeljne plošče 293,77 kN in 206,23 kN. Celice za steno v zbirnem listu vsebujejo napako #REF!. |
| preboj_pravokotni steber | Faktor β = 1,037888, vEd,1 = 0,7680 MPa in r_out = 700,10 mm. Vrednost faktorja pri stebru 0,5 reproducira lokalno izdajo in Excel, privzeta vrednost 0,4 ustreza popravku 2010. |
| Obtezbe_varnostni_faktorji | Zgled za vnos γ in ψ. Razred obtežbe, združljivost vplivov ter nacionalna izbira enačbe ostanejo projektni vnosi. |

Dodatni kontroli za ravno sidranje in preklop sta povzeti po EC2 8.4 in 8.7.3. Najmanjša armatura stene uporablja EC2 9.6.2 in 9.6.3. Potresno detajliranje, geotehnična nosilnost tal in požarna odpornost zahtevajo samostojne kontrole.

- [JRC – osnove projektiranja po EN 1990](https://eurocodes.jrc.ec.europa.eu/publications/handbook-1-basis-structural-design).
- [JRC – primerjava nacionalno določenih parametrov kombinacij](https://eurocodes.jrc.ec.europa.eu/publications/reliability-structural-members-designed-eurocodes-ndps-selected-eu-and-efta-member).
- [JRC – dimenzioniranje betonskih stavb z računskimi primeri](https://publications.jrc.ec.europa.eu/repository/handle/JRC89037).
