import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Bar, CartesianGrid, ComposedChart, Legend, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../api/client';
import { Notice, PageHeader, Status } from '../components/ui';
import { useAsync } from '../components/useAsync';
import { amount, money, month, periodRange, short, signed } from '../utils/format';

const PERIODS = [['12m', '12 derniers mois'], ['month', 'Dernier mois'], ['year', 'Année en cours'], ['all', 'Tout'], ['custom', 'Dates choisies']];

export default function Dashboard() {
  const history = useAsync((signal) => api.monthly({}, signal));
  const [period, setPeriod] = useState('12m');
  const [custom, setCustom] = useState({ date_from: '', date_to: '' });
  const [type, setType] = useState('debit');

  // Presets are relative to the last month with data, like the assistant does.
  const lastMonth = history.data?.at(-1)?.month;
  const range = period === 'custom' ? custom : periodRange(period, lastMonth);
  const key = `${range.date_from ?? ''}|${range.date_to ?? ''}|${lastMonth ?? ''}`;

  const data = useAsync(async (signal) => {
    if (!history.data) return null;
    const [summary, months] = await Promise.all([api.summary(range, signal), api.monthly(range, signal)]);
    return { summary, months };
  }, [key, Boolean(history.data)]);
  const categories = useAsync(
    async (signal) => (history.data ? api.byCategory({ ...range, type }, signal) : null),
    [key, type, Boolean(history.data)],
  );

  const view = history.error ? history : data;

  return (
    <>
      <PageHeader title="Tableau de bord">Montants en dinars tunisiens (TND).</PageHeader>

      <div className="toolbar">
        <div className="segmented" role="group" aria-label="Période">
          {PERIODS.map(([value, label]) => (
            <button key={value} aria-pressed={period === value} onClick={() => setPeriod(value)}>{label}</button>
          ))}
        </div>
        {period === 'custom' && (
          <div className="dates">
            <label>Du <input type="date" value={custom.date_from} onChange={(e) => setCustom({ ...custom, date_from: e.target.value })} /></label>
            <label>au <input type="date" value={custom.date_to} onChange={(e) => setCustom({ ...custom, date_to: e.target.value })} /></label>
          </div>
        )}
      </div>

      <Status state={view} empty={history.data?.length === 0 && data.data?.summary.accounts.length === 0}
        emptyText={<>Aucune donnée pour le moment. <Link to="/comptes">Ajoutez un compte bancaire</Link>, puis <Link to="/import">importez un relevé</Link>.</>}>
        {data.data && <Figures {...data.data} />}
      </Status>

      <section className="panel">
        <div className="panel-head">
          <h2>Répartition par catégorie</h2>
          <div className="segmented" role="group" aria-label="Sens">
            <button aria-pressed={type === 'debit'} onClick={() => setType('debit')}>Dépenses</button>
            <button aria-pressed={type === 'credit'} onClick={() => setType('credit')}>Revenus</button>
          </div>
        </div>
        <Status state={categories} empty={categories.data?.categories.length === 0} emptyText="Aucune opération sur cette période.">
          {categories.data && <Categories data={categories.data} type={type} />}
        </Status>
      </section>
    </>
  );
}

function Figures({ summary, months }) {
  const rows = months.map((m) => ({ ...m, label: month(m.month) }));
  return (
    <>
      <section className="cards">
        <div className="card purple">
          <h2>Solde actuel, tous comptes</h2>
          <strong>{amount(summary.balance)} <small>TND</small></strong>
        </div>
        <div className="card blue">
          <h2>Flux net de la période</h2>
          <strong>{signed(summary.net_flow)} <small>TND</small></strong>
        </div>
        <dl className="card flows">
          <div><dt>Revenus</dt><dd className="in">{amount(summary.revenue)}</dd></div>
          <div><dt>Dépenses</dt><dd className="out">{amount(summary.expenses)}</dd></div>
          <div><dt>Opérations</dt><dd>{summary.transactions.toLocaleString('fr-FR')}</dd></div>
        </dl>
      </section>

      <div className="grid-main">
      <section className="panel">
        <h2>Évolution mensuelle</h2>
        {rows.length === 0 ? <Notice>Aucune opération sur cette période.</Notice> : (
          <div className="chart" role="img" aria-label="Revenus, dépenses et flux net par mois">
            <ResponsiveContainer width="100%" height={320}>
              <ComposedChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
                <CartesianGrid vertical={false} stroke="var(--line)" />
                <XAxis dataKey="label" tickLine={false} />
                <YAxis tickFormatter={short} tickLine={false} axisLine={false} width={56} />
                <Tooltip formatter={(v) => money(v)} />
                <Legend />
                <ReferenceLine y={0} stroke="var(--muted)" />
                <Bar dataKey="revenue" name="Revenus" fill="var(--action)" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                <Bar dataKey="expenses" name="Dépenses" fill="var(--violet)" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                <Line dataKey="net_flow" name="Flux net" stroke="var(--ink)" strokeWidth={2} isAnimationActive={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>
      <section className="panel">
        <h2>Comptes</h2>
        <ul className="accounts">
          {summary.accounts.map((a) => (
            <li key={a.compte_id}>
              <span>{a.intitule}<small>{a.banque}</small></span>
              <span className={a.solde < 0 ? 'out num' : 'num'}>{amount(a.solde)}</span>
            </li>
          ))}
        </ul>
      </section>
      </div>
    </>
  );
}

function Categories({ data, type }) {
  const max = data.categories[0]?.total || 1;
  return (
    <ul className="ranking">
      {data.categories.map((c) => (
        <li key={c.categorie}>
          <Link to={`/transactions?category=${encodeURIComponent(c.categorie)}&type=${type}`}>{c.categorie}</Link>
          <span className="track"><span className={type === 'debit' ? 'fill out-bg' : 'fill in-bg'} style={{ width: `${(100 * c.total) / max}%` }} /></span>
          <span className="num">{amount(c.total)}</span>
          <span className="num muted">{c.percent.toLocaleString('fr-FR')} %</span>
        </li>
      ))}
    </ul>
  );
}
