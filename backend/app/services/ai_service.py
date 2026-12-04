import anthropic
import httpx
import json
import logging
import os
import time
from datetime import datetime
from typing import Dict, List, Optional

from app.schemas import CareerPath, MarketInsight, SimulationResult, SkillGap

# --- Logger ---
logger = logging.getLogger("career_path.ai")

# --- Provider configuration ---
AI_PROVIDER = os.getenv("AI_PROVIDER", "claude").lower()  # "claude", "gemini" or "ollama"

# Claude
CLAUDE_MODEL = "claude-sonnet-4-6"
_anthropic = anthropic.AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))

# Gemini (Google AI Studio) — même variable GEMINI_API_KEY que insta_collection
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
# Les modèles Flash « réfléchissent » avant de répondre et ces tokens sont décomptés de
# maxOutputTokens : on ajoute une marge pour ne pas tronquer la réponse JSON.
GEMINI_THINKING_HEADROOM = 4096

# Ollama — qwen2.5:7b : excellent pour JSON structuré et le français
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")


def get_ai_info() -> dict:
    if AI_PROVIDER == "ollama":
        return {"provider": "ollama", "model": OLLAMA_MODEL, "base_url": OLLAMA_BASE_URL}
    if AI_PROVIDER == "gemini":
        return {"provider": "gemini", "model": GEMINI_MODEL}
    return {"provider": "claude", "model": CLAUDE_MODEL}


def _provider_label() -> str:
    info = get_ai_info()
    return f"{info['provider'].capitalize()} ({info['model']})"


async def _call_ai(
    prompt: str,
    task: str = "generation",
    max_tokens: int = 2048,
    temperature: float = 0.2,
) -> str:
    """Route the prompt to the configured AI provider, log everything, return raw text."""
    provider_label = _provider_label()

    logger.info("=" * 60)
    logger.info(f"[{task.upper()}] → {provider_label}")
    logger.info(f"PROMPT ({len(prompt)} chars) :\n{prompt}")
    logger.info("-" * 60)

    t0 = time.perf_counter()
    try:
        if AI_PROVIDER == "ollama":
            raw = await _call_ollama(prompt, max_tokens=max_tokens, temperature=temperature)
        elif AI_PROVIDER == "gemini":
            raw = await _call_gemini(prompt, max_tokens=max_tokens, temperature=temperature)
        else:
            raw = await _call_claude(prompt, max_tokens=max_tokens, temperature=temperature)
    except Exception as e:
        logger.error(f"ERREUR appel {provider_label} : {e}")
        raise

    elapsed = time.perf_counter() - t0
    logger.info(f"RÉPONSE BRUTE ({elapsed:.1f}s) :\n{raw}")
    logger.info("=" * 60)
    return raw


async def _call_claude(prompt: str, max_tokens: int = 2048, temperature: float = 0.2) -> str:
    msg = await _anthropic.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=max_tokens,
        temperature=temperature,
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text.strip()


async def _call_ollama(prompt: str, max_tokens: int = 2048, temperature: float = 0.2) -> str:
    async with httpx.AsyncClient(timeout=180.0) as client:
        resp = await client.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json={
                "model": OLLAMA_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
            },
        )
        resp.raise_for_status()
        return resp.json()["message"]["content"].strip()


async def _call_gemini(prompt: str, max_tokens: int = 2048, temperature: float = 0.2) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY non définie (requise si AI_PROVIDER=gemini)")

    async with httpx.AsyncClient(timeout=180.0) as client:
        resp = await client.post(
            f"{GEMINI_BASE_URL}/models/{GEMINI_MODEL}:generateContent",
            headers={"x-goog-api-key": api_key},  # en-tête plutôt que ?key= : pas de clé dans les logs d'URL
            json={
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": temperature,
                    "maxOutputTokens": max_tokens + GEMINI_THINKING_HEADROOM,
                },
            },
        )
        if resp.status_code >= 400:
            # Le corps d'erreur Google explique la cause (clé invalide, modèle inconnu, quota…)
            raise RuntimeError(f"Gemini HTTP {resp.status_code} : {resp.text[:500]}")
        return _gemini_text(resp.json())


def _gemini_text(data: dict) -> str:
    candidates = data.get("candidates") or []
    if not candidates:
        reason = (data.get("promptFeedback") or {}).get("blockReason", "aucune réponse")
        raise RuntimeError(f"Gemini : réponse vide ({reason})")
    candidate = candidates[0]
    parts = (candidate.get("content") or {}).get("parts") or []
    # Ignore les éventuelles parties de « réflexion » ; ne garde que le texte de la réponse
    text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    if not text:
        raise RuntimeError(f"Gemini : réponse sans texte (finishReason={candidate.get('finishReason')})")
    return text


def _parse_json_response(raw: str, task: str = "") -> dict:
    """Strip markdown code fences and parse JSON, with logging."""
    text = raw.strip()
    if text.startswith("```"):
        parts = text.split("```")
        text = parts[1] if len(parts) > 1 else parts[0]
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()
    # Skip any preamble before the first {
    start = text.find("{")
    if start > 0:
        logger.warning(f"[{task}] Texte avant le JSON ignoré : {repr(text[:start])}")
        text = text[start:]
    try:
        data = json.loads(text)
        logger.info(f"[{task}] JSON parsé avec succès — {len(data)} clés : {list(data.keys())}")
        return data
    except json.JSONDecodeError as e:
        logger.error(f"[{task}] Échec parsing JSON : {e}\nTexte reçu :\n{text}")
        raise ValueError(f"Réponse non-JSON du modèle : {e}") from e


async def _call_ai_json(
    prompt: str,
    task: str,
    max_tokens: int = 2048,
    temperature: float = 0.2,
) -> dict:
    """Appel IA + parsing JSON, avec une tentative corrective si le JSON est invalide."""
    raw = await _call_ai(prompt, task=task, max_tokens=max_tokens, temperature=temperature)
    try:
        return _parse_json_response(raw, task=task)
    except ValueError:
        logger.warning(f"[{task}] JSON invalide — tentative corrective")
        retry_prompt = (
            prompt
            + "\n\nIMPORTANT : ta réponse précédente n'était pas du JSON valide. "
            "Réponds STRICTEMENT avec un objet JSON valide, sans aucun texte autour."
        )
        raw = await _call_ai(retry_prompt, task=f"{task}:retry", max_tokens=max_tokens, temperature=temperature)
        return _parse_json_response(raw, task=f"{task}:retry")


# --- Shared prompt helpers ---

def _career_history_text(events: List) -> str:
    """Accepte des schémas Pydantic (CamelModel) ou des objets ORM — attributs snake_case."""
    if not events:
        return "Pas d'historique de carrière renseigné."
    lines = []
    for e in sorted(events, key=lambda x: x.start_year):
        end = "maintenant" if e.is_current else (str(e.end_year) if e.end_year else str(e.start_year))
        inst = f" ({e.institution})" if e.institution else ""
        lines.append(f"- {e.start_year}–{end} : {e.title}{inst} [{e.type}]")
    return "\n".join(lines)


def _skills_text(skills: List) -> str:
    if not skills:
        return "Compétences non renseignées."
    return "\n".join(
        f"- {s.name} ({s.category}, niveau {s.level}/5"
        + (f", objectif {s.target_level}/5" if s.target_level else "")
        + ")"
        for s in skills
    )


# --- Public functions ---

async def generate_career_path(
    career_history: List,
    objective_title: str,
    location: str,
) -> CareerPath:
    history_text = _career_history_text(career_history)
    current_year = datetime.now().year
    task = f"path:{objective_title}@{location}"

    prompt = f"""Tu es un conseiller en évolution professionnelle expert du marché du travail international.

Parcours actuel de l'utilisateur :
{history_text}

Objectif : devenir **{objective_title}** à **{location}**

Génère un plan de carrière réaliste et détaillé pour atteindre cet objectif depuis la situation actuelle.
Le plan doit inclure les étapes intermédiaires (emplois et formations) avec des données chiffrées réalistes pour le marché de {location} en {current_year}, exprimées dans la devise locale.

Réponds UNIQUEMENT avec un objet JSON valide ayant cette structure exacte (sans markdown, sans explication) :
{{
  "steps": [
    {{
      "type": "job",
      "title": "Titre du poste",
      "duration_months": 24,
      "salary_min": 38000,
      "salary_max": 48000,
      "year_estimate": {current_year},
      "description": "Description courte du rôle"
    }},
    {{
      "type": "formation",
      "title": "Titre de la formation",
      "provider": "Nom de l'organisme",
      "duration_months": 6,
      "cost": 3000,
      "year_estimate": {current_year + 1},
      "description": "Ce que la formation apporte"
    }}
  ],
  "market_insights": "Analyse concise du marché pour cet objectif : tendances, demande, perspectives d'évolution à {location}.",
  "confidence_score": 0.82,
  "currency": "EUR"
}}

Règles :
- 3 à 6 étapes maximum
- Les salaires et coûts doivent être réalistes pour {location} et le secteur concerné, dans la devise locale
- "currency" est le code ISO 4217 de la devise locale de {location} (EUR, USD, GBP, CHF, CAD, JPY...)
- La dernière étape doit être le poste objectif ({objective_title})
- confidence_score entre 0.5 et 0.95 selon la faisabilité
- Réponds UNIQUEMENT en JSON, rien d'autre"""

    data = await _call_ai_json(prompt, task=task)
    return CareerPath(**data)


async def generate_market_insights(
    career_history: List,
    objectives: List[dict],
) -> MarketInsight:
    history_text = _career_history_text(career_history)
    locations = [o.get("location") for o in objectives if o.get("location")]
    locations_text = ", ".join(dict.fromkeys(locations)) if locations else "France"
    objectives_text = (
        ", ".join(f"{o.get('title', '')} ({o.get('location', 'France')})" for o in objectives)
        if objectives
        else "non définis"
    )
    current_year = datetime.now().year
    task = "market_insights"

    prompt = f"""Tu es un analyste du marché du travail international expert en tendances d'emploi et de formation.

Parcours de l'utilisateur :
{history_text}

Objectifs visés : {objectives_text}
Zones géographiques à analyser : {locations_text}

Fournis une analyse de marché actualisée ({current_year - 1}-{current_year}) avec des données réalistes pour ces zones.

Réponds UNIQUEMENT avec un objet JSON valide ayant cette structure exacte (sans markdown) :
{{
  "topJobs": [
    {{"title": "Intitulé de poste", "demand": "Description courte de la demande", "growth": "+12%"}},
    {{"title": "...", "demand": "...", "growth": "..."}}
  ],
  "salaryByCity": [
    {{"city": "Ville pertinente", "min": 45000, "avg": 58000, "max": 80000}},
    {{"city": "...", "min": 40000, "avg": 50000, "max": 70000}}
  ],
  "trendingFormations": [
    {{"title": "Nom de la formation", "provider": "Organisme", "relevance": "Pourquoi c'est pertinent"}},
    {{"title": "...", "provider": "...", "relevance": "..."}}
  ],
  "summary": "Synthèse en 2-3 phrases des tendances du marché, des opportunités et des conseils pour l'utilisateur.",
  "currency": "EUR"
}}

Règles :
- 4 à 6 métiers en demande pertinents au profil et aux objectifs
- 3 à 5 villes pertinentes pour les zones visées ({locations_text}), avec des salaires réalistes pour le domaine concerné
- "currency" : code ISO 4217 de la devise principale des salaires affichés
- 3 à 5 formations actuelles et reconnues dans ces zones
- Données basées sur le marché {current_year - 1}-{current_year}
- Réponds UNIQUEMENT en JSON"""

    data = await _call_ai_json(prompt, task=task)
    return MarketInsight(**data)


async def build_resource_queries(goal: str, context: Optional[str] = None) -> List[str]:
    """Transforme un objectif de carrière en 2-3 requêtes de recherche courtes (anglais)."""
    task = "resource_queries"
    context_text = f"\nContexte du profil : {context}" if context else ""
    prompt = f"""Tu aides un ingénieur logiciel à trouver des ressources d'apprentissage (vidéos YouTube, articles de recherche).

Objectif / sujet : {goal}{context_text}

Génère 2 à 3 requêtes de recherche courtes et efficaces EN ANGLAIS (les meilleurs contenus techniques sont en anglais).

Réponds UNIQUEMENT avec cet objet JSON :
{{"queries": ["requête 1", "requête 2"]}}"""

    data = await _call_ai_json(prompt, task=task, max_tokens=512)
    queries = [q for q in data.get("queries", []) if isinstance(q, str) and q.strip()]
    return queries[:3]


async def suggest_courses(query: str, context: Optional[str] = None) -> List[dict]:
    """Suggestions de formations par IA (aucune API gratuite de catalogue de cours)."""
    task = f"courses:{query}"
    context_text = f"\nContexte du profil : {context}" if context else ""
    prompt = f"""Tu es un conseiller en formation pour ingénieurs logiciel.

Sujet recherché : {query}{context_text}

Suggère 3 à 5 formations RÉELLES et reconnues (Coursera, edX, Udemy, OpenClassrooms, certifications officielles AWS/Google/Microsoft, universités...).

Réponds UNIQUEMENT avec cet objet JSON :
{{
  "courses": [
    {{
      "title": "Nom exact de la formation",
      "provider": "Organisme",
      "url": "https://www.coursera.org",
      "description": "Ce que la formation apporte, durée approximative, niveau",
      "cost_estimate": "Gratuit / ~50€/mois / ~300€"
    }}
  ]
}}

Règles :
- Uniquement des formations connues et vérifiables — n'invente pas de titres
- "url" : la page d'accueil de l'organisme uniquement (pas de lien profond inventé)
- Réponds UNIQUEMENT en JSON"""

    data = await _call_ai_json(prompt, task=task, max_tokens=1536)
    return [c for c in data.get("courses", []) if isinstance(c, dict) and c.get("title")]


async def generate_simulation(
    events: List,
    skills: List,
    scenario,
    adzuna_stats: Optional[dict] = None,
) -> SimulationResult:
    """Simulation 'what-if' : changement de pays/ville/poste/domaine."""
    current_year = datetime.now().year
    history_text = _career_history_text(events)
    skills_text = _skills_text(skills)
    field_text = f" dans le domaine {scenario.target_field}" if scenario.target_field else ""
    params_text = json.dumps(scenario.params, ensure_ascii=False) if scenario.params else "aucun"
    task = f"simulation:{scenario.target_role}@{scenario.city},{scenario.country}"

    if adzuna_stats:
        salary_instruction = f"""Données salariales RÉELLES (source Adzuna) pour "{scenario.target_role}" ({scenario.city}, {scenario.country}) :
min {adzuna_stats['min']} / moyenne {adzuna_stats['avg']} / max {adzuna_stats['max']} {adzuna_stats['currency']} par an (échantillon : {adzuna_stats['sample_size']} offres).
Utilise EXACTEMENT ces valeurs dans "salary" et mets "source": "adzuna"."""
    else:
        salary_instruction = 'Aucune donnée salariale réelle disponible : estime les salaires annuels de façon réaliste et mets "source": "llm-estimate".'

    prompt = f"""Tu es un expert de la mobilité professionnelle internationale pour les ingénieurs logiciel. Nous sommes en {current_year}.

Parcours de l'utilisateur :
{history_text}

Compétences actuelles :
{skills_text}

SCÉNARIO À SIMULER : devenir "{scenario.target_role}"{field_text} à {scenario.city}, {scenario.country}.
Paramètres additionnels : {params_text}

{salary_instruction}

Réponds UNIQUEMENT avec un objet JSON valide ayant cette structure exacte (sans markdown) :
{{
  "salary": {{"currency": "EUR", "local_min": 45000, "local_avg": 55000, "local_max": 70000, "home_equivalent_avg": 50000, "source": "llm-estimate"}},
  "cost_of_living": {{"monthly_budget_single": 1800, "rent_one_bedroom_center": 900, "comparison_note": "Comparaison avec la situation actuelle en 1 phrase", "is_llm_estimate": true}},
  "skill_gap": {{"existing": ["Compétence utile déjà acquise"], "missing": [{{"skill": "Compétence à acquérir", "priority": "haute", "time_to_learn_months": 4}}]}},
  "transition_plan": [
    {{"type": "formation", "title": "Étape", "provider": "Organisme", "duration_months": 6, "cost": 2000, "year_estimate": {current_year}, "description": "..."}},
    {{"type": "job", "title": "Poste", "duration_months": 18, "salary_min": 40000, "salary_max": 50000, "year_estimate": {current_year + 1}, "description": "..."}}
  ],
  "timeline_months": 18,
  "risks": ["Risque ou obstacle concret (visa, langue, marché...)"],
  "feasibility_score": 0.75,
  "summary": "Synthèse du scénario en 2-3 phrases."
}}

Règles :
- "currency" : code ISO 4217 de la devise locale de {scenario.country} ; tous les montants "salary" et "cost_of_living" sont dans cette devise
- "home_equivalent_avg" : salaire moyen converti en EUR (pouvoir de comparaison) ; null si déjà en EUR
- "cost_of_living" : estimations mensuelles réalistes pour {scenario.city} ; "is_llm_estimate" reste true
- "skill_gap" : compare les compétences listées ci-dessus aux exigences réelles du poste ; "priority" ∈ haute|moyenne|basse
- "transition_plan" : 2 à 5 étapes concrètes, la dernière étant le poste cible
- "feasibility_score" entre 0.3 et 0.95
- Pense aux aspects pratiques : visa/permis de travail, langue, reconnaissance des diplômes
- Réponds UNIQUEMENT en JSON, rien d'autre"""

    data = await _call_ai_json(prompt, task=task, max_tokens=3072, temperature=0.1)
    result = SimulationResult(**data)
    # La provenance des salaires est déterminée par le code, pas par le modèle
    result.salary.source = "adzuna" if adzuna_stats else "llm-estimate"
    result.cost_of_living.is_llm_estimate = True
    return result


async def compare_scenarios(scenarios: List) -> str:
    """Verdict court (texte brut) comparant 2-3 scénarios déjà simulés."""
    task = "compare_scenarios"
    blocks = []
    for s in scenarios:
        r = s.result or {}
        salary = r.get("salary", {})
        col = r.get("costOfLiving") or r.get("cost_of_living") or {}
        blocks.append(
            f"""Scénario "{s.name}" : {s.target_role} à {s.city}, {s.country}
- Salaire moyen : {salary.get('localAvg') or salary.get('local_avg')} {salary.get('currency')} (source : {salary.get('source')})
- Budget mensuel estimé : {col.get('monthlyBudgetSingle') or col.get('monthly_budget_single')}
- Durée de transition : {r.get('timelineMonths') or r.get('timeline_months')} mois
- Faisabilité : {r.get('feasibilityScore') or r.get('feasibility_score')}
- Synthèse : {r.get('summary', '')}"""
        )
    scenarios_text = "\n\n".join(blocks)

    prompt = f"""Tu es un conseiller en carrière. Compare ces scénarios pour un ingénieur logiciel :

{scenarios_text}

Donne un verdict en 3-5 phrases en français : quel scénario recommandes-tu et pourquoi, en tenant compte du salaire réel (pouvoir d'achat), de la faisabilité et des risques. Texte brut uniquement, sans markdown ni JSON."""

    raw = await _call_ai(prompt, task=task, max_tokens=1024)
    return raw.strip()


async def analyze_skill_gap(
    skills: List,
    objective_title: str,
    location: Optional[str] = None,
) -> SkillGap:
    """Écart de compétences entre le profil actuel et un objectif."""
    task = f"skill_gap:{objective_title}"
    skills_text = _skills_text(skills)
    location_text = f" à {location}" if location else ""

    prompt = f"""Tu es un expert en recrutement tech.

Compétences actuelles de l'utilisateur :
{skills_text}

Objectif : devenir **{objective_title}**{location_text}

Analyse l'écart de compétences entre ce profil et les exigences réelles du poste visé.

Réponds UNIQUEMENT avec cet objet JSON :
{{
  "existing": ["Compétence déjà acquise et utile pour l'objectif"],
  "missing": [
    {{"skill": "Compétence à acquérir", "priority": "haute", "time_to_learn_months": 4}},
    {{"skill": "...", "priority": "moyenne", "time_to_learn_months": 2}}
  ]
}}

Règles :
- "priority" ∈ haute|moyenne|basse
- 3 à 8 compétences manquantes maximum, classées par priorité
- Réponds UNIQUEMENT en JSON"""

    data = await _call_ai_json(prompt, task=task, max_tokens=1536)
    return SkillGap(**data)


async def estimate_certification_demand(certs: List[dict], target_role: str) -> Dict[str, dict]:
    """Estime la demande marché relative (0-100) d'une liste de certifications par IA."""
    if not certs:
        return {}

    valid_ids = {c["id"] for c in certs if isinstance(c, dict) and c.get("id")}
    lines = "\n".join(
        f"- {c['id']} : {c['name']} ({c['publisher']})"
        for c in certs
        if isinstance(c, dict) and c.get("id")
    )
    prompt = f"""Tu es un expert du marché de l'emploi tech en France et en Europe.

Évalue la demande relative sur le marché pour un·e « {target_role} » concernant chacune des certifications/formations ci-dessous :
{lines}

Réponds UNIQUEMENT avec cet objet JSON (sans markdown) :
{{"estimates": [{{"id": "...", "score": 0-100, "rationale": "1 phrase"}}]}}

Règles :
- Reprends exactement l'identifiant "id" de la liste ci-dessus
- "score" : entier entre 0 et 100 reflétant la demande recruteur en France/Europe
- "rationale" : 1 phrase concise en français justifiant le score
- Réponds UNIQUEMENT en JSON"""

    # ~70 tokens par entrée (id + score + 1 phrase) : marge pour le catalogue complet
    data = await _call_ai_json(prompt, task="cert_demand", max_tokens=max(2048, 100 * len(valid_ids)))
    result: Dict[str, dict] = {}
    for item in data.get("estimates", []):
        if not isinstance(item, dict):
            continue
        cid = item.get("id")
        raw_score = item.get("score")
        if cid not in valid_ids or isinstance(raw_score, bool) or raw_score is None:
            continue
        try:
            score = max(0, min(100, int(round(float(raw_score)))))
        except (TypeError, ValueError):
            continue
        rationale = str(item.get("rationale") or "").strip()
        result[cid] = {"score": score, "rationale": rationale}
    return result
