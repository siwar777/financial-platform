# ML : détection d'anomalies et classification des dépenses

## M4 : classification des dépenses
- Modèle : TF-IDF (mots et paires de mots) + régression logistique, sur le texte "sens + libellé".
- Test sur 20 % des données (11 786 transactions), 24 catégories.
- Résultat : exactitude 1.0, F1 macro 1.0 (objectif : 0,80).
- Sans le sens (Débit/Crédit) : 15 erreurs, toutes sur les effets de commerce.
- Fichier : classification.py, modèle dans models/.

## M2 : détection d'anomalies
- 4 règles (heure, doublon, bénéficiaire inconnu, montant aberrant) appliquées entreprise par entreprise.
- Résultat : rappel 0,909, précision 0,952, 816 alertes pour 855 anomalies injectées (objectif de rappel : 0,70).
- Isolation Forest (comparaison) : rappel 0,615 sur les montants aberrants, précision 0,251. Moins bon que la règle d'écart de montant.
- Gravité (Faible, Moyenne, Élevée) : bonne dans 79,4 % des cas.
- Fichier : anomalies.py (fonctions detecter_anomalies et detecter_toutes).

## Limites
- Données fictives générées avec des modèles fixes : les scores parfaits sont trop optimistes pour de vraies données.
- Les seuils des règles et de la gravité ont été choisis sur les mêmes données que l'évaluation.
