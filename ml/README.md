# ML : détection d'anomalies et classification des dépenses

## M4 : classification des dépenses
- Modèle : TF-IDF (mots et paires de mots) + régression logistique, sur le texte "sens + libellé".
- Test sur 20 % des données (11 786 transactions), 24 catégories.
- Résultat : exactitude 1.0, F1 macro 1.0 (objectif : 0,80).
- Sans le sens (Débit/Crédit) : 15 erreurs, toutes sur les effets de commerce.
- Fichier : classification.py, modèle dans models/.

## M2 : détection d'anomalies
- 4 règles (heure, doublon, bénéficiaire inconnu, montant aberrant) appliquées entreprise par entreprise.
- Résultat : rappel 0,899, précision 0,875, 879 alertes pour 855 anomalies injectées (objectif de rappel : 0,70). Le montant est comparé aux autres opérations du même type (catégorie + deux premiers mots du libellé), pour ne pas dépendre de la colonne sous_categorie, absente d'un fichier importé.
- Isolation Forest (comparaison) : rappel 0,615 sur les montants aberrants, précision 0,251. Moins bon que la règle d'écart de montant.
- Gravité (Faible, Moyenne, Élevée) : bonne dans 79,4 % des cas.
- Fichier : anomalies.py (fonctions detecter_anomalies et detecter_toutes).

## Limites
- Données fictives générées avec des modèles fixes : les scores parfaits sont trop optimistes pour de vraies données.
- Les seuils des règles et de la gravité ont été choisis sur les mêmes données que l'évaluation.

## Organisation
- classification/ : classification.py (M4), mod�le .joblib, notebooks 01 et 02
- anomaly_detection/ : anomalies.py (M2), notebook 03
- Les notebooks ont �t� �crits avant le rangement dans ces dossiers : leurs chemins relatifs (../) ne sont plus � jour, seuls les fichiers .py font foi.
