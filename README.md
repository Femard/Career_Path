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
# Fournisseur IA : "claude" ou "ollama"
AI_PROVIDER=ollama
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
```

### Obtenir les clés API (gratuites)

| Clé | Où | Notes |
| --- | --- | --- |
| `YOUTUBE_API_KEY` | [console.cloud.google.com](https://console.cloud.google.com/apis/credentials) → créer un projet → activer « YouTube Data API v3 » → créer une clé API | Quota gratuit 10 000 unités/jour (une recherche = 100 unités) ; l'app met en cache 24h pour l'économiser |
| `ADZUNA_APP_ID` + `ADZUNA_APP_KEY` | [developer.adzuna.com](https://developer.adzuna.com/) → inscription gratuite | Offres d'emploi + salaires réels pour ~20 pays (FR, DE, GB, US, CA...) ; hors couverture → estimation IA étiquetée |
| arXiv | — | Aucune clé nécessaire |

## API

Groupes d'endpoints : `/api/events`, `/api/objectives`, `/api/skills` (+ `/gap-analysis`), `/api/resources` (`/search`, `/status`, `/saved`), `/api/simulations` (+ `/{id}/generate`, `/compare`), `/api/paths/generate`, `/api/market/insights`. Détails sur `/docs`.

## Stack

- **Frontend** : Next.js 14 + TypeScript + Tailwind CSS + Framer Motion + Recharts + Zustand
- **Backend** : FastAPI + Python + SQLAlchemy + SQLite
- **IA** : Anthropic Claude (`claude-sonnet-4-6`) **ou** Ollama local (`qwen2.5:7b`), au choix via `AI_PROVIDER`
- **Sources externes** : YouTube Data API v3, arXiv (sans clé), Adzuna
