# Assistant conversationnel : documentation et rapport de tests

Responsable : Ayoub Werghemi (F-09). Relecture : Siwar Mejri.

## 1. Fonctionnement
1. L'entreprise est identifiée par le token JWT, jamais par la question.
2. La question est classée par des règles de mots-clés. Le modèle IA (optionnel) n'est consulté que si les règles ne la comprennent pas.
3. Questions chiffrées : requêtes SQL fixes et paramétrées, filtrées par `tenant_id`, en transaction lecture seule. Le modèle n'écrit pas de SQL.
4. Résumés et explications (RAG) : synthèses mensuelles et alertes de l'entreprise, recherche par mois cité ou par similarité (FAISS), sources citées.

Choix à valider avec l'encadrant : le modèle choisit parmi des requêtes préparées au lieu de générer du SQL libre.

## 2. API (pour l'interface web)
`POST /assistant/ask` avec l'en-tête `Authorization: Bearer <token>`

    {"question": "Quel est notre solde ?"}

Réponse : `{"answer": "...", "intent": "balance", "source": "..."}`

Rôles autorisés : administrateur d'entreprise et responsable financier. Limite : 20 questions par minute et par adresse IP.

## 3. Configuration (variables d'environnement, à définir dans le terminal, pas dans `.env`)
| Variable | Exemple | Effet |
|---|---|---|
| `LLM_URL` | `http://127.0.0.1:11434/v1/chat/completions` | Active le modèle en secours |
| `LLM_MODEL` | `qwen2.5:3b` | Modèle Ollama |
| `EMBED_URL` | `http://127.0.0.1:11434/v1/embeddings` | Recherche vectorielle (`nomic-embed-text`) |
| `RAG_REWRITE` | `1` | Rédaction des résumés par le modèle (lent sur un PC portable) |

## 4. Sécurité et tests de fuite de données
`python -m pytest tests/test_assistant.py` depuis `backend/` : 16 tests réussis sur la base du groupe.

Ils vérifient notamment : accès sans token refusé, comptable et administrateur plateforme refusés, tentatives d'accès à une autre entreprise et questions hors sujet refusées, aucun libellé d'une autre entreprise dans les réponses testées, résumés limités à l'entreprise connectée, montants inventés par le modèle rejetés.

Chaque question traitée est enregistrée dans le journal d'audit.

## 5. Évaluation
| Mesure | Résultat |
|---|---|
| Compréhension des questions (`evaluate.py`, avec `qwen2.5:3b`) | 44/50 = 88 % |
| Montants comparés à un calcul indépendant sur la base (`evaluer_montants.py`) | 150/150 = 100 % |
| Résumé avec rédaction par le modèle | environ 10,5 s (objectif : moins de 10 s), option désactivée par défaut |

Le temps de réponse sans rédaction n'a pas été mesuré à nouveau.

## 6. Limites
- Les 50 questions ont aussi servi à corriger l'assistant : le score est probablement optimiste.
- La prévision de trésorerie n'est pas connectée (résultats non enregistrés en base).
- Le darija (F-21, optionnel) n'est pas pris en charge.
- Les données brutes contiennent des montants `99999999.999` qui faussent certains totaux. Les dates futures sont ignorées.
- « Ce mois » désigne le mois de la dernière transaction connue.
