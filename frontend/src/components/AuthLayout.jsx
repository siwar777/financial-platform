import '../styles/auth.css';

export default function AuthLayout({ titre, sousTitre, children }) {
  return (
    <main className="auth">
      <aside className="auth-visuel">
        <p className="auth-accroche">Voyez votre trésorerie 90 jours à l’avance.</p>
        {/* Illustration : trait plein = passé, pointillés = prévision */}
        <svg viewBox="0 0 400 160" aria-hidden="true">
          <path className="passe" pathLength="1" d="M0 120 C40 110 60 60 100 75 S170 125 210 90" />
          <path className="prevision" d="M210 90 C250 55 290 80 320 55 S370 40 400 22" />
          <circle cx="210" cy="90" r="6" />
        </svg>
        <div className="auth-axe"><span>Aujourd’hui</span><span>30 j</span><span>60 j</span><span>90 j</span></div>
      </aside>
      <section className="auth-panneau">
        <div className="auth-boite">
          <h1>{titre}</h1>
          <p>{sousTitre}</p>
          {children}
        </div>
      </section>
    </main>
  );
}
