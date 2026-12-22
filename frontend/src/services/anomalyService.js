// Données fictives : à remplacer par les résultats du modèle de détection (M2).
export const getAnomalies = () => [
  { id: 1, date: '2026-12-09', libelle: 'Virement fournisseur inconnu', montant: -14500, gravite: 'Élevée', raison: 'Montant inhabituel', statut: 'À vérifier' },
  { id: 2, date: '2026-12-12', libelle: 'Internet bureau', montant: -120, gravite: 'Moyenne', raison: 'Doublon possible', statut: 'À vérifier' },
  { id: 3, date: '2026-12-13', libelle: 'Retrait carte', montant: -900, gravite: 'Faible', raison: 'Paiement à 3 h du matin', statut: 'À vérifier' },
];
