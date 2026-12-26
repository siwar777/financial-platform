/** The API answers in English; the interface is in French. */
const MESSAGES = {
  'Incorrect email or password': 'E-mail ou mot de passe incorrect.',
  'Your company account is suspended': 'Le compte de votre entreprise est suspendu.',
  'Invalid or expired token': 'Votre session a expiré. Reconnectez-vous.',
  'Access denied': 'Accès refusé pour votre rôle ou votre compte.',
  'Too many requests, please try again later': 'Trop de tentatives. Réessayez dans un moment.',
  'This email is already registered': 'Cet e-mail est déjà utilisé.',
  'This company is already registered': 'Cette entreprise est déjà inscrite.',
  'This company or email is already registered': 'Cette entreprise ou cet e-mail est déjà inscrit.',
  'A company must keep at least one active administrator': 'Une entreprise doit garder au moins un administrateur actif.',
  'Nothing to update': 'Aucune modification à enregistrer.',
  'User not found': 'Utilisateur introuvable.',
  'Company not found': 'Entreprise introuvable.',
  'Account not found': 'Compte bancaire introuvable.',
  'Only .csv files are accepted': 'Seuls les fichiers .csv sont acceptés.',
  'The file is empty': 'Le fichier est vide.',
  'The file is too large (5 MB maximum)': 'Le fichier dépasse 5 Mo.',
  'date_from must be before date_to': 'La date de début doit précéder la date de fin.',
  'date is in the future': 'la date est dans le futur',
  'amount is zero': 'le montant est nul',
  'amount is missing': 'le montant est absent',
  'libelle is empty': 'le libellé est vide',
  'unusually large amount for this account': 'montant inhabituellement élevé pour ce compte',
};

const PATTERNS = [
  [/^Missing required column\(s\): (.*)$/, 'Colonnes obligatoires absentes : $1'],
  [/^Too many rows \((\d+) maximum\)$/, 'Trop de lignes ($1 maximum).'],
  [/^The file is not a valid CSV: (.*)$/, 'Le fichier n’est pas un CSV valide : $1'],
  [/^'(.*)' is not a valid amount$/, '« $1 » n’est pas un montant valide'],
  [/^'(.*)' is not an acceptable amount$/, '« $1 » est un montant hors limites'],
  [/^(?:(\w+): )?'(.*)' is not a valid (?:date|time).*$/, '$1 « $2 » : format non reconnu'],
  [/^duplicate of line (\d+)$/, 'doublon de la ligne $1'],
  [/^date is before the account's last transaction \((.*)\)$/, 'date antérieure à la dernière opération du compte ($1)'],
  [/^already imported.*$/, 'déjà importée'],
  [/^(\w+) is longer than (\d+) characters$/, '$1 dépasse $2 caractères'],
];

export function translate(message) {
  if (MESSAGES[message]) return MESSAGES[message];
  for (const [pattern, replacement] of PATTERNS) {
    if (pattern.test(message)) return message.replace(pattern, replacement).trim();
  }
  return message;
}

export function errorMessage(status, detail) {
  if (typeof detail === 'string') return translate(detail);
  if (Array.isArray(detail)) {
    const fields = [...new Set(detail.map((d) => d.loc?.at(-1)).filter(Boolean))];
    return `Vérifiez les champs suivants : ${fields.join(', ')}.`;
  }
  return status >= 500 ? 'Erreur du serveur. Réessayez.' : `La requête a échoué (code ${status}).`;
}
