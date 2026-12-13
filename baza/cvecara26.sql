SET NAMES utf8mb4;
-- Baza "cvecara26" za projekat "Latica" (online poručivanje buketa)
-- Zasnovana na ER modelu; koristi se 8 od 15 tabela (obrada narudžbina).
-- Uvoz: phpMyAdmin -> kartica "Uvoz" (Import) -> izaberi ovaj fajl -> Izvrši.

DROP DATABASE IF EXISTS cvecara26;
CREATE DATABASE cvecara26 CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE cvecara26;

-- Šifrarnik statusa narudžbine
CREATE TABLE status (
    sifra_statusa INT AUTO_INCREMENT PRIMARY KEY,
    naziv_statusa VARCHAR(30) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE klijent (
    sifra_klijenta INT AUTO_INCREMENT PRIMARY KEY,
    ime VARCHAR(50) NOT NULL,
    prezime VARCHAR(50) NOT NULL,
    email VARCHAR(100),
    telefon VARCHAR(30) NOT NULL,
    adresa VARCHAR(150)
) ENGINE=InnoDB;

-- Zalihe cveća
CREATE TABLE cvet (
    sifra_cveta INT AUTO_INCREMENT PRIMARY KEY,
    naziv_cveta VARCHAR(50) NOT NULL,
    boja VARCHAR(30),
    kolicina_na_stanju INT NOT NULL DEFAULT 0,
    rezervisana_kolicina INT NOT NULL DEFAULT 0,
    CHECK (kolicina_na_stanju >= 0),
    CHECK (rezervisana_kolicina >= 0)
) ENGINE=InnoDB;

-- Katalog buketa (buket se deaktivira, ne briše)
CREATE TABLE buket (
    sifra_buketa INT AUTO_INCREMENT PRIMARY KEY,
    naziv_buketa VARCHAR(80) NOT NULL,
    opis VARCHAR(255),
    cena DECIMAL(10,2) NOT NULL,
    aktivan TINYINT(1) NOT NULL DEFAULT 1,
    CHECK (cena > 0)
) ENGINE=InnoDB;

-- Od kog cveća se buket sastoji
CREATE TABLE sastav_buketa (
    sifra_buketa INT NOT NULL,
    sifra_cveta INT NOT NULL,
    kolicina INT NOT NULL,
    PRIMARY KEY (sifra_buketa, sifra_cveta),
    FOREIGN KEY (sifra_buketa) REFERENCES buket (sifra_buketa),
    FOREIGN KEY (sifra_cveta) REFERENCES cvet (sifra_cveta),
    CHECK (kolicina > 0)
) ENGINE=InnoDB;

CREATE TABLE narudzbina (
    sifra_narudzbine INT AUTO_INCREMENT PRIMARY KEY,
    sifra_klijenta INT NOT NULL,
    sifra_statusa INT NOT NULL,
    datum_narudzbine DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    termin_isporuke DATETIME NOT NULL,
    adresa_isporuke VARCHAR(150) NOT NULL,
    cena_dostave DECIMAL(10,2) NOT NULL DEFAULT 0,
    FOREIGN KEY (sifra_klijenta) REFERENCES klijent (sifra_klijenta),
    FOREIGN KEY (sifra_statusa) REFERENCES status (sifra_statusa)
) ENGINE=InnoDB;

-- Stavke se brišu zajedno sa narudžbinom
CREATE TABLE stavka_narudzbine (
    sifra_narudzbine INT NOT NULL,
    sifra_buketa INT NOT NULL,
    kolicina INT NOT NULL,
    cena DECIMAL(10,2) NOT NULL,
    PRIMARY KEY (sifra_narudzbine, sifra_buketa),
    FOREIGN KEY (sifra_narudzbine) REFERENCES narudzbina (sifra_narudzbine) ON DELETE CASCADE,
    FOREIGN KEY (sifra_buketa) REFERENCES buket (sifra_buketa),
    CHECK (kolicina > 0)
) ENGINE=InnoDB;

-- Uplate i povraćaji (narudžbina sa plaćanjem se ne može obrisati)
CREATE TABLE placanje (
    sifra_placanja INT AUTO_INCREMENT PRIMARY KEY,
    sifra_narudzbine INT NOT NULL,
    datum_placanja DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    iznos DECIMAL(10,2) NOT NULL,
    vrsta_placanja VARCHAR(20) NOT NULL,
    broj_racuna VARCHAR(30),
    FOREIGN KEY (sifra_narudzbine) REFERENCES narudzbina (sifra_narudzbine)
) ENGINE=InnoDB;

-- ---------- Probni podaci ----------
INSERT INTO status (naziv_statusa) VALUES
    ('Primljena'), ('Plaćena'), ('U pripremi'), ('Isporučena'), ('Otkazana');

INSERT INTO cvet (naziv_cveta, boja, kolicina_na_stanju) VALUES
    ('Ruža', 'crvena', 100),
    ('Ruža', 'bela', 60),
    ('Tulipan', 'žuta', 80),
    ('Frezija', 'bela', 50),
    ('Gerber', 'narandžasta', 40),
    ('Ljiljan', 'roze', 30);

INSERT INTO buket (naziv_buketa, opis, cena) VALUES
    ('Crvena strast', '11 crvenih ruža', 3500.00),
    ('Beli šapat', '9 belih ruža i frezije', 3200.00),
    ('Prolećno jutro', '15 žutih tulipana', 2800.00),
    ('Sunčan dan', 'Gerberi i frezije', 2400.00),
    ('Nežnost', 'Ljiljani i bele ruže', 4200.00);

INSERT INTO sastav_buketa (sifra_buketa, sifra_cveta, kolicina) VALUES
    (1, 1, 11),
    (2, 2, 9), (2, 4, 5),
    (3, 3, 15),
    (4, 5, 7), (4, 4, 5),
    (5, 6, 5), (5, 2, 6);

INSERT INTO klijent (ime, prezime, email, telefon, adresa) VALUES
    ('Ana', 'Jović', 'ana@example.com', '0601234567', 'Knez Mihailova 10, Beograd'),
    ('Marko', 'Ilić', NULL, '0647654321', 'Bulevar kralja Aleksandra 5, Beograd');
