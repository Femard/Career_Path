# Career Path — Gestionnaire de Carrière Personnel

Application de gestion de carrière pour ingénieur logiciel : visualisation graphique du parcours, objectifs générés par IA, ressources d'apprentissage réelles (YouTube, arXiv), simulations « what-if » (changement de pays, ville, poste, domaine) et suivi de compétences.

## Fonctionnalités

- **🏠 Tableau de bord** : vue d'ensemble — statistiques, progression des objectifs, meilleur scénario simulé, dernières ressources enregistrées
- **📍 Frise chronologique** : route sinueuse animée SVG avec vos événements de carrière
- **🎯 Objectifs IA** : l'IA génère un chemin détaillé (emplois, formations, salaires) pour n'importe quelle ville/pays, dans la devise locale
- **🛠️ Compétences** : suivi par catégorie avec niveau actuel/cible (1-5) + analyse d'écart IA vers un objectif
- **📚 Ressources** : recherche agrégée de vidéos **YouTube**, articles de recherche **arXiv** (sans clé) et formations (suggestions IA) ; favoris persistés
- **🔀 Simulations what-if** : scénarios sauvegardés (pays, ville, poste, domaine) avec salaires **réels Adzuna** quand disponibles (sinon estimation IA, clairement étiquetée), coût de la vie, écart de compétences, plan de transition, risques (visa, langue...) et score de faisabilité — comparaison côte à côte de 2-3 scénarios avec verdict IA
- **📊 Analyse marché** : tendances, salaires par ville, formations recommandées pour les zones de vos objectifs

Toutes les données (parcours, objectifs, compétences, scénarios, favoris) sont **persistées côté serveur** (SQLite). Les anciennes données localStorage sont migrées automatiquement au premier chargement.

## Démarrage rapide

### 1. Backend (FastAPI + Python)

```bash
cd backend
cp .env.example .env
# Éditez .env : fournisseur IA + clés API externes (voir ci-dessous)

python -m venv venv
./venv/Scripts/activate  # Windows
# ou: source venv/bin/activate  # Mac/Linux

pip install -r requirements.txt
uvicorn app.main:app --reload
```

Le backend démarre sur `http://localhost:8000` — Documentation API : `http://localhost:8000/docs`

### 2. Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

L'app s'ouvre sur `http://localhost:3000`

### 3. Docker (production)

```bash
docker compose up -d --build   # nginx :80 → frontend + backend, volume SQLite persistant
```

Pour réinitialiser la base : supprimer le volume `db_data` (`docker compose down -v`).

### 4. Tests backend

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest -q
```

SQLite en mémoire, IA et API externes simulées, aucun appel réseau.

## Variables d'environnement (backend/.env)

```
# Fournisseur IA : "gemini", "claude" ou "ollama"
AI_PROVIDER=gemini
GEMINI_API_KEY=                       # si AI_PROVIDER=gemini
GEMINI_MODEL=gemini-3.5-flash
ANTHROPIC_API_KEY=sk-ant-...          # si AI_PROVIDER=claude
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:7b

# Sources externes (FACULTATIVES — sans clé, la source est signalée
# indisponible dans l'UI, le reste fonctionne)
YOUTUBE_API_KEY=                      # vidéos YouTube réelles
ADZUNA_APP_ID=                        # salaires réels par pays/ville
ADZUNA_APP_KEY=

DATABASE_URL=sqlite:///./career_path.db
CORS_ORIGINS=http://localhost:3000
APP_ACCESS_KEY=                       # clé d'accès (voir Sécurité)
```

### Obtenir les clés API (gratuites)

| Clé | Où | Notes |
| --- | --- | --- |
| `GEMINI_API_KEY` | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) → « Create API key » | Fournisseur IA par défaut (modèle Flash, rapide et peu coûteux) ; niveau gratuit soumis à des limites de débit |
| `YOUTUBE_API_KEY` | [console.cloud.google.com](https://console.cloud.google.com/apis/credentials) → créer un projet → activer « YouTube Data API v3 » → créer une clé API | Quota gratuit 10 000 unités/jour (une recherche = 100 unités) ; l'app met en cache 24h pour l'économiser |
| `ADZUNA_APP_ID` + `ADZUNA_APP_KEY` | [developer.adzuna.com](https://developer.adzuna.com/) → inscription gratuite | Offres d'emploi + salaires réels pour ~20 pays (FR, DE, GB, US, CA...) ; hors couverture → estimation IA étiquetée |
| arXiv | — | Aucune clé nécessaire |

## Sécurité

L'application est conçue pour un **utilisateur unique** :

- **Clé d'accès (`APP_ACCESS_KEY`)** : en production, définissez `APP_ACCESS_KEY` dans `backend/.env` :
  ```bash
  python -c "import secrets; print(secrets.token_urlsafe(32))"
  ```
- Quand `APP_ACCESS_KEY` est définie :
  - toutes les routes `/api/*` exigent l'en-tête `X-API-Key` avec cette valeur (comparaison à temps constant via `secrets.compare_digest`, sinon `401`) ;
  - `/health` reste public ;
  - `/docs`, `/redoc` et `/openapi.json` sont désactivés (`404`) ;
  - au premier accès, le frontend affiche un écran de saisie de la clé et la conserve dans le `localStorage` (le bouton discret **Se déconnecter** permet de l'effacer).
- **Dev local uniquement** : si `APP_ACCESS_KEY` est vide ou absente, aucun contrôle d'accès n'est appliqué et un avertissement est loggé au démarrage.
- **CORS** : `CORS_ORIGINS` doit lister l'origine exacte du frontend (jamais `*` en production).
- **HTTPS** : en production publique, servez l'application derrière HTTPS, sinon la clé `X-API-Key` circule en clair sur le réseau.

## API

Groupes d'endpoints : `/api/events`, `/api/objectives`, `/api/skills` (+ `/gap-analysis`), `/api/resources` (`/search`, `/status`, `/saved`), `/api/simulations` (+ `/{id}/generate`, `/compare`), `/api/paths/generate`, `/api/market/insights`. Détails sur `/docs` (désactivé si `APP_ACCESS_KEY` est définie).

## Stack

- **Frontend** : Next.js 14 + TypeScript + Tailwind CSS + Framer Motion + Recharts + Zustand
- **Backend** : FastAPI + Python + SQLAlchemy + SQLite
- **IA** : Google Gemini Flash (`gemini-3.5-flash`), Anthropic Claude (`claude-sonnet-4-6`) **ou** Ollama local (`qwen2.5:7b`), au choix via `AI_PROVIDER`
- **Sources externes** : YouTube Data API v3, arXiv (sans clé), Adzuna
