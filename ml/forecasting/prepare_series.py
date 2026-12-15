import pandas as pd
from pathlib import Path

# Racine du projet = 2 dossiers au-dessus de ce script (ml/forecasting -> racine)
RACINE = Path(__file__).resolve().parents[2]
fichier = RACINE / "data" / "raw" / "dataset_plateforme_financiere_tunisie.xlsx"
sortie = RACINE / "data" / "processed" / "series_quotidiennes.csv"
sortie.parent.mkdir(parents=True, exist_ok=True)

# 1. Charger les données
tx = pd.read_excel(fichier, sheet_name="transactions")
comptes = pd.read_excel(fichier, sheet_name="comptes_bancaires")

# 2. Séparer entrées et sorties (sans les virements internes)
tx_flux = tx[tx["categorie"] != "Virement interne"]
tx_flux = tx_flux.assign(
    entrees=tx_flux["montant_tnd"].clip(lower=0),    # montants positifs
    sorties=-tx_flux["montant_tnd"].clip(upper=0),   # montants négatifs, rendus positifs
)

# 3. Total par entreprise et par jour
jour = tx_flux.groupby(["tenant_id", "date_operation"])[["entrees", "sorties"]].sum()

# 4. Ajouter les jours sans opération (valeur 0)
tous_les_jours = pd.date_range("2024-11-01", "2026-10-31")
index_complet = pd.MultiIndex.from_product(
    [sorted(tx["tenant_id"].unique()), tous_les_jours],
    names=["tenant_id", "date_operation"],
)
jour = jour.reindex(index_complet, fill_value=0).reset_index()
jour["flux_net"] = jour["entrees"] - jour["sorties"]

# 5. Calculer le solde : solde de départ + cumul des mouvements
solde_depart = comptes.groupby("tenant_id")["solde_initial"].sum()
mouvement = tx.groupby(["tenant_id", "date_operation"])["montant_tnd"].sum()   # avec virements internes
jour["mouvement"] = mouvement.reindex(index_complet, fill_value=0).values
jour["solde_fin"] = jour.groupby("tenant_id")["mouvement"].cumsum() + jour["tenant_id"].map(solde_depart)
jour = jour.drop(columns="mouvement")

# 6. Sauvegarder
jour.to_csv(sortie, index=False)

# 7. Vérifications simples
print("Lignes :", len(jour), "(attendu : 25 x 730 = 18250)")
print("Valeurs manquantes :", jour.isna().sum().sum())

solde_reel = tx.sort_values(["date_operation", "heure_operation", "transaction_id"]).groupby("compte_id").tail(1)
solde_reel = solde_reel.groupby("tenant_id")["solde_apres_operation_tnd"].sum()
solde_calcule = jour[jour["date_operation"] == "2026-10-31"].set_index("tenant_id")["solde_fin"]
print("Écart max sur le solde final :", (solde_calcule - solde_reel).abs().max())