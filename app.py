from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import URL
from sqlalchemy.exc import SQLAlchemyError
from models import (db, Status, Klijent, Cvet, Buket, SastavBuketa,
                    Narudzbina, StavkaNarudzbine)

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
MAX_KOLICINA = 20               # najviše buketa u jednoj narudžbini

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
    return {"narudzbina": n, "klijent": klijent, "status": status,
            "stavke": stavke, "iznos_buketa": iznos_buketa,
            "ukupno": iznos_buketa + n.cena_dostave}


# ---------- Katalog (READ) ----------

@app.route("/")
def pocetna():
    return render_template("katalog.html", buketi=aktivni_buketi())


# ---------- Nova narudžbina (CREATE) ----------

def prazna_forma():
    return {"ime": "", "prezime": "", "telefon": "", "email": "",
            "adresa": "", "buket": "", "kolicina": "1", "termin": ""}


def procitaj_formu():
    forma = {}
    for polje in prazna_forma():
        forma[polje] = request.form.get(polje, "").strip()
    return forma


def proveri_formu(forma):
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

    # Količina: ceo broj od 1 do MAX_KOLICINA
    kolicina = None
    try:
        kolicina = int(forma["kolicina"])
        if not 1 <= kolicina <= MAX_KOLICINA:
            greske.append(f"Količina mora biti od 1 do {MAX_KOLICINA}.")
            kolicina = None
    except ValueError:
        greske.append("Količina mora biti ceo broj.")

    # Buket: mora postojati i biti aktivan
    buket = None
    try:
        buket = db.session.get(Buket, int(forma["buket"]))
        if buket is None or not buket.aktivan:
            greske.append("Izabrani buket ne postoji u katalogu.")
            buket = None
    except ValueError:
        greske.append("Izaberite buket.")

    # Termin isporuke: ispravan datum i najmanje 3 sata unapred
    termin = None
    try:
        termin = datetime.strptime(forma["termin"], "%Y-%m-%dT%H:%M")
        if termin < datetime.now() + timedelta(hours=MIN_SATI_DO_ISPORUKE):
            greske.append(f"Isporuka je moguća najranije za {MIN_SATI_DO_ISPORUKE} sata od sada.")
    except ValueError:
        greske.append("Unesite ispravan termin isporuke.")

    # Zalihe: za svaki cvet iz sastava buketa proveravamo slobodnu količinu
    potrosnja = []
    if buket is not None and kolicina is not None:
        upit = db.select(SastavBuketa).where(
            SastavBuketa.sifra_buketa == buket.sifra_buketa)
        for deo in db.session.scalars(upit).all():
            cvet = db.session.get(Cvet, deo.sifra_cveta)
            potrebno = deo.kolicina * kolicina
            slobodno = cvet.kolicina_na_stanju - cvet.rezervisana_kolicina
            if potrebno > slobodno:
                greske.append(f"Nema dovoljno cveća ({cvet.naziv_cveta}): "
                              f"potrebno {potrebno}, slobodno {slobodno}.")
            potrosnja.append((cvet, potrebno))

    podaci = {"ime": forma["ime"], "prezime": forma["prezime"],
              "telefon": forma["telefon"], "email": email,
              "adresa": forma["adresa"], "buket": buket, "kolicina": kolicina,
              "termin": termin, "potrosnja": potrosnja}
    return podaci, greske


@app.route("/nova-narudzbina", methods=["GET", "POST"])
def nova_narudzbina():
    forma = prazna_forma()
    greske = []
    if request.method == "POST":
        forma = procitaj_formu()
        podaci, greske = proveri_formu(forma)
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

            iznos_buketa = podaci["buket"].cena * podaci["kolicina"]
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

            db.session.add(StavkaNarudzbine(
                sifra_narudzbine=narudzbina.sifra_narudzbine,
                sifra_buketa=podaci["buket"].sifra_buketa,
                kolicina=podaci["kolicina"],
                cena=podaci["buket"].cena))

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
                                   buketi=aktivni_buketi()), 500
    return render_template("nova_narudzbina.html", forma=forma, greske=greske,
                           buketi=aktivni_buketi()), (400 if greske else 200)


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
    return render_template("narudzbina.html", p=podaci_narudzbine(n))
