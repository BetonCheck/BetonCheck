# Razvojni dnevnik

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
