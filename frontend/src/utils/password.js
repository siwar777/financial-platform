/** Same rules as the backend (check_password_strength). Returns a message, or null if valid. */
export function passwordProblem(password) {
  if (password.length < 8) return 'Au moins 8 caractères.';
  if (new TextEncoder().encode(password).length > 72) return 'Mot de passe trop long (72 octets maximum).';
  if (!/\p{L}/u.test(password) || !/\p{Nd}/u.test(password)) return 'Au moins une lettre et un chiffre.';
  return null;
}
