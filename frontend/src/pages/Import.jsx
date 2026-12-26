import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { translate } from '../api/errors';
import { useAuth } from '../auth/AuthContext';
import { canManageAccounts } from '../auth/roles';
import { Field, Notice, PageHeader, Status } from '../components/ui';
import { useAsync } from '../components/useAsync';
import { download } from '../utils/csv';
import { money } from '../utils/format';

export default function Import() {
  const { user } = useAuth();
  const accounts = useAsync(() => api.accounts());
  const [accountId, setAccountId] = useState('');
  const [file, setFile] = useState(null);
  const [report, setReport] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const fileInput = useRef(null);
  const selected = accountId || String(accounts.data?.[0]?.compte_id ?? '');

  const reset = () => { setReport(null); setError(''); };

  async function send(dryRun) {
    setBusy(true);
    setError('');
    try {
      const result = await api.importTransactions(selected, file, dryRun);
      setReport(result);
      if (!dryRun) { setFile(null); if (fileInput.current) fileInput.current.value = ''; }
    } catch (e) {
      setReport(null);
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function template() {
    try { download('modele_transactions.csv', await api.importTemplate()); } catch (e) { setError(e.message); }
  }

  return (
    <>
      <PageHeader title="Importer un relevé" actions={<button className="secondary" onClick={template}>Télécharger le modèle CSV</button>}>
        Le fichier est d’abord contrôlé. Rien n’est enregistré avant votre confirmation.
      </PageHeader>
      <Notice kind="error">{error}</Notice>

      <Status state={accounts} empty={accounts.data?.length === 0}
        emptyText={canManageAccounts(user.role)
          ? <>Il faut d’abord un compte bancaire. <Link to="/comptes">Ajouter un compte</Link></>
          : 'Aucun compte bancaire. Demandez à un administrateur ou au responsable financier d’en ajouter un.'}>
        <form className="panel row" onSubmit={(e) => { e.preventDefault(); send(true); }}>
          <Field label="Compte">
            <select value={selected} disabled={busy} onChange={(e) => { setAccountId(e.target.value); reset(); }}>
              {(accounts.data ?? []).map((a) => <option key={a.compte_id} value={a.compte_id}>{a.intitule} ({a.banque})</option>)}
            </select>
          </Field>
          <Field label="Fichier CSV" hint="5 Mo et 20 000 lignes au maximum.">
            <input ref={fileInput} type="file" accept=".csv" required disabled={busy} onChange={(e) => { setFile(e.target.files[0] ?? null); reset(); }} />
          </Field>
          <button disabled={!file || busy}>{busy ? 'Traitement…' : 'Contrôler le fichier'}</button>
        </form>
      </Status>

      {report && <Report report={report} busy={busy} canConfirm={Boolean(file)} onConfirm={() => send(false)} />}
    </>
  );
}

function Report({ report, busy, canConfirm, onConfirm }) {
  return (
    <section className="panel" aria-live="polite">
      <h2>{report.dry_run ? 'Résultat du contrôle' : 'Import terminé'}</h2>
      {!report.dry_run && <Notice kind="success">{report.imported} transaction(s) enregistrée(s). <Link to="/transactions">Voir les transactions</Link></Notice>}
      <dl className="stats">
        <div><dt>Lignes lues</dt><dd>{report.total_rows}</dd></div>
        <div><dt>Valides</dt><dd className="in">{report.valid_rows}</dd></div>
        <div><dt>Rejetées</dt><dd className={report.rejected_rows ? 'out' : undefined}>{report.rejected_rows}</dd></div>
        <div><dt>À vérifier</dt><dd>{report.warning_rows}</dd></div>
        <div><dt>Encaissements</dt><dd className="in">{money(report.revenue)}</dd></div>
        <div><dt>Décaissements</dt><dd className="out">{money(report.expenses)}</dd></div>
      </dl>
      {report.ignored_columns.length > 0 && <Notice>Colonnes ignorées : {report.ignored_columns.join(', ')}</Notice>}

      {report.dry_run && canConfirm && report.valid_rows > 0 && (
        <p><button onClick={onConfirm} disabled={busy}>Importer {report.valid_rows} ligne(s) valide(s)</button>
          {report.rejected_rows > 0 && <span className="muted"> Les lignes rejetées ne seront pas importées.</span>}</p>
      )}

      {report.rejected.length > 0 && (
        <>
          <h3>Lignes rejetées</h3>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Ligne</th><th>Libellé</th><th>Motif</th></tr></thead>
              <tbody>
                {report.rejected.map((r) => (
                  <tr key={r.line}><td>{r.line}</td><td>{r.data.libelle || '—'}</td><td>{r.errors.map(translate).join(' ; ')}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {report.warnings.length > 0 && (
        <>
          <h3>Lignes à vérifier</h3>
          <ul>{report.warnings.map((w) => <li key={w.line}>Ligne {w.line} : {w.warnings.map(translate).join(' ; ')}</li>)}</ul>
        </>
      )}
      {report.report_truncated && <Notice>Seules les 200 premières lignes de chaque liste sont affichées.</Notice>}
    </section>
  );
}
