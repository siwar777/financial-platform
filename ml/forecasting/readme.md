# Prévision de trésorerie (M1)

Prévoit les **entrées** et les **sorties** par semaine sur 13 semaines (≈ 90 jours), puis le **solde prévu**.
Modèle : XGBoost (un modèle global pour toutes les entreprises), avec les factures en attente comme variables.

## Fichiers

| Fichier                | Rôle                                                          |
| ---------------------- | ------------------------------------------------------------- |
| `prepare_series.py`    | Étape 1 : séries quotidiennes à partir de l'Excel (usage dev) |
| `01_exploration.ipynb` | Étape 2 : exploration et baselines                            |
| `02_modeles.ipynb`     | Étape 3 : Prophet et XGBoost contre la baseline               |
| `03_factures.ipynb`    | Étape 4 : ajout des factures clients                          |
| `forecast.py`          | **Étape 5 : module réutilisable par le backend**              |
| `test_forecast.py`     | Tests du module                                               |

## Utilisation (backend)

```python
from forecast import charger, prevoir, prevoir_tresorerie, resume_30_60_90

m_entrees = charger("ml/forecasting/modeles/prevision_entrees.joblib")
m_sorties = charger("ml/forecasting/modeles/prevision_sorties.joblib")

# transactions de UNE entreprise, déjà filtrées par tenant_id côté API
tresorerie = prevoir_tresorerie(m_entrees, m_sorties, transactions, solde_actuel,
                                fac_clients, fac_fournisseurs, secteur)
# colonnes : entrees, sorties, flux_net, solde_prevu (une ligne par semaine)

resume_30_60_90(prevoir(m_entrees, transactions, fac_clients, secteur))
```

## Données attendues (DataFrames pandas)

- **transactions** : `date_operation`, `montant_tnd` (positif = entrée), `categorie` (optionnel, « Virement interne » est exclu), `tenant_id` (pour l'entraînement).
- **factures** (optionnel mais conseillé) : `date_emission`, `date_echeance`, `date_paiement` (vide si non payée), `montant_ttc_tnd`, `tenant_id`. Factures clients pour les entrées, fournisseurs pour les sorties.
- Minimum **8 semaines** d'historique par entreprise.

## Entraîner et évaluer (dev)

```
python ml/forecasting/forecast.py
```

Évalue sur les 13 dernières semaines (comparaison à la baseline) puis sauvegarde les modèles dans `ml/forecasting/modeles/`.

## Résultats sur le dataset (médiane de 25 entreprises, 13 semaines de test)

|                    | WAPE par semaine | Erreur sur le total 90 jours |
| ------------------ | ---------------- | ---------------------------- |
| Entrées : baseline | 0,335            | 0,139                        |
| Entrées : modèle   | 0,343            | 0,092                        |
| Sorties : baseline | 0,431            | 0,148                        |
| Sorties : modèle   | 0,438            | 0,097                        |

Le modèle est **meilleur que la baseline sur le total à 90 jours**, mais **pas sur la semaine prise isolément**. Une seule période de test.

## Limites connues

- La dernière semaine incomplète est ignorée (détectée avec la date de la dernière transaction).
- Seules les entrées et sorties sont prévues ; le risque de tension (M3) et la simulation « et si ? » (F-12) restent à faire.
- Le dataset est fictif : les performances sur de vraies données peuvent différer.
- Les factures doivent être disponibles dans la plateforme, sinon il faut entraîner un modèle sans factures (`entrainer(..., factures=None)`), un peu moins précis.
