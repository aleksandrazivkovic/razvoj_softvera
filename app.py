from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import URL
from sqlalchemy.exc import SQLAlchemyError
from models import (db, Status, Klijent, Cvet, Buket, SastavBuketa,
                    Narudzbina, StavkaNarudzbine, Placanje)

app = Flask(__name__)

# Ključ za CSRF zaštitu formi (lokalni projekat, pa može biti običan tekst)
app.config["SECRET_KEY"] = "latica-lokalni-kljuc"
csrf = CSRFProtect(app)

# Veza sa MariaDB bazom iz XAMPP-a (korisnik root, bez lozinke)
app.config["SQLALCHEMY_DATABASE_URI"] = URL.create(
    "mysql+pymysql",
    username="root",
    password="",
    host="127.0.0.1",
    port=3306,
    database="cvecara26",
    query={"charset": "utf8mb4"},
)
db.init_app(app)

# Poslovna pravila (na jednom mestu, da se lako menjaju)
CENA_DOSTAVE = 400              # RSD
BESPLATNA_DOSTAVA_OD = 5000     # RSD, od ovog iznosa buketa dostava je besplatna
MIN_SATI_DO_ISPORUKE = 3        # isporuka najranije za 3 sata
POCETAK_ISPORUKE = 9           # isporuke se rade od 09:00
KRAJ_ISPORUKE = 20             # do 20:00
MIN_SATI_ZA_OTKAZIVANJE = 12   # otkazivanje najkasnije 12 sati pre isporuke
MAX_KOLICINA = 20               # najviše buketa u jednoj narudžbini

VRSTE_PLACANJA = ["Kartica", "Uplata na račun", "Gotovina"]

# Šifre statusa iz baza/cvecara26.sql
PRIMLJENA = 1
PLACENA = 2
U_PRIPREMI = 3
ISPORUCENA = 4
OTKAZANA = 5


def sacuvaj_promene():
    # Potvrđuje transakciju; ako baza javi grešku, vraća sesiju u ispravno stanje
    try:
        db.session.commit()
        return True
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Čuvanje u bazi nije uspelo")
        return False


def aktivni_buketi():
    upit = db.select(Buket).where(Buket.aktivan == True).order_by(Buket.naziv_buketa)
    return db.session.scalars(upit).all()


def podaci_narudzbine(n):
    # Skuplja sve što treba za prikaz jedne narudžbine
    klijent = db.session.get(Klijent, n.sifra_klijenta)
    status = db.session.get(Status, n.sifra_statusa)
    upit = db.select(StavkaNarudzbine).where(
        StavkaNarudzbine.sifra_narudzbine == n.sifra_narudzbine)
    stavke = []
    iznos_buketa = 0
    for s in db.session.scalars(upit).all():
        buket = db.session.get(Buket, s.sifra_buketa)
        iznos = s.cena * s.kolicina
        iznos_buketa = iznos_buketa + iznos
        stavke.append({"naziv": buket.naziv_buketa, "kolicina": s.kolicina,
                       "cena": s.cena, "iznos": iznos})
    upit = db.select(Placanje).where(Placanje.sifra_narudzbine == n.sifra_narudzbine)
    placanja = db.session.scalars(upit).all()
    return {"narudzbina": n, "klijent": klijent, "status": status,
            "stavke": stavke, "iznos_buketa": iznos_buketa,
            "ukupno": iznos_buketa + n.cena_dostave, "placanja": placanja}


def potrebno_cveca(n):
    # Koliko kojeg cveća je potrebno za celu narudžbinu: {šifra cveta: količina}
    potrebno = {}
    upit = db.select(StavkaNarudzbine).where(
        StavkaNarudzbine.sifra_narudzbine == n.sifra_narudzbine)
    for stavka in db.session.scalars(upit).all():
        upit_sastava = db.select(SastavBuketa).where(
            SastavBuketa.sifra_buketa == stavka.sifra_buketa)
        for deo in db.session.scalars(upit_sastava).all():
            ranije = potrebno.get(deo.sifra_cveta, 0)
            potrebno[deo.sifra_cveta] = ranije + deo.kolicina * stavka.kolicina
    return potrebno


# ---------- Katalog (READ) ----------

@app.route("/")
def pocetna():
    return render_template("katalog.html", buketi=aktivni_buketi())


# ---------- Nova narudžbina (CREATE) ----------

def prazna_forma(buketi):
    # kolicine: rečnik {šifra buketa: unos u polju}, jedno polje po buketu
    kolicine = {}
    for b in buketi:
        kolicine[b.sifra_buketa] = ""
    return {"ime": "", "prezime": "", "telefon": "", "email": "",
            "adresa": "", "datum": "", "vreme": "", "kolicine": kolicine}


def procitaj_formu(buketi):
    forma = prazna_forma(buketi)
    for polje in ["ime", "prezime", "telefon", "email", "adresa", "datum", "vreme"]:
        forma[polje] = request.form.get(polje, "").strip()
    for b in buketi:
        forma["kolicine"][b.sifra_buketa] = request.form.get(
            f"kolicina_{b.sifra_buketa}", "").strip()
    return forma


def proveri_formu(forma, buketi):
    greske = []

    # Obavezna tekstualna polja i najveća dužina
    for polje, naziv, maks in [("ime", "Ime", 50), ("prezime", "Prezime", 50),
                               ("telefon", "Telefon", 30),
                               ("adresa", "Adresa isporuke", 150)]:
        if not forma[polje]:
            greske.append(f"{naziv} je obavezno polje.")
        elif len(forma[polje]) > maks:
            greske.append(f"{naziv} može imati najviše {maks} znakova.")

    # Email nije obavezan, ali ako je unet mora da liči na ime@domen
    email = forma["email"] or None
    if email is not None:
        delovi = email.split("@")
        if (len(email) > 100 or len(delovi) != 2
                or not all(delovi) or any(c.isspace() for c in email)):
            greske.append("Unesite email oblika ime@domen ili ostavite prazno.")

    # Količine: prazno polje znači 0; mora biti ceo broj od 0 do MAX_KOLICINA
    stavke = []          # parovi (buket, količina) samo za buketa sa količinom > 0
    for b in buketi:
        tekst = forma["kolicine"][b.sifra_buketa]
        if tekst == "":
            continue
        try:
            kolicina = int(tekst)
        except ValueError:
            greske.append(f"Količina za buket „{b.naziv_buketa}“ mora biti ceo broj.")
            continue
        if not 0 <= kolicina <= MAX_KOLICINA:
            greske.append(f"Količina za buket „{b.naziv_buketa}“ mora biti od 0 do {MAX_KOLICINA}.")
        elif kolicina > 0:
            stavke.append((b, kolicina))
    if not stavke and not greske:
        greske.append("Izaberite bar jedan buket (upišite količinu).")

    # Termin isporuke: ispravni datum i vreme, najmanje 3 sata unapred
    termin = None
    try:
        termin = datetime.strptime(forma["datum"] + " " + forma["vreme"], "%Y-%m-%d %H:%M")
        if termin < datetime.now() + timedelta(hours=MIN_SATI_DO_ISPORUKE):
            greske.append(f"Isporuka je moguća najranije za {MIN_SATI_DO_ISPORUKE} sata od sada.")
        pocetak = termin.replace(hour=POCETAK_ISPORUKE, minute=0)
        kraj = termin.replace(hour=KRAJ_ISPORUKE, minute=0)
        if termin < pocetak or termin > kraj:
            greske.append(f"Isporuke se rade od {POCETAK_ISPORUKE}:00 do {KRAJ_ISPORUKE}:00.")
    except ValueError:
        greske.append("Unesite ispravan datum i vreme isporuke.")

    # Zalihe: potrebne količine cveća sabiramo preko svih izabranih buketa
    potrebno_po_cvetu = {}       # {šifra cveta: ukupno potrebno}
    for buket, kolicina in stavke:
        upit = db.select(SastavBuketa).where(
            SastavBuketa.sifra_buketa == buket.sifra_buketa)
        for deo in db.session.scalars(upit).all():
            ranije = potrebno_po_cvetu.get(deo.sifra_cveta, 0)
            potrebno_po_cvetu[deo.sifra_cveta] = ranije + deo.kolicina * kolicina
    potrosnja = []
    for sifra_cveta, potrebno in potrebno_po_cvetu.items():
        cvet = db.session.get(Cvet, sifra_cveta)
        slobodno = cvet.kolicina_na_stanju - cvet.rezervisana_kolicina
        if potrebno > slobodno:
            greske.append(f"Nema dovoljno cveća ({cvet.naziv_cveta}, {cvet.boja}): "
                          f"potrebno {potrebno}, slobodno {slobodno}.")
        potrosnja.append((cvet, potrebno))

    podaci = {"ime": forma["ime"], "prezime": forma["prezime"],
              "telefon": forma["telefon"], "email": email,
              "adresa": forma["adresa"], "stavke": stavke,
              "termin": termin, "potrosnja": potrosnja}
    return podaci, greske


@app.route("/nova-narudzbina", methods=["GET", "POST"])
def nova_narudzbina():
    buketi = aktivni_buketi()
    forma = prazna_forma(buketi)
    greske = []
    if request.method == "POST":
        forma = procitaj_formu(buketi)
        podaci, greske = proveri_formu(forma, buketi)
        if not greske:
            # Klijent se prepoznaje po telefonu; ako ga nema, pravimo novog
            nadjeni = db.session.scalars(
                db.select(Klijent).where(Klijent.telefon == podaci["telefon"])).all()
            if nadjeni:
                klijent = nadjeni[0]
            else:
                klijent = Klijent(ime=podaci["ime"], prezime=podaci["prezime"],
                                  telefon=podaci["telefon"], email=podaci["email"],
                                  adresa=podaci["adresa"])
                db.session.add(klijent)
                db.session.flush()   # baza dodeljuje šifru klijenta

            iznos_buketa = 0
            for buket, kolicina in podaci["stavke"]:
                iznos_buketa = iznos_buketa + buket.cena * kolicina
            if iznos_buketa >= BESPLATNA_DOSTAVA_OD:
                dostava = 0
            else:
                dostava = CENA_DOSTAVE

            narudzbina = Narudzbina(sifra_klijenta=klijent.sifra_klijenta,
                                    sifra_statusa=PRIMLJENA,
                                    datum_narudzbine=datetime.now(),
                                    termin_isporuke=podaci["termin"],
                                    adresa_isporuke=podaci["adresa"],
                                    cena_dostave=dostava)
            db.session.add(narudzbina)
            db.session.flush()       # baza dodeljuje šifru narudžbine

            for buket, kolicina in podaci["stavke"]:
                db.session.add(StavkaNarudzbine(
                    sifra_narudzbine=narudzbina.sifra_narudzbine,
                    sifra_buketa=buket.sifra_buketa,
                    kolicina=kolicina,
                    cena=buket.cena))

            # Rezervacija cveća: ne smanjuje stanje, samo markira količinu
            for cvet, potrebno in podaci["potrosnja"]:
                cvet.rezervisana_kolicina = cvet.rezervisana_kolicina + potrebno

            # Sve se čuva zajedno: ili uspe sve, ili ništa
            if sacuvaj_promene():
                flash("Narudžbina je primljena.")
                return redirect(url_for("narudzbina",
                                        narudzbina_id=narudzbina.sifra_narudzbine),
                                code=303)
            greske.append("Čuvanje nije uspelo. Pokušajte ponovo.")
            return render_template("nova_narudzbina.html", forma=forma, greske=greske,
                                   buketi=buketi), 500
    return render_template("nova_narudzbina.html", forma=forma, greske=greske,
                           buketi=buketi), (400 if greske else 200)


# ---------- Pregled narudžbina (READ) ----------

@app.route("/narudzbine")
def narudzbine():
    upit = db.select(Narudzbina).order_by(Narudzbina.sifra_narudzbine.desc())
    redovi = []
    for n in db.session.scalars(upit).all():
        redovi.append(podaci_narudzbine(n))
    return render_template("narudzbine.html", redovi=redovi)


@app.route("/narudzbina/<int:narudzbina_id>")
def narudzbina(narudzbina_id):
    n = db.get_or_404(Narudzbina, narudzbina_id)
    return render_template("narudzbina.html", p=podaci_narudzbine(n),
                           vrste=VRSTE_PLACANJA)


# ---------- Plaćanje i promena statusa (UPDATE) ----------
# Dozvoljen je samo ovaj redosled: Primljena -> Plaćena -> U pripremi -> Isporučena.

def nazad_na_narudzbinu(narudzbina_id):
    return redirect(url_for("narudzbina", narudzbina_id=narudzbina_id), code=303)


@app.route("/narudzbina/<int:narudzbina_id>/placanje", methods=["POST"])
def placanje(narudzbina_id):
    n = db.get_or_404(Narudzbina, narudzbina_id)
    if n.sifra_statusa != PRIMLJENA:
        flash("Narudžbina se može platiti samo dok je u statusu Primljena.")
        return nazad_na_narudzbinu(narudzbina_id)

    vrsta = request.form.get("vrsta_placanja", "")
    broj_racuna = request.form.get("broj_racuna", "").strip()
    if vrsta not in VRSTE_PLACANJA:
        flash("Izaberite vrstu plaćanja.")
        return nazad_na_narudzbinu(narudzbina_id)
    if len(broj_racuna) > 30:
        flash("Broj računa može imati najviše 30 znakova.")
        return nazad_na_narudzbinu(narudzbina_id)

    # Iznos računa server, a ne forma: klijent ne može da ga izmeni
    iznos = podaci_narudzbine(n)["ukupno"]
    db.session.add(Placanje(sifra_narudzbine=n.sifra_narudzbine,
                            datum_placanja=datetime.now(), iznos=iznos,
                            vrsta_placanja=vrsta,
                            broj_racuna=broj_racuna or None))
    n.sifra_statusa = PLACENA
    if sacuvaj_promene():
        flash("Plaćanje je evidentirano.")
    else:
        flash("Čuvanje nije uspelo. Pokušajte ponovo.")
    return nazad_na_narudzbinu(narudzbina_id)


@app.route("/narudzbina/<int:narudzbina_id>/priprema", methods=["POST"])
def priprema(narudzbina_id):
    n = db.get_or_404(Narudzbina, narudzbina_id)
    if n.sifra_statusa != PLACENA:
        flash("Pripremu je moguće započeti samo za plaćenu narudžbinu.")
        return nazad_na_narudzbinu(narudzbina_id)
    n.sifra_statusa = U_PRIPREMI
    if sacuvaj_promene():
        flash("Priprema je započeta.")
    else:
        flash("Čuvanje nije uspelo. Pokušajte ponovo.")
    return nazad_na_narudzbinu(narudzbina_id)


@app.route("/narudzbina/<int:narudzbina_id>/isporuka", methods=["POST"])
def isporuka(narudzbina_id):
    n = db.get_or_404(Narudzbina, narudzbina_id)
    if n.sifra_statusa != U_PRIPREMI:
        flash("Isporuku je moguće potvrditi samo za narudžbinu u pripremi.")
        return nazad_na_narudzbinu(narudzbina_id)

    # Cveće je utrošeno: smanjujemo stanje i skidamo rezervaciju
    for sifra_cveta, potrebno in potrebno_cveca(n).items():
        cvet = db.session.get(Cvet, sifra_cveta)
        cvet.kolicina_na_stanju = cvet.kolicina_na_stanju - potrebno
        cvet.rezervisana_kolicina = cvet.rezervisana_kolicina - potrebno
    n.sifra_statusa = ISPORUCENA
    if sacuvaj_promene():
        flash("Narudžbina je isporučena.")
    else:
        flash("Čuvanje nije uspelo. Pokušajte ponovo.")
    return nazad_na_narudzbinu(narudzbina_id)


# ---------- Otkazivanje narudžbine (UPDATE) ----------

@app.route("/narudzbina/<int:narudzbina_id>/otkazivanje", methods=["POST"])
def otkazivanje(narudzbina_id):
    n = db.get_or_404(Narudzbina, narudzbina_id)
    if n.sifra_statusa not in (PRIMLJENA, PLACENA):
        flash("Narudžbina se može otkazati samo dok je Primljena ili Plaćena.")
        return nazad_na_narudzbinu(narudzbina_id)
    if n.termin_isporuke - datetime.now() < timedelta(hours=MIN_SATI_ZA_OTKAZIVANJE):
        flash(f"Otkazivanje nije moguće manje od {MIN_SATI_ZA_OTKAZIVANJE} sati pre isporuke.")
        return nazad_na_narudzbinu(narudzbina_id)

    # Rezervisano cveće se oslobađa
    for sifra_cveta, potrebno in potrebno_cveca(n).items():
        cvet = db.session.get(Cvet, sifra_cveta)
        cvet.rezervisana_kolicina = cvet.rezervisana_kolicina - potrebno

    # Ako je narudžbina plaćena, upisujemo povraćaj novca (negativan iznos)
    if n.sifra_statusa == PLACENA:
        iznos = podaci_narudzbine(n)["ukupno"]
        db.session.add(Placanje(sifra_narudzbine=n.sifra_narudzbine,
                                datum_placanja=datetime.now(), iznos=-iznos,
                                vrsta_placanja="Povraćaj", broj_racuna=None))
    n.sifra_statusa = OTKAZANA
    if sacuvaj_promene():
        flash("Narudžbina je otkazana.")
    else:
        flash("Čuvanje nije uspelo. Pokušajte ponovo.")
    return nazad_na_narudzbinu(narudzbina_id)


# ---------- Brisanje neplaćene narudžbine (DELETE) ----------
# Briše se samo narudžbina koja je tek primljena i nema nijedno plaćanje.
# Otkazane i plaćene narudžbine ostaju u bazi kao istorija.

def moze_da_se_obrise(n):
    upit = db.select(Placanje).where(Placanje.sifra_narudzbine == n.sifra_narudzbine)
    nema_placanja = len(db.session.scalars(upit).all()) == 0
    return n.sifra_statusa == PRIMLJENA and nema_placanja


@app.route("/narudzbina/<int:narudzbina_id>/brisanje", methods=["GET", "POST"])
def brisanje(narudzbina_id):
    n = db.get_or_404(Narudzbina, narudzbina_id)
    if not moze_da_se_obrise(n):
        flash("Brisanje je moguće samo za neplaćenu narudžbinu u statusu Primljena.")
        return nazad_na_narudzbinu(narudzbina_id)

    if request.method == "POST":
        # Rezervisano cveće se oslobađa; stavke se brišu zajedno sa narudžbinom
        # (ON DELETE CASCADE u bazi)
        for sifra_cveta, potrebno in potrebno_cveca(n).items():
            cvet = db.session.get(Cvet, sifra_cveta)
            cvet.rezervisana_kolicina = cvet.rezervisana_kolicina - potrebno
        db.session.delete(n)
        if sacuvaj_promene():
            flash("Narudžbina je obrisana.")
            return redirect(url_for("narudzbine"), code=303)
        flash("Brisanje nije uspelo. Pokušajte ponovo.")
        return nazad_na_narudzbinu(narudzbina_id)

    # GET: stranica za potvrdu
    return render_template("brisanje.html", p=podaci_narudzbine(n))
