import { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext';
import { pagesFor } from '../auth/roles';

const ICONS = {
  '/tableau-de-bord': 'M3 3h7v9H3zM14 3h7v5h-7zM14 12h7v9h-7zM3 16h7v5H3z',
  '/transactions': 'M4 8h15l-4-4M20 16H5l4 4',
  '/import': 'M12 15V3m-5 5 5-5 5 5M4 15v5h16v-5',
  '/comptes': 'M3 10 12 4l9 6M5 10v8m5-8v8m4-8v8m5-8v8M3 21h18',
  '/previsions': 'M3 17l6-6 4 4 8-8M15 7h6v6',
  '/anomalies': 'M12 3 2 21h20zM12 10v5m0 3v.01',
  '/assistant': 'M4 4h16v12H9l-5 4z',
  '/utilisateurs': 'M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21c0-8 14-8 14 0M17 4a4 4 0 0 1 0 7m2 3c2 1 3 3 3 7',
  '/journal': 'M6 3h12v18H6zM9 8h6m-6 4h6m-6 4h4',
  '/plateforme/entreprises': 'M4 21V3h10v18M14 9h6v12M2 21h20M8 7h2m-2 4h2m-2 4h2',
  '/plateforme/journal': 'M6 3h12v18H6zM9 8h6m-6 4h6m-6 4h4',
};

const GROUPS = [
  ['Pilotage', ['/tableau-de-bord', '/previsions', '/anomalies', '/assistant']],
  ['Opérations', ['/transactions', '/import', '/comptes']],
  ['Administration', ['/utilisateurs', '/journal', '/plateforme/entreprises', '/plateforme/journal']],
];

const Icon = ({ d }) => (
  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" strokeLinecap="round" aria-hidden="true"><path d={d} /></svg>
);

export default function Layout() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false); // mobile drawer
  const [collapsed, setCollapsed] = useState(false); // desktop sidebar
  const { pathname } = useLocation();
  useEffect(() => setOpen(false), [pathname]);
  const toggle = () => (window.matchMedia('(max-width: 860px)').matches ? setOpen(!open) : setCollapsed(!collapsed));
  const pages = pagesFor(user.role);

  return (
    <div className={`shell ${collapsed ? 'collapsed' : ''} ${open ? 'open' : ''}`}>
      <a className="skip" href="#contenu">Aller au contenu</a>
      <header className="topbar">
        <span className="brand">Trésorerie</span>
        <button className="burger" aria-label="Menu" aria-controls="menu" onClick={toggle}>
          <Icon d="M4 6h16M4 12h16M4 18h16" />
        </button>
        <div className="whoami">
          <span>{user.role}</span>
          <button onClick={() => logout()}>Se déconnecter</button>
        </div>
      </header>
      <aside className="rail" id="menu">
        <nav aria-label="Navigation principale">
          {GROUPS.map(([title, paths]) => {
            const items = pages.filter((p) => paths.includes(p.path));
            return items.length > 0 && (
              <div className="group" key={title}>
                <h2>{title}</h2>
                {items.map((p) => <NavLink key={p.path} to={p.path}><Icon d={ICONS[p.path]} />{p.label}</NavLink>)}
              </div>
            );
          })}
        </nav>
      </aside>
      <main id="contenu"><Outlet /></main>
    </div>
  );
}
