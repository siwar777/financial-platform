import { NavLink, Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { MENU } from '../utils/roles';

export default function Layout() {
  const { token, role, deconnecter } = useAuth();
  const { pathname } = useLocation();
  if (!token) return <Navigate to="/login" replace />;

  const autorise = (item) => item.roles.includes(role);
  const page = MENU.find((m) => m.to === pathname);
  if (page && !autorise(page)) return <Navigate to="/" replace />;

  return (
    <>
      <nav className="menu">
        {MENU.filter(autorise).map((m) => (
          <NavLink key={m.to} to={m.to} end={m.end}>{m.label}</NavLink>
        ))}
        <small className="menu-role">{role}</small>
        <button className="menu-sortie" onClick={deconnecter}>Se déconnecter</button>
      </nav>
      <main className="page">
        <Outlet />
      </main>
    </>
  );
}
