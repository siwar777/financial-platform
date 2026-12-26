import { useState } from 'react';
import { api } from '../api/client';
import { Field, PageHeader, Pagination, Status } from '../components/ui';
import { useAsync } from '../components/useAsync';
import { dateTime } from '../utils/format';

const ACTIONS = {
  login_success: 'Connexion',
  login_failed: 'Échec de connexion',
  login_blocked: 'Connexion bloquée',
  company_registered: 'Inscription d’une entreprise',
  company_status_changed: 'Statut d’entreprise modifié',
  user_created: 'Utilisateur créé',
  user_updated: 'Utilisateur modifié',
  account_created: 'Compte bancaire créé',
  transactions_imported: 'Import de transactions',
  assistant_question: 'Question à l’assistant',
};

export default function Audit({ platform = false }) {
  const [filters, setFilters] = useState({ action: '', date_from: '', date_to: '', tenant_id: '' });
  const [page, setPage] = useState(1);
  const companies = useAsync(async () => (platform ? api.companies() : []));
  const state = useAsync(
    (signal) => (platform ? api.adminAudit : api.audit)({ ...filters, page, page_size: 25 }, signal),
    [JSON.stringify(filters), page, platform],
  );
  const set = (name) => (e) => { setFilters({ ...filters, [name]: e.target.value }); setPage(1); };
  const companyName = Object.fromEntries((companies.data ?? []).map((c) => [c.tenant_id, c.raison_sociale]));

  return (
    <>
      <PageHeader title="Journal d’audit">Connexions et actions sensibles, de la plus récente à la plus ancienne.</PageHeader>
      <div className="filters">
        {platform && (
          <Field label="Entreprise">
            <select value={filters.tenant_id} onChange={set('tenant_id')}>
              <option value="">Toutes</option>
              {(companies.data ?? []).map((c) => <option key={c.tenant_id} value={c.tenant_id}>{c.raison_sociale}</option>)}
            </select>
          </Field>
        )}
        <Field label="Action">
          <select value={filters.action} onChange={set('action')}>
            <option value="">Toutes</option>
            {Object.entries(ACTIONS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </Field>
        <Field label="Du"><input type="date" value={filters.date_from} onChange={set('date_from')} /></Field>
        <Field label="Au"><input type="date" value={filters.date_to} onChange={set('date_to')} /></Field>
      </div>
      <Status state={state} empty={state.data?.total === 0} emptyText="Aucun événement pour ces filtres.">
        {state.data && (
          <>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Date</th><th>Action</th><th>Utilisateur</th>{platform && <th>Entreprise</th>}<th>Détails</th><th>Adresse IP</th></tr></thead>
                <tbody>
                  {state.data.items.map((e) => (
                    <tr key={e.audit_id}>
                      <td>{dateTime(e.created_at)}</td>
                      <td>{ACTIONS[e.action] ?? e.action}</td>
                      <td>{e.user_email ?? '—'}</td>
                      {platform && <td>{companyName[e.tenant_id] ?? e.tenant_id ?? '—'}</td>}
                      <td className="details">{Object.entries(e.details ?? {}).map(([k, v]) => `${k} : ${Array.isArray(v) ? v.join(', ') : v}`).join(' ; ') || '—'}</td>
                      <td>{e.ip_address ?? '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pages={Math.ceil(state.data.total / state.data.page_size)} total={state.data.total} onPage={setPage} />
          </>
        )}
      </Status>
    </>
  );
}
