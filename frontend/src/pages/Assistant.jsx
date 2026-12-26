import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { PageHeader } from '../components/ui';

const EXAMPLES = [
  'Quel est le total de nos dépenses ce mois-ci ?',
  'Quelles dépenses ont le plus augmenté ?',
  'Existe-t-il des transactions inhabituelles ?',
  'What is our current balance?',
];

export default function Assistant() {
  const { chat, setChat } = useAuth();
  const [params] = useSearchParams();
  const [question, setQuestion] = useState(params.get('q') ?? '');
  const [busy, setBusy] = useState(false);
  const end = useRef(null);

  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }); }, [chat, busy]);

  async function ask(text) {
    const clean = text.trim();
    if (clean.length < 3 || busy) return;
    setQuestion('');
    setBusy(true);
    setChat((c) => [...c, { from: 'user', text: clean }]);
    try {
      const { answer, source } = await api.ask(clean);
      setChat((c) => [...c, { from: 'bot', text: answer, source }]);
    } catch (e) {
      setChat((c) => [...c, { from: 'bot', text: e.message, failed: true }]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="chat">
      <PageHeader title="Assistant">
        Questions en français ou en anglais, sur les données de votre entreprise uniquement. Les périodes sont comptées à partir de votre dernière transaction.
      </PageHeader>

      <div className="messages" aria-live="polite">
        {chat.length === 0 && (
          <div className="examples">
            {EXAMPLES.map((e) => <button key={e} className="secondary" onClick={() => ask(e)}>{e}</button>)}
          </div>
        )}
        {chat.map((m, i) => (
          // Text is rendered by React as plain text: an answer can never inject HTML.
          <div key={i} className={`message ${m.from} ${m.failed ? 'failed' : ''}`}>
            <p>{m.text}</p>
            {m.source && <small>Source : {m.source}</small>}
          </div>
        ))}
        {busy && <p className="muted" role="status">Recherche en cours…</p>}
        <div ref={end} />
      </div>

      <form className="composer" onSubmit={(e) => { e.preventDefault(); ask(question); }}>
        <input aria-label="Votre question" placeholder="Posez votre question" maxLength={500} value={question} onChange={(e) => setQuestion(e.target.value)} />
        <button disabled={busy || question.trim().length < 3}>Envoyer</button>
      </form>
    </div>
  );
}
