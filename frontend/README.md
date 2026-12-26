# Frontend

Interface web (React + Vite + Recharts), en français.

## Démarrer

Prérequis : Node.js 22.12 ou plus récent, et le backend lancé sur le port 8000.

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
npm test
npm run build      # dossier dist/
```

Si l'API n'est pas sur `http://localhost:8000`, copier `.env.example` en `.env` et changer `VITE_API_URL`.
L'adresse du frontend doit figurer dans `CORS_ORIGINS` du backend.

## Organisation

| Dossier | Contenu |
|---|---|
| `src/api` | Appels à l'API et traduction des erreurs |
| `src/auth` | Session et menus par rôle |
| `src/pages` | Les écrans |
| `src/components` | Mise en page et composants partagés |
| `src/utils` | Montants, dates, export CSV, mot de passe |

(Le dossier ne s'appelle pas `lib/` : le `.gitignore` à la racine l'ignore.)

## Choix

- Le jeton est gardé dans `sessionStorage` : fermer l'onglet déconnecte.
- Les menus suivent le rôle, mais c'est l'API qui contrôle les droits.
- L'export CSV est fait dans le navigateur (20 000 lignes au maximum). Il n'apparaît donc pas dans le journal d'audit (F-15) : il faudra une route d'export côté serveur.
- Aucune donnée fictive n'est affichée pour les fonctions que l'API ne fournit pas encore.

## En attente du backend

| Exigence | Manque |
|---|---|
| F-07 Prévisions 30/60/90 jours | route de prévision (page prête, vide) |
| F-08 Anomalies avec gravité | route qui liste les anomalies (l'assistant n'en montre que 5) |
| F-10 Alertes et seuils | routes |
| F-11 Risque de tension | route |
| F-12 Simulation | route |
| F-13 Score de santé | route |
| F-14 Export PDF | export côté serveur ou côté interface |
