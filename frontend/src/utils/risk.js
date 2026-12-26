/** F-11: cash-strain risk, a simple rule on one forecast horizon (not a trained model). */
export function riskLevel({ balance, low }) {
  if (balance < 0) return { level: 'high', label: 'Élevé', tone: 'out' };
  if (low < 0) return { level: 'medium', label: 'Moyen', tone: 'warn' };
  return { level: 'low', label: 'Faible', tone: 'in' };
}

const ORDER = ['low', 'medium', 'high'];

/** Worst horizon; on a tie, the earliest one. */
export function worstRisk(horizons) {
  return horizons
    .map((h) => ({ ...riskLevel(h), days: h.days, date: h.date }))
    .reduce((worst, r) => (ORDER.indexOf(r.level) > ORDER.indexOf(worst.level) ? r : worst));
}