from flask import Flask, render_template
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import URL
from models import db, Buket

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


@app.route("/")
def pocetna():
    # READ: svi aktivni buketi iz baze
    upit = db.select(Buket).where(Buket.aktivan == True).order_by(Buket.naziv_buketa)
    buketi = db.session.scalars(upit).all()
    return render_template("katalog.html", buketi=buketi)
