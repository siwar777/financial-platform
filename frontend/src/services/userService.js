import { ROLES } from '../utils/roles';

// Données fictives : à remplacer par l'API de gestion des utilisateurs.
export const getUtilisateurs = () => [
  { id: 1, nom: 'Responsable de l’entreprise', email: 'demo@entreprise.tn', role: ROLES.ADMIN, actif: true },
  { id: 2, nom: 'Sami Ben Ali', email: 'finance@entreprise.tn', role: ROLES.FINANCE, actif: true },
  { id: 3, nom: 'Lina Trabelsi', email: 'comptable@entreprise.tn', role: ROLES.COMPTA, actif: true },
];
