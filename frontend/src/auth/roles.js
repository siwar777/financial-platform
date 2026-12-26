/** Mirrors backend/app/core/roles.py. The API enforces rights; this only shapes the menus. */
export const ROLES = {
  PLATFORM: 'Administrateur de la plateforme',
  ADMIN: "Administrateur d'entreprise",
  FINANCE: 'Responsable financier',
  ACCOUNTANT: 'Comptable',
};

const TENANT = [ROLES.ADMIN, ROLES.FINANCE, ROLES.ACCOUNTANT];
const MANAGERS = [ROLES.ADMIN, ROLES.FINANCE];

export const PAGES = [
  { path: '/tableau-de-bord', label: 'Tableau de bord', roles: TENANT },
  { path: '/transactions', label: 'Transactions', roles: TENANT },
  { path: '/import', label: 'Importer un relevé', roles: TENANT },
  { path: '/comptes', label: 'Comptes bancaires', roles: TENANT },
  { path: '/previsions', label: 'Prévisions', roles: MANAGERS },
  { path: '/anomalies', label: 'Anomalies', roles: TENANT },
  { path: '/assistant', label: 'Assistant', roles: MANAGERS },
  { path: '/utilisateurs', label: 'Utilisateurs', roles: [ROLES.ADMIN] },
  { path: '/journal', label: 'Journal d’audit', roles: [ROLES.ADMIN] },
  { path: '/plateforme/entreprises', label: 'Entreprises', roles: [ROLES.PLATFORM] },
  { path: '/plateforme/journal', label: 'Journal d’audit', roles: [ROLES.PLATFORM] },
];

export const pagesFor = (role) => PAGES.filter((p) => p.roles.includes(role));
export const homeFor = (role) => pagesFor(role)[0]?.path ?? '/connexion';
export const canManageAccounts = (role) => MANAGERS.includes(role);
export const canExport = (role) => MANAGERS.includes(role);
