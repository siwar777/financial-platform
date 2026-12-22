export const ROLES = {
  ADMIN: 'Administrateur d’entreprise',
  FINANCE: 'Responsable financier',
  COMPTA: 'Comptable',
};

const TOUS = Object.values(ROLES);

// Menu unique : chaque entrée indique les rôles autorisés.
// Cette règle masque seulement l'interface : l'API doit refuser aussi les accès.
export const MENU = [
  { to: '/', label: 'Tableau de bord', roles: TOUS, end: true },
  { to: '/transactions', label: 'Transactions', roles: TOUS },
  { to: '/import', label: 'Importer', roles: TOUS },
  { to: '/previsions', label: 'Prévisions', roles: [ROLES.ADMIN, ROLES.FINANCE] },
  { to: '/anomalies', label: 'Anomalies', roles: TOUS },
  { to: '/assistant', label: 'Assistant', roles: [ROLES.ADMIN, ROLES.FINANCE] },
  { to: '/utilisateurs', label: 'Utilisateurs', roles: [ROLES.ADMIN] },
];
