const tnd = new Intl.NumberFormat('fr-TN', { minimumFractionDigits: 3, maximumFractionDigits: 3 });
const compact = new Intl.NumberFormat('fr-FR', { notation: 'compact', maximumFractionDigits: 1 });

/** 12500 -> "12 500,000" (the currency is added by the caller or the column header). */
export const amount = (value) => tnd.format(Number(value ?? 0)).replace(/\./g, '\u202f');
export const money = (value) => `${amount(value)} TND`;
export const signed = (value) => (Number(value) > 0 ? `+${amount(value)}` : amount(value));
export const short = (value) => compact.format(Number(value ?? 0));

/** "2026-11-03" -> "03/11/2026", without any time zone conversion. */
export function day(iso) {
  if (!iso) return '—';
  const [y, m, d] = String(iso).slice(0, 10).split('-');
  return `${d}/${m}/${y}`;
}

export function dateTime(iso) {
  if (!iso) return '—';
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? '—'
    : date.toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' });
}

const MONTHS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'];

/** "2026-11" -> "nov. 26" */
export function month(key) {
  const [y, m] = key.split('-');
  return `${MONTHS[Number(m) - 1]} ${y.slice(2)}`;
}

/** Date range for a preset, relative to the LAST month that has data ("YYYY-MM"). */
export function periodRange(preset, lastMonth) {
  if (!lastMonth || preset === 'all') return {};
  const [y, m] = lastMonth.split('-').map(Number);
  const iso = (date) => date.toISOString().slice(0, 10);
  const end = iso(new Date(Date.UTC(y, m, 0)));
  if (preset === 'month') return { date_from: iso(new Date(Date.UTC(y, m - 1, 1))), date_to: end };
  if (preset === 'year') return { date_from: `${y}-01-01`, date_to: end };
  if (preset === '12m') return { date_from: iso(new Date(Date.UTC(y, m - 12, 1))), date_to: end };
  return {};
}
