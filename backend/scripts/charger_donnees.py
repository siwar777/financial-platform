"""Charge les CSV du groupe dans une NOUVELLE base locale. L'ancienne base n'est pas modifiee.
Depuis le dossier financial-platform :  python backend\scripts\charger_donnees.py "C:\\chemin\\vers\\dataset\\raw" """
import re, sys
from pathlib import Path

import bcrypt
import pandas as pd
from sqlalchemy import BigInteger, Date, DateTime, Numeric, Text, create_engine, text
from sqlalchemy.engine import make_url

BASE = "financial_platform_groupe"
env = Path.cwd() / "backend" / ".env"
if not env.exists() or len(sys.argv) != 2:
    raise SystemExit('Depuis financial-platform : python backend\scripts\charger_donnees.py "dossier_des_csv"')
dossier = Path(sys.argv[1])
tables = ["entreprises", "utilisateurs", "comptes_bancaires", "transactions", "categories", "clients", "fournisseurs", "factures"]
manquants = [t for t in tables if not (dossier / f"{t}.csv").exists()]
if manquants:
    raise SystemExit(f"CSV introuvables dans {dossier} : {manquants} (as-tu extrait le zip ?)")

conf = env.read_text(encoding="utf-8")
url = make_url(re.search(r"^DATABASE_URL=(.+)$", conf, re.M).group(1).strip())
admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
with admin.connect() as c:
    if c.execute(text("SELECT 1 FROM pg_database WHERE datname = :d"), {"d": BASE}).scalar():
        raise SystemExit(f"La base {BASE} existe deja : rien n'a ete modifie.")

def lire(nom):
    try:
        df = pd.read_csv(dossier / f"{nom}.csv", dtype=str, encoding="utf-8-sig")
    except UnicodeDecodeError:
        df = pd.read_csv(dossier / f"{nom}.csv", dtype=str, encoding="cp1252")
    for col in df.columns:
        df[col] = df[col].str.strip()
    return df.replace("", None)

def dates(s):
    d = pd.to_datetime(s, format="ISO8601", errors="coerce")
    reste = d.isna() & s.notna()
    d[reste] = pd.to_datetime(s[reste], format="mixed", dayfirst=True, errors="coerce")
    return d

data, types = {}, {}
for nom in tables:
    df, t = lire(nom), {}
    for col in df.columns:
        avant = df[col].notna().sum()
        if col.endswith("_id") or col in ("effectif", "delai_paiement_jours", "anomalie_injectee"):
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64"); t[col] = BigInteger
        elif re.search(r"montant|solde|capital|decouvert|taux|timbre", col):
            df[col] = pd.to_numeric(df[col].str.replace(r"\s", "", regex=True).str.replace(",", "."), errors="coerce"); t[col] = Numeric(18, 3)
        elif col == "derniere_connexion":
            df[col] = dates(df[col]); t[col] = DateTime
        elif col.startswith("date_"):
            df[col] = dates(df[col]).dt.date; t[col] = Date
        else:
            t[col] = Text
        perdu = avant - df[col].notna().sum()
        if perdu:
            print(f"ATTENTION {nom}.{col} : {perdu} valeur(s) illisible(s), laissee(s) vide(s)")
    data[nom], types[nom] = df, t

for nom, cle in [("entreprises", "tenant_id"), ("utilisateurs", "user_id"), ("comptes_bancaires", "compte_id"), ("transactions", "transaction_id")]:
    n = len(data[nom])
    requis = [cle] + (["tenant_id", "compte_id", "date_operation", "montant_tnd"] if nom == "transactions" else [])
    data[nom] = data[nom].dropna(subset=requis).drop_duplicates(subset=cle)
    if len(data[nom]) != n:
        print(f"{nom} : {n - len(data[nom])} ligne(s) ecartee(s) (doublon d'identifiant ou valeur obligatoire vide)")
data["utilisateurs"]["email"] = data["utilisateurs"]["email"].str.lower()

with admin.connect() as c:
    c.execute(text(f"CREATE DATABASE {BASE}"))
new_url = url.set(database=BASE)
engine = create_engine(new_url)
with engine.begin() as c:
    c.execute(text("CREATE SCHEMA core"))
    for nom in tables:
        print(f"Chargement de {nom} : {len(data[nom])} lignes...")
        data[nom].to_sql(nom, c, schema="core", index=False, dtype=types[nom], chunksize=5000, method="multi")
    for f in sorted((Path.cwd() / "backend" / "sql").glob("*.sql")):
        c.exec_driver_sql(f.read_text(encoding="utf-8"))
    h = c.execute(text("SELECT mot_de_passe_hash FROM core.utilisateurs WHERE role = 'Responsable financier' LIMIT 1")).scalar()
    if not bcrypt.checkpw(b"Test1234!", h.encode()):  # base locale de test seulement
        c.execute(text("UPDATE core.utilisateurs SET mot_de_passe_hash = :h"),
                  {"h": bcrypt.hashpw(b"Test1234!", bcrypt.gensalt(10)).decode()})
        print("Mots de passe de la base LOCALE remplaces par Test1234!")
    email = c.execute(text("SELECT email FROM core.utilisateurs WHERE role = 'Responsable financier' AND tenant_id = 1 LIMIT 1")).scalar()

env.write_text(re.sub(r"^DATABASE_URL=.+$", lambda _: "DATABASE_URL=" + new_url.render_as_string(hide_password=False), conf, flags=re.M), encoding="utf-8")
print(f"SAYE : base {BASE} prete. Login : {email} / Test1234!")
