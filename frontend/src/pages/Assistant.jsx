import { useEffect, useState } from 'react';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip } from 'recharts';
import { poserQuestion } from '../services/assistantService';

const SUGGESTIONS = ['Quel est notre solde ?', 'Nos dépenses ce mois-ci ?', 'Quelle est la plus grosse catégorie ?', 'Des transactions inhabituelles ?', 'Prévision des prochains mois ?'];

// Affiche le texte petit à petit.
function TexteProgressif({ texte }) {
  const [n, setN] = useState(0);
  useEffect(() => {
    if (n >= texte.length) return;
    const minuteur = setTimeout(() => setN(n + 2), 20);
    return () => clearTimeout(minuteur);
  }, [n, texte]);
  return <span style={{ whiteSpace: 'pre-line' }}>{texte.slice(0, n)}</span>;
}

export default function Assistant() {
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState('');
  const [attente, setAttente] = useState(false);

  const envoyer = async (texte) => {
    if (!texte.trim() || attente) return;
    setMessages((m) => [...m, { auteur: 'moi', texte }]);
    setQuestion('');
    setAttente(true);
    try {
      const reponse = await poserQuestion(texte);
      setMessages((m) => [...m, { auteur: 'assistant', ...reponse }]);
    } catch {
      setMessages((m) => [...m, { auteur: 'assistant', texte: 'Réponse impossible. Réessayez.' }]);
    } finally {
      setAttente(false);
    }
  };

  return (
    <>
      <h1>Assistant</h1>
      <div className="bloc chat">
        {messages.map((m, i) => (
          <div key={i} className={`bulle ${m.auteur}`}>
            {m.auteur === 'moi' ? m.texte : <TexteProgressif texte={m.texte} />}
            {m.graphique && (
              <div className="bulle-graphique">
                <ResponsiveContainer width="100%" height={200}>
                  <BarChart data={m.graphique}>
                    <XAxis dataKey="nom" />
                    <YAxis />
                    <Tooltip />
                    <Bar dataKey="valeur" name="DT" fill="#0466c8" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
            {m.source && <small>Source : {m.source}</small>}
          </div>
        ))}
        {attente && <p role="status">L’assistant réfléchit…</p>}
      </div>

      <div className="filtres">
        {SUGGESTIONS.map((s) => <button key={s} disabled={attente} onClick={() => envoyer(s)}>{s}</button>)}
      </div>

      <form className="saisie" onSubmit={(e) => { e.preventDefault(); envoyer(question); }}>
        <input value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Posez votre question" aria-label="Question" />
        <button className="principal" disabled={attente}>Envoyer</button>
      </form>
    </>
  );
}
