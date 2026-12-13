from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


# Svaka klasa opisuje jednu tabelu iz baze cvecara26 (tabele pravi baza/cvecara26.sql).
# Jedan objekat klase = jedan red tabele.

class Status(db.Model):
    __tablename__ = "status"
    sifra_statusa = db.Column(db.Integer, primary_key=True)
    naziv_statusa = db.Column(db.String(30), nullable=False)


class Klijent(db.Model):
    __tablename__ = "klijent"
    sifra_klijenta = db.Column(db.Integer, primary_key=True)
    ime = db.Column(db.String(50), nullable=False)
    prezime = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(100), nullable=True)
    telefon = db.Column(db.String(30), nullable=False)
    adresa = db.Column(db.String(150), nullable=True)


class Cvet(db.Model):
    __tablename__ = "cvet"
    sifra_cveta = db.Column(db.Integer, primary_key=True)
    naziv_cveta = db.Column(db.String(50), nullable=False)
    boja = db.Column(db.String(30), nullable=True)
    kolicina_na_stanju = db.Column(db.Integer, nullable=False)
    rezervisana_kolicina = db.Column(db.Integer, nullable=False)


class Buket(db.Model):
    __tablename__ = "buket"
    sifra_buketa = db.Column(db.Integer, primary_key=True)
    naziv_buketa = db.Column(db.String(80), nullable=False)
    opis = db.Column(db.String(255), nullable=True)
    cena = db.Column(db.Float, nullable=False)
    aktivan = db.Column(db.Boolean, nullable=False, default=True)


class SastavBuketa(db.Model):
    __tablename__ = "sastav_buketa"
    # složeni primarni ključ: dve kolone zajedno jednoznačno određuju red
    sifra_buketa = db.Column(db.Integer, primary_key=True)
    sifra_cveta = db.Column(db.Integer, primary_key=True)
    kolicina = db.Column(db.Integer, nullable=False)


class Narudzbina(db.Model):
    __tablename__ = "narudzbina"
    sifra_narudzbine = db.Column(db.Integer, primary_key=True)
    sifra_klijenta = db.Column(db.Integer, nullable=False)
    sifra_statusa = db.Column(db.Integer, nullable=False)
    datum_narudzbine = db.Column(db.DateTime, nullable=False)
    termin_isporuke = db.Column(db.DateTime, nullable=False)
    adresa_isporuke = db.Column(db.String(150), nullable=False)
    cena_dostave = db.Column(db.Float, nullable=False)


class StavkaNarudzbine(db.Model):
    __tablename__ = "stavka_narudzbine"
    sifra_narudzbine = db.Column(db.Integer, primary_key=True)
    sifra_buketa = db.Column(db.Integer, primary_key=True)
    kolicina = db.Column(db.Integer, nullable=False)
    cena = db.Column(db.Float, nullable=False)


class Placanje(db.Model):
    __tablename__ = "placanje"
    sifra_placanja = db.Column(db.Integer, primary_key=True)
    sifra_narudzbine = db.Column(db.Integer, nullable=False)
    datum_placanja = db.Column(db.DateTime, nullable=False)
    iznos = db.Column(db.Float, nullable=False)
    vrsta_placanja = db.Column(db.String(20), nullable=False)
    broj_racuna = db.Column(db.String(30), nullable=True)
