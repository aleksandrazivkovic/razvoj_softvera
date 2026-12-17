# Cvećara Latica – online poručivanje buketa

Studentski projekat iz predmeta Razvoj softvera (Python/Flask, Jinja2, SQLAlchemy, MariaDB).

Aplikacija omogućava klijentima cvećare da poruče buket sa isporukom na adresu, a cvećari da prati narudžbine i zalihe cveća.

## Obim projekta
Implementiran je **proces 1: Obrada narudžbina** (8 od 15 tabela iz ER dijagrama):
`klijent`, `buket`, `cvet`, `sastav_buketa`, `status`, `narudzbina`, `stavka_narudzbine`, `placanje`.

Namerno izostavljeno: proces 2 (nabavka cveća od dobavljača) i prijava korisnika.
Detaljno obrazloženje biće u dokumentu o obimu projekta.

## Funkcionalnosti
- [x] Katalog buketa (Read)
- [x] Nova narudžbina sa više buketa, proverom unosa i rezervacijom cveća (Create)
- [x] Pregled narudžbina i detalji jedne narudžbine (Read)
- [x] Plaćanje i promena statusa narudžbine: Primljena → Plaćena → U pripremi → Isporučena (Update)
- [x] Otkazivanje narudžbine sa oslobađanjem zaliha i povraćajem novca (Update)
- [x] Brisanje neplaćene narudžbine, uz stranicu za potvrdu (Delete)
- [x] Izmena buketa (naziv, opis, cena), sklanjanje buketa iz kataloga i vraćanje u katalog (Update)
- [x] Pregled zaliha cveća i dopuna zaliha (Read, Update)

## Poslovna pravila
- Isporuka je moguća najranije 3 sata od trenutka narudžbine.
- Dostava košta 400 RSD; besplatna je kada zbir buketa iznosi 5.000 RSD ili više.
- Najviše 20 komada jednog buketa u jednoj narudžbini.
- Cveće se rezerviše pri narudžbini; narudžbina nije moguća ako nema dovoljno slobodnog cveća.
- Klijent se prepoznaje po broju telefona.
- Isporuke se rade svaki dan od 9:00 do 20:00.
- Status se menja samo unapred, bez preskakanja koraka; plaćanje je moguće samo jednom.
- Iznos plaćanja računa server (buketi + dostava), ne korisnik.
- Otkazivanje je moguće samo za narudžbinu u statusu Primljena ili Plaćena, najkasnije 12 sati pre isporuke; rezervisano cveće se oslobađa, a za plaćenu narudžbinu se upisuje povraćaj (negativan iznos u tabeli `placanje`).
- Briše se samo neplaćena narudžbina u statusu Primljena (npr. greškom napravljena). Plaćene i otkazane narudžbine ostaju kao istorija, a baza ne dozvoljava brisanje narudžbine koja ima plaćanje.
- Buket se ne briše, već se sklanja iz kataloga (`aktivan`); sklonjeni buket ne može da se poruči, a postojeće narudžbine ostaju netaknute. Izmena cene ne menja već napravljene narudžbine (cena se čuva u stavci narudžbine).
- Dopuna zaliha: 1 do 1000 komada po jednom unosu.
- Pri isporuci se cveće skida sa stanja, a rezervacija se poništava.

## Tehnologije
Python 3, Flask, Flask-SQLAlchemy, PyMySQL, Flask-WTF (CSRF zaštita), Jinja2, MariaDB (XAMPP).

## Struktura projekta
```
app.py                 rute i poslovna logika
models.py              SQLAlchemy modeli (po jedan za svaku tabelu)
templates/             Jinja2 šabloni (base.html je zajednički okvir)
baza/cvecara26.sql     skripta koja pravi bazu i probne podatke
requirements.txt       potrebni Python paketi
```

## Pokretanje (od nule)
1. Pokrenuti **MySQL** u XAMPP Control Panel-u (Apache je potreban samo za phpMyAdmin).
2. Otvoriti http://localhost/phpmyadmin/, kartica **Uvoz** (Import), izabrati `baza/cvecara26.sql` i kliknuti **Izvrši**. Skripta pravi bazu `cvecara26` sa probnim podacima.
3. U terminalu, u folderu projekta:
   ```
   python -m pip install -r requirements.txt
   python -m flask --app app run --debug
   ```
4. Otvoriti http://127.0.0.1:5000/

Aplikacija se povezuje na MariaDB sa korisnikom `root` bez lozinke (podrazumevano XAMPP podešavanje). Ako je kod vas drugačije, izmeniti `URL.create(...)` na početku `app.py`.

Ponovnim uvozom `baza/cvecara26.sql` baza se vraća na početno stanje (brišu se sve narudžbine).

## Poznata ograničenja
- Aplikacija nema prijavu korisnika: spisak narudžbina i detalji dostupni su svakome ko otvori adresu. Pretpostavka je da ih koristi cvećar na internom računaru.
- Jedna narudžbina ima jednog klijenta i jedan termin isporuke.
- Novi buketi i njihov sastav (`sastav_buketa`) unose se direktno u bazu; aplikacija menja samo naziv, opis, cenu i prisustvo u katalogu.
- Plaćanje je evidencija uplate (bez stvarne naplate karticom).
