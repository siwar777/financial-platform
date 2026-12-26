import { useEffect, useRef } from 'react';

export function PageHeader({ title, children, actions }) {
  return (
    <header className="page-header">
      <div>
        <h1>{title}</h1>
        {children && <p>{children}</p>}
      </div>
      {actions && <div className="actions">{actions}</div>}
    </header>
  );
}

export function Notice({ kind = 'info', children }) {
  if (!children) return null;
  return <div className={`notice ${kind}`} role={kind === 'error' ? 'alert' : 'status'}>{children}</div>;
}

export function Field({ label, hint, children }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
      {hint && <small>{hint}</small>}
    </label>
  );
}

/** Loading / error / empty states shared by every data view. */
export function Status({ state, empty, emptyText = 'Aucune donnée.', children }) {
  if (state.error) {
    return (
      <Notice kind="error">
        {state.error} <button className="link" onClick={state.reload}>Réessayer</button>
      </Notice>
    );
  }
  if (!state.data) return <p className="muted" role="status">Chargement…</p>;
  if (empty) return <div className="empty">{emptyText}</div>;
  return <div className={state.loading ? 'stale' : undefined}>{children}</div>;
}

export function Pagination({ page, pages, total, onPage }) {
  return (
    <nav className="pagination" aria-label="Pagination">
      <span className="muted">{total.toLocaleString('fr-FR')} résultat(s)</span>
      <button className="secondary" disabled={page <= 1} onClick={() => onPage(page - 1)}>Précédent</button>
      <span>Page {page} sur {Math.max(pages, 1)}</span>
      <button className="secondary" disabled={page >= pages} onClick={() => onPage(page + 1)}>Suivant</button>
    </nav>
  );
}

export function Modal({ title, onClose, children }) {
  const ref = useRef(null);
  useEffect(() => { ref.current?.showModal(); }, []);
  return (
    <dialog ref={ref} onClose={onClose}>
      <div className="modal-head">
        <h2>{title}</h2>
        <button className="link" onClick={onClose}>Fermer</button>
      </div>
      {children}
    </dialog>
  );
}
