import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { canExport } from '../auth/roles';
import { Field, Notice, PageHeader, Pagination, Status } from '../components/ui';
import { useAsync } from '../components/useAsync';
import { download, toCsv } from '../utils/csv';
import { amount, day, signed } from '../utils/format';

const FILTERS = ['search', 'date_from', 'date_to', 'amount_min', 'amount_max', 'category', 'account_id', 'type'];
const EXPORT_COLUMNS = ['date_operation', 'heure_operation', 'libelle', 'montant_tnd', 'categorie', 'mode_paiement', 'contrepartie', 'reference_bancaire', 'solde_apres_operation_tnd'];
const EXPORT_LIMIT = 20000;

export default function Transactions() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams(); // filters live in the URL
  const filters = Object.fromEntries(FILTERS.map((f) => [f, params.get(f) ?? '']));
  const sort_by = params.get('sort_by') ?? 'date';
  const order = params.get('order') ?? 'desc';
  const page = Math.max(1, Number(params.get('page')) || 1);

  const [search, setSearch] = useState(filters.search);
  const [exporting, setExporting] = useState(false);
  const [message, setMessage] = useState({ kind: 'info', text: '' });

  function update(changes, keepPage = false) {
    setParams((previous) => {
      const next = new URLSearchParams(previous);
      Object.entries(changes).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
      if (!keepPage) next.delete('page');
      return next;
    }, { replace: true });
  }

  // Wait for the user to stop typing before searching.
  useEffect(() => {
    if (search === filters.search) return undefined;
    const timer = setTimeout(() => update({ search }), 350);
    return () => clearTimeout(timer);
  }, [search]); // eslint-disable-line react-hooks/exhaustive-deps

  const categories = useAsync(() => api.categories());
  const accounts = useAsync(() => api.accounts());
  const query = { ...filters, sort_by, order };
  const state = useAsync((signal) => api.transactions({ ...query, page, page_size: 25 }, signal), [params.toString()]);
  const accountName = Object.fromEntries((accounts.data ?? []).map((a) => [a.compte_id, a.intitule]));

  async function exportCsv() {
    setExporting(true);
    setMessage({ kind: 'info', text: '' });
    try {
      const first = await api.transactions({ ...query, page: 1, page_size: 100 });
      if (first.total > EXPORT_LIMIT) throw new Error(`Export limité à ${EXPORT_LIMIT} lignes. Réduisez la période ou ajoutez un filtre.`);
      const items = [...first.items];
      for (let p = 2; p <= first.pages; p += 1) items.push(...(await api.transactions({ ...query, page: p, page_size: 100 })).items);
      download('transactions.csv', toCsv(EXPORT_COLUMNS, items));
      setMessage({ kind: 'success', text: `${items.length} ligne(s) exportée(s).` });
    } catch (e) {
      setMessage({ kind: 'error', text: e.message });
    } finally {
      setExporting(false);
    }
  }

  const header = (column, label, className) => (
    <th className={className} aria-sort={sort_by === column ? (order === 'asc' ? 'ascending' : 'descending') : 'none'}>
      <button className="sort" onClick={() => update({ sort_by: column, order: sort_by === column && order === 'desc' ? 'asc' : 'desc' })}>
        {label} {sort_by === column && (order === 'asc' ? '▲' : '▼')}
      </button>
    </th>
  );
  const input = (name, type = 'text', extra = {}) => (
    <input type={type} value={filters[name]} onChange={(e) => update({ [name]: e.target.value })} {...extra} />
  );

  return (
    <>
      <PageHeader title="Transactions"
        actions={canExport(user.role) && (
          <button className="secondary" onClick={exportCsv} disabled={exporting || !state.data?.total}>
            {exporting ? 'Export en cours…' : 'Exporter en CSV'}
          </button>
        )} />
      <Notice kind={message.kind}>{message.text}</Notice>

      <div className="filters">
        <Field label="Recherche"><input type="search" placeholder="Libellé, contrepartie, référence" maxLength={100} value={search} onChange={(e) => setSearch(e.target.value)} /></Field>
        <Field label="Du">{input('date_from', 'date')}</Field>
        <Field label="Au">{input('date_to', 'date')}</Field>
        <Field label="Montant min.">{input('amount_min', 'number', { min: 0, step: 'any' })}</Field>
        <Field label="Montant max.">{input('amount_max', 'number', { min: 0, step: 'any' })}</Field>
        <Field label="Catégorie">
          <select value={filters.category} onChange={(e) => update({ category: e.target.value })}>
            <option value="">Toutes</option>
            {(categories.data ?? []).map((c) => <option key={c}>{c}</option>)}
          </select>
        </Field>
        <Field label="Compte">
          <select value={filters.account_id} onChange={(e) => update({ account_id: e.target.value })}>
            <option value="">Tous</option>
            {(accounts.data ?? []).map((a) => <option key={a.compte_id} value={a.compte_id}>{a.intitule}</option>)}
          </select>
        </Field>
        <Field label="Sens">
          <select value={filters.type} onChange={(e) => update({ type: e.target.value })}>
            <option value="">Tous</option>
            <option value="credit">Encaissements</option>
            <option value="debit">Décaissements</option>
          </select>
        </Field>
        <button className="link" onClick={() => { setSearch(''); setParams({}, { replace: true }); }}>Effacer les filtres</button>
      </div>

      <Status state={state} empty={state.data?.total === 0} emptyText="Aucune transaction ne correspond à ces filtres.">
        {state.data && (
          <>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    {header('date', 'Date')}
                    {header('label', 'Libellé')}
                    <th>Catégorie</th>
                    <th>Compte</th>
                    {header('amount', 'Montant (TND)', 'num')}
                    <th className="num">Solde après</th>
                  </tr>
                </thead>
                <tbody>
                  {state.data.items.map((t) => (
                    <tr key={t.transaction_id}>
                      <td>{day(t.date_operation)}</td>
                      <td>{t.libelle}{t.contrepartie && <small>{t.contrepartie}</small>}</td>
                      <td>{t.categorie || <span className="muted">Non classé</span>}</td>
                      <td>{accountName[t.compte_id] ?? t.compte_id}</td>
                      <td className={`num ${Number(t.montant_tnd) < 0 ? 'out' : 'in'}`}>{signed(t.montant_tnd)}</td>
                      <td className="num">{t.solde_apres_operation_tnd == null ? '—' : amount(t.solde_apres_operation_tnd)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={state.data.page} pages={state.data.pages} total={state.data.total} onPage={(p) => update({ page: String(p) }, true)} />
          </>
        )}
      </Status>
    </>
  );
}
